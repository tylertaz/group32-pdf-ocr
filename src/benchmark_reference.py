"""Evidence-bound reference records for evaluation, separate from ingestion."""
import hashlib
import re


def text_sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def span(text, start, end):
    if not 0 <= start < end <= len(text):
        raise ValueError('Invalid reference span')
    return dict(start=start, end=end, text=text[start:end])


def occurrences(text, value):
    return [span(text, m.start(), m.end()) for m in re.finditer(re.escape(value), text)]


class Annotation:
    def __init__(self, metadata, text, parser_text, root_pattern, root_type):
        self.record = dict(metadata, text=text, text_sha256=text_sha(text),
            parser_text_sha256=text_sha(parser_text), annotation_status='source_checked',
            review_type='template_assisted_source_reference', independent_human_review=False,
            annotation_scope='Declared field inventory only; free-text mentions outside these fields are unannotated',
            entities=[], relations=[], fields={}, blank_fields=[])
        self.parser_text = parser_text
        match = re.search(root_pattern, text, re.M)
        if not match: raise ValueError('Reference root not found: ' + metadata['document_id'])
        group = 'value' if 'value' in match.groupdict() else 0
        self.root = self.entity(root_type, match.start(group), match.end(group), 'document_subject')

    def entity(self, kind, start, end, role):
        text = self.record['text']
        mention = span(text, start, end)
        entity = dict(entity_id=f"e{len(self.record['entities']):03}", type=kind,
            text=mention['text'], role=role, mentions=[mention],
            input_mentions=occurrences(self.parser_text, mention['text']))
        entity['observable_exactly_in_parser_output'] = bool(entity['input_mentions'])
        self.record['entities'].append(entity)
        return entity

    def field(self, field, pattern, kind='TextValue', *, required=False,
              predicate='has_field', subject=None, fact_scope='document_statement', occurrence=0):
        matches = list(re.finditer(pattern, self.record['text'], re.M))
        if len(matches) <= occurrence:
            if required: raise ValueError(f'Missing reference field {self.record["document_id"]}: {field}')
            return None
        match = matches[occurrence]
        start, end = match.span('value')
        entity = self.entity(kind, start, end, field)
        subject = subject or self.root
        evidence = [dict(subject['mentions'][0]), span(self.record['text'], match.start(), match.end())]
        relation = dict(relation_id=f"r{len(self.record['relations']):03}", subject=subject['entity_id'],
            predicate=predicate, object=entity['entity_id'], field=field, fact_scope=fact_scope, evidence=evidence)
        self.record['relations'].append(relation)
        if field in self.record['fields']: raise ValueError('Duplicate declared field: ' + field)
        self.record['fields'][field] = dict(entity_id=entity['entity_id'], relation_id=relation['relation_id'])
        return entity


def validate_annotation(record, allowed_types, parser_text=None):
    text = record['text']
    if record['text_sha256'] != text_sha(text): raise ValueError('Reference text hash mismatch')
    entities = {}
    for entity in record['entities']:
        if entity['type'] not in allowed_types or entity['entity_id'] in entities:
            raise ValueError('Invalid or duplicate entity type/identity')
        for mention in entity['mentions']:
            if span(text, mention['start'], mention['end']) != mention or mention['text'] != entity['text']:
                raise ValueError('Entity span mismatch')
        if parser_text is not None:
            if record['parser_text_sha256']!=text_sha(parser_text):raise ValueError('Parser text hash mismatch')
            if entity['input_mentions']!=occurrences(parser_text,entity['text']):raise ValueError('Parser visibility mismatch')
        entities[entity['entity_id']] = entity
    relations = {}
    for relation in record['relations']:
        if relation['subject'] not in entities or relation['object'] not in entities:
            raise ValueError('Unknown relation endpoint')
        if relation['relation_id'] in relations: raise ValueError('Duplicate relation identity')
        relations[relation['relation_id']]=relation
        if relation['predicate'] not in {'has_field','under_policy','provides_coverage','limit','deductible'}:
            raise ValueError('Unknown reference predicate')
        required={'under_policy':('Claim','Policy'),'provides_coverage':('Policy','Coverage'),
                  'limit':('Coverage','Money'),'deductible':('Coverage','Money')}.get(relation['predicate'])
        if required and (entities[relation['subject']]['type'],entities[relation['object']]['type'])!=required:
            raise ValueError('Reference relation endpoint types do not match the predicate')
        for evidence in relation['evidence']:
            if span(text, evidence['start'], evidence['end']) != evidence:
                raise ValueError('Relation evidence mismatch')
        for endpoint in [relation['subject'], relation['object']]:
            if not any(e['start'] <= m['start'] < m['end'] <= e['end']
                       for e in relation['evidence'] for m in entities[endpoint]['mentions']):
                raise ValueError('Relation evidence does not contain both endpoints')
    if not record['fields']: raise ValueError('Reference chunk has no annotated fields')
    for field, target in record['fields'].items():
        if target['entity_id'] not in entities or target['relation_id'] not in relations:
            raise ValueError('Dangling field annotation')
        relation=relations[target['relation_id']]
        if relation['object']!=target['entity_id'] or relation['field']!=field:
            raise ValueError('Field points to a different relation value')


def validate_question(question, annotations):
    context = [annotations[k] for k in question['context_chunk_ids']]
    if not context or any(r['split'] != question['split'] for r in context):
        raise ValueError('Question crosses development/test partitions')
    if sorted({r['group_id'] for r in context}) != question['group_ids']:
        raise ValueError('Question group labels do not match its evidence context')
    if question['answerable']:
        if not question['answer_parts'] or not question['answer']:
            raise ValueError('Answerable question has no reference answer')
        expected='; '.join(f"{p['field']}: {p['value']}" for p in question['answer_parts'])
        if question['answer']!=expected:raise ValueError('Reference answer contains unsupported extra text')
        used = set()
        for part in question['answer_parts']:
            if part['chunk_id'] not in question['context_chunk_ids']:
                raise ValueError('Answer evidence outside the question context')
            record = annotations[part['chunk_id']]
            entity = next(e for e in record['entities'] if e['entity_id'] == part['entity_id'])
            target=record['fields'][part['field']]
            relation=next(r for r in record['relations'] if r['relation_id']==target['relation_id'])
            if (part['value'] != entity['text'] or part['value_mentions'] != entity['mentions']
                    or target['entity_id']!=part['entity_id'] or part['evidence']!=relation['evidence']):
                raise ValueError('Answer part is not an exact annotated source span')
            if part['value'] not in question['answer']:
                raise ValueError('Answer includes unsupported or missing answer parts')
            used.add(record['document_id'])
        if question['kind'] == 'multi_document' and len(used) < 2:
            raise ValueError('Multi-document question must require two distinct documents')
        if question['kind']=='multi_document' and len({r['text_sha256'] for r in context})<2:
            raise ValueError('Clean/scan duplicates do not establish a multi-document reasoning task')
    elif question['answer'] is not None or question['answer_parts'] or not question.get('absence_reason'):
        raise ValueError('Unanswerable question contains an answer or lacks its negative scope')
    elif any(question['requested_missing_field'] in r['fields'] for r in context):
        raise ValueError('Unanswerable question requests an annotated available value')
