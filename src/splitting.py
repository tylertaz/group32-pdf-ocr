"""Group related documents before reserving unexposed test cohorts."""
import hashlib
import math
from collections import defaultdict

PROTECTED_PREFIXES=('C-','COM-','HH-','MOT-','PH-')
EXCLUDED_STRATA_TYPES={'premium_register','reserve_register','loss_run','commission_summary',
                       'claims_manual','customer_faq','underwriting_guidelines'}


def rank(seed,value):
    return hashlib.sha256((seed+'\0'+value).encode()).hexdigest()


def partition(documents,exposed,seed,test_fraction=.2):
    if not 0<test_fraction<1:
        raise ValueError('Test fraction must be between zero and one')
    parent={}

    def find(x):
        parent.setdefault(x,x)
        if parent[x]!=x:
            parent[x]=find(parent[x])
        return parent[x]

    def union(a,b):
        a,b=find(a),find(b)
        parent[max(a,b)]=min(a,b)

    active=[]
    for d in documents:
        if d['dataset']=='strata' and d['document_type'] in EXCLUDED_STRATA_TYPES:
            continue
        active.append(d)
        own='doc:'+d['dataset']+':'+d['document_id']
        tokens=[own,'sha256:'+d['sha256']]
        if d['dataset']=='strata':
            tokens.extend('entity:strata:'+x for x in d.get('entity_ids',[]) if x.startswith(PROTECTED_PREFIXES))
            if d.get('scanned_of'):
                tokens.append('doc:strata:'+d['scanned_of'])
        elif d['dataset']=='massmutual':
            tokens.append('publisher:massmutual')
        for token in tokens:
            union(own,token)
    groups=defaultdict(list)
    for d in active:
        groups[find('doc:'+d['dataset']+':'+d['document_id'])].append(d)
    assignments={}
    reasons={}
    strata_candidates=[]
    strata_group_count=0
    for key,members in groups.items():
        datasets={d['dataset'] for d in members}
        if 'strata' in datasets:
            strata_group_count+=1
        previously_seen=any(d['sha256'] in exposed['sha256'] or d['path'] in exposed['paths']
                            or d['document_id'] in exposed['document_ids'] for d in members)
        official_training=any(d['dataset']=='funsd' and d['original_split']=='training_data' for d in members)
        if previously_seen or official_training or 'massmutual' in datasets:
            assignments[key]='development'
            reasons[key]=('prior_prediction_or_reference' if previously_seen else
                          'FUNSD_official_training' if official_training else 'MassMutual_publisher_case_study')
        elif datasets=={'funsd'}:
            if not all(d['original_split']=='testing_data' for d in members):
                raise ValueError('Unknown FUNSD original partition')
            assignments[key]='test'
            reasons[key]='FUNSD_official_testing'
        elif datasets=={'strata'}:
            strata_candidates.append(key)
        else:
            assignments[key]='development'
            reasons[key]='mixed_dataset_duplicate_group'
    target=math.floor(strata_group_count*test_fraction+.5)
    if len(strata_candidates)<target:
        raise ValueError('Insufficient unexposed Strata groups for the requested reserve')
    selected=set(sorted(strata_candidates,key=lambda x:rank(seed,x))[:target])
    for key in strata_candidates:
        assignments[key]='test' if key in selected else 'development'
        reasons[key]='seeded_group_reserve' if key in selected else 'development_remainder'
    output=[]
    for d in documents:
        result={k:v for k,v in d.items() if k not in {'entity_ids','scanned_of'}}
        if d['dataset']=='strata' and d['document_type'] in EXCLUDED_STRATA_TYPES:
            result.update(split='excluded',group_id=None,split_reason='aggregate_or_shared_context_excluded')
        else:
            key=find('doc:'+d['dataset']+':'+d['document_id'])
            result.update(split=assignments[key],group_id='group-'+hashlib.sha256(key.encode()).hexdigest()[:16],
                          split_reason=reasons[key])
        output.append(result)
    return sorted(output,key=lambda d:(d['dataset'],d['document_id']))


def audit_partition(documents,assigned,exposed):
    by_id={d['document_id']:d for d in assigned}
    if len(by_id)!=len(assigned) or set(by_id)!={d['document_id'] for d in documents}:
        raise ValueError('Partition document IDs must be unique and cover the entire inventory')
    sha_splits=defaultdict(set)
    protected_splits=defaultdict(set)
    group_splits=defaultdict(set)
    for d in documents:
        row=by_id[d['document_id']]
        if row['split']=='excluded':
            continue
        sha_splits[d['sha256']].add(row['split'])
        group_splits[row['group_id']].add(row['split'])
        if row['split']=='test' and (d['sha256'] in exposed['sha256'] or d['path'] in exposed['paths']
                                     or d['document_id'] in exposed['document_ids']):
            raise ValueError('Previously exposed document assigned to test')
        if d['dataset']=='strata':
            for entity in d.get('entity_ids',[]):
                if entity.startswith(PROTECTED_PREFIXES):
                    protected_splits[entity].add(row['split'])
            twin=d.get('scanned_of')
            if twin in by_id and row['split']!=by_id[twin]['split']:
                raise ValueError('Clean/scanned twins cross partitions')
        if d['dataset']=='funsd' and d['original_split']=='training_data' and row['split']=='test':
            raise ValueError('FUNSD training image assigned to test')
    for mapping,label in [(sha_splits,'exact duplicate'),(protected_splits,'policy/claim/policyholder'),(group_splits,'group')]:
        if any(len(splits)>1 for splits in mapping.values()):
            raise ValueError(label+' crosses development/test partitions')
    return dict(cross_partition_sha256=0,cross_partition_protected_entities=0,
                cross_partition_groups=0,previously_exposed_test_documents=0)
