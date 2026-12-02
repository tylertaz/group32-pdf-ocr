"""Prepare source-checked extraction and QA references; never read answer rosters."""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.benchmark_reference import Annotation, validate_annotation, validate_question, text_sha
from src.parsing import chunks

MONEY = r'€[\d,]+\.\d{2}'
DATE = r'\d{2}/\d{2}/\d{4}'
POLICY = r'(?:COM|MOT|HH)-\d+'


def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def insurance(annotation):
    a = annotation; text = a.record['text']; doc = a.record['document_id']
    field = a.field
    field('insurer', r'^(?P<value>Meridian Mutual Insurance SE)$', 'Insurer', required=True)
    field('policy_number', rf'(?:Policy number |under policy |POLICY\n)(?P<value>{POLICY})', 'Policy',
          predicate='under_policy') if a.root['type'] == 'Claim' else None
    field('line_of_business', r'^Line of business (?P<value>[^\n]+)$')
    field('insured_person', r'^(?:Named insured |Insured (?!vehicle ))(?P<value>[^\n]+)$', 'Person')
    field('loss_date', rf'(?:^Date of loss |occurred on\s+)(?P<value>{DATE})', 'Date')
    field('reported_date', rf'^Date reported (?P<value>{DATE})', 'Date')
    field('loss_cause', r'^Cause of loss (?P<value>[^\n]+)$')
    field('claim_status', r'^Claim status (?P<value>[^\n]+)$')
    field('reserve_amount', rf'^(?:Current reserve |Reserve )(?P<value>{MONEY})', 'Money')
    field('paid_to_date', rf'^Paid to date (?P<value>{MONEY})', 'Money')
    field('adjuster', r'^(?:Assigned adjuster |Adjuster )(?P<value>[^\n]+?) \([^\n]+\)$', 'Person')
    field('phone', r'^Phone (?P<value>[^\n]+)$', 'Identifier')
    field('email', r'^Email (?P<value>[^\n]+)$', 'Identifier')
    field('disposition', r'^Disposition (?P<value>[^\n]+)$')
    field('vehicle_description', r'^Insured vehicle (?P<value>.+?)(?: — reg .+)?$', 'Vehicle')
    field('vehicle_registration', r'^Insured vehicle .+ — reg (?P<value>[^\n]+)$', 'Identifier')
    field('annual_premium', rf'^Annual premium (?P<value>{MONEY})', 'Money')
    field('deductible', rf'^Deductible(?: \(per occurrence\))? (?P<value>{MONEY})', 'Money')
    field('effective_date', rf'^Policy period (?P<value>{DATE}) to {DATE}', 'Date')
    field('expiry_date', rf'^Policy period {DATE} to (?P<value>{DATE})', 'Date')
    field('mailing_address', r'^Mailing address (?P<value>[^\n]+)$')
    field('agent', r'^Producing agent (?P<value>.+?) — [^\n]+$', 'Person')
    field('agency', r'^Producing agent .+? — (?P<value>[^\n]+)$', 'Organization')
    if '-SETTLEMENT' in doc or '-DENIAL' in doc:
        field('letter_date', rf'^(?P<value>{DATE})$', 'Date', required=True)
        field('recipient', r'^Dear (?P<value>[^\n]+),$', 'Person', required=True)
        field('signing_adjuster', r'^Sincerely,\n(?P<value>[^\n]+)', 'Person', required=True)
        field('loss_cause_letter', r'claim for the (?P<value>.+?) loss', required=True)
        field('settlement_amount', rf'A settlement payment of (?P<value>{MONEY})', 'Money',
              required='-SETTLEMENT' in doc)
        field('settlement_deductible', rf'net of your (?P<value>{MONEY}) policy deductible', 'Money',
              required='-SETTLEMENT' in doc)
        field('settlement_status', r'claim has been (?P<value>approved and resolved)',
              required='-SETTLEMENT' in doc)
        field('denial_reason', r'The basis for this determination is that (?P<value>[^.]+?)\.\s+This',
              required='-DENIAL' in doc)
    if '-ESTIMATE' in doc:
        for label, name in [('Property repair','property_repair'),('Equipment & fixtures','equipment_fixtures'),
                            ('Restoration labor','restoration_labor'),('Gross repair estimate','gross_estimate'),
                            ('Less policy deductible','estimate_deductible'),('Net claim payable','net_payable')]:
            field(name, rf'^{re.escape(label)} \(?(?P<value>{MONEY})\)?$', 'Money', required=True)
    if '-ACCIDENT' in doc:
        field('driver', r'^DRIVER\n(?P<value>[^\n]+)', 'Person', required=True)
        field('registration', r'^REGISTRATION\n(?P<value>[^\n]+)', 'Identifier', required=True)
        field('vehicle', r'^VEHICLE\n(?P<value>[^\n]+)', 'Vehicle', required=True)
        if 'DATE OF ACCIDENT CAUSE LOCATION POLICY' in text:
            field('accident_date', rf'^(?P<value>{DATE}) (?:hail damage|theft) .+ {POLICY}$', 'Date', required=True)
            field('accident_cause', rf'^{DATE} (?P<value>hail damage|theft) .+ {POLICY}$', required=True)
            field('accident_location', rf'^{DATE} (?:hail damage|theft) (?P<value>.+) {POLICY}$', required=True)
            field('accident_policy', rf'^{DATE} (?:hail damage|theft) .+ (?P<value>{POLICY})$', 'Policy', required=True)
        else:
            for label, name, kind in [('DATE OF ACCIDENT','accident_date','Date'),('CAUSE','accident_cause','TextValue'),
                                      ('LOCATION','accident_location','TextValue')]:
                field(name, rf'^{label}\n(?P<value>[^\n]+)', kind, required=True)
        field('third_party', r'^(?P<value>No third party involved\.)$', required=True)
    if '-DEC' in doc or '-SCHEDULE' in doc:
        heading = 'Schedule of Coverages\nCoverage Limit of insurance Deductible\n' if '-SCHEDULE' in doc else 'Limits of Insurance\nCoverage Limit\n'
        start = text.index(heading) + len(heading)
        for match in re.finditer(rf'^(?P<label>[^\n]+?) (?P<limit>{MONEY})(?: (?P<deductible>{MONEY}))?$', text[start:], re.M):
            label = match['label']
            if label in ['Annual premium','Deductible']: continue
            pattern = rf'^(?P<value>{re.escape(label)}) {MONEY}(?: {MONEY})?$'
            coverage = field('coverage:' + label, pattern, 'Coverage', required=True, predicate='provides_coverage')
            field('limit:' + label, rf'^{re.escape(label)} (?P<value>{MONEY})(?: {MONEY})?$',
                  'Money', subject=coverage, predicate='limit', required=True)
            if match['deductible']:
                field('coverage_deductible:' + label, rf'^{re.escape(label)} {MONEY} (?P<value>{MONEY})$',
                      'Money', subject=coverage, predicate='deductible', required=True)
    if '-ENDORSEMENTS' in doc:
        field('named_insured_endorsement', r'^Named insured: (?P<value>.+?)\. The following', 'Person', required=True)
        field('endorsement_code', r'^(?P<value>[A-Z_]+) Equipment Breakdown', 'Identifier', required=True)
        field('endorsement_description', r'^[A-Z_]+ (?P<value>Equipment Breakdown[^\n]+)', required=True)


def identity_card(a):
    for field, pattern, kind in [
        ('policyholder_id',r'Policyholder identity document — (?P<value>PH-\d+)','Identifier'),
        ('surname',r'^SURNAME\n(?P<value>[^\n]+)','TextValue'),
        ('given_names',r'^GIVEN NAMES\n(?P<value>[^\n]+)','TextValue'),
        ('nationality',r'^NATIONALITY\n(?P<value>[^\n]+)','TextValue'),
        ('birth_date',rf'^DATE OF BIRTH\n(?P<value>{DATE})','Date'),
        ('document_number',r'^DOCUMENT NO\.\n(?P<value>[^\n]+)','Identifier'),
        ('expiry_date',rf'^Date of expiry (?P<value>{DATE})','Date'),
        ('issue_date',rf'^Date of issue (?P<value>{DATE})','Date'),
        ('national_identifier',r'^NIR \(national identifier\) (?P<value>\d+)','Identifier')]:
        a.field(field,pattern,kind,required=True,fact_scope='synthetic_specimen')


def massmutual(a):
    page = a.record['page']; f = a.field
    if page == 1:
        for name,pattern,kind in [
            ('insurer',r'^(?P<value>MassMutual)$','Insurer'),
            ('proposed_employer',r'^Group Insurance Proposal for\n(?P<value>[^\n]+)','Organization'),
            ('product',r'^(?P<value>Group Whole Life Insurance)$','Product'),
            ('presenter',r'^Presented By: (?P<value>[^\n]+)','Person'),
            ('situs_state',r'^Situs State: (?P<value>[^\n]+)','TextValue')]: f(name,pattern,kind,required=True,fact_scope='proposal')
    elif page == 2:
        f('ratings_date',r'Financial strength ratings are as of (?P<value>\d+/\d+/\d+)', 'Date',required=True)
        for label in ['A.M. Best','Fitch Ratings',"Moody's Investors Service",'Standard & Poor\'s']:
            f('rating:'+label,rf'^{re.escape(label)} (?P<value>[^\n]+)$',required=True,fact_scope='ratings_as_of_stated_date')
        f('legal_insurer',r'Ratings are for (?P<value>Massachusetts Mutual Life Insurance\nCompany)', 'Insurer',required=True)
    elif page == 3:
        f('guaranteed_death_benefit',r'• (?P<value>Guaranteed death benefit)', 'Coverage',required=True)
        f('guaranteed_premiums',r'• (?P<value>Guaranteed level premiums)',required=True)
        f('dividend_guarantee',r'\[2\] (?P<value>Dividends are not guaranteed\.)',required=True)
        f('dividend_start',r'eligible to receive dividends beginning on the (?P<value>second anniversary)',required=True)
        f('terminal_illness_window',r'will result in death within (?P<value>12 months)',required=True,fact_scope='stated_general_definition')
    elif page == 4:
        f('illustrated_face_amount',r'• (?P<value>\$50,000) Face Amount','Money',required=True,fact_scope='illustration_not_customer_fact')
        f('illustrated_annual_premium',r'annual premium is (?P<value>\$[\d,]+)','Money',required=True,fact_scope='illustration_if_purchased_2020')
        for year in range(2016,2022):
            f(f'dividend_paid_2021_for_purchase_{year}',rf'^{year} (?P<value>\$[\d,]+)$','Money',required=True,
              fact_scope=f'illustration_purchase_year_{year}_dividend_year_2021')
        f('dividend_start',r'eligible to receive dividends beginning on the (?P<value>second anniversary)',required=True)
    elif page == 5:
        for name,pattern,kind in [
            ('proposed_effective_date',r'^Proposed Effective Date: (?P<value>[^\n]+)','Date'),
            ('product',r'^Product (?P<value>[^\n]+)','Product'),
            ('employee_issue_ages',r'^Issue ages Employees (?P<value>18-75 years of age on certificate effective date)','TextValue'),
            ('minimum_face_amount',r'^Face amount Minimum (?P<value>\$[\d,]+)','Money'),
            ('face_amount_increment',r'in increments of (?P<value>\$[\d,]+)','Money'),
            ('guaranteed_issue_maximum',r'^Guaranteed Issue: Maximum\* (?P<value>\$[\d,]+)','Money'),
            ('express_issue_maximum',r'^Express Issue: Maximum (?P<value>\$[\d,]+)','Money'),
            ('spouse_maximum',r'^Express Issue Lifetime Maximum (?P<value>\$[\d,]+)','Money'),
            ('child_grandchild_maximum',r'^Guaranteed Issue Lifetime Maximum (?P<value>\$[\d,]+)','Money'),
            ('employer_elected_riders',r'^Available riders \(Employer elected\) (?P<value>[^\n]+)','TextValue'),
            ('accelerated_benefit',r'^Accelerated Death Benefit Provisions (?P<value>[^\n]+)','Coverage'),
            ('interim_maximum',r'not to exceed (?P<value>90 days)','TextValue')]:
            f(name,pattern,kind,required=True,fact_scope='proposal_terms_not_issued_customer_certificate')
        a.record['blank_fields']=['eligible_lives','target_participation']
    elif page == 6:
        f('health_lookback',r'^During the (?P<value>last 2 years),',required=True,fact_scope='underwriting_question_not_diagnosis')
        f('subsequent_enrollment_frequency',r'^Subsequent enrollments are typically held (?P<value>annually)',required=True)
        f('late_enrollee_underwriting',r'purchased and lapsed coverage: (?P<value>Express Issue)',required=True)
        f('dependent_employment_requirement',r'^Eligible dependent spouses and children (?P<value>need not be working)',required=True)
        f('spouse_health_questions',r'^(?P<value>Spouses must also answer the required health questions\.)',required=True)


def funsd(a):
    doc=a.record['document_id']; f=a.field
    recipes={
      'funsd-0000971160':[
        ('submitted_names',r'^Name/Phone Ext\.: (?P<value>[^\n]+)','TextValue'),
        ('date',r'^Date: (?P<value>[^\n]+)','Date'),
        ('supervisor',r'^Supervisor/Manager: (?P<value>[^\n]+)','Person'),
        ('research_group',r'^R&D Group: (?P<value>[^\n]+)','TextValue')],
      'funsd-0000989556':[
        ('brand',r'^Brand: (?P<value>[^\n]+)','Product'),('style',r'^Style: (?P<value>[^\n]+)','TextValue'),
        ('company',r'^Company: (?P<value>[^\n]+)','Organization'),('country',r'^Country: (?P<value>[^\n]+)','TextValue'),
        ('place_of_manufacture',r'^Place of Manufacture: (?P<value>[^\n]+)','TextValue'),
        ('prepared_by',r'^Prepared by: (?P<value>.+?) /','Person'),('date',r'^Date: (?P<value>[^\n]+)','Date')],
      'funsd-0000999294':[
        ('pdc_number',r'^PDC # (?P<value>[^\n]+)','Identifier'),('project_number',r'^PROJECT # (?P<value>[^\n]+)','Identifier'),
        ('subject',r'^SUBJECT: (?P<value>[^\n]+)','TextValue'),('field_date',r'^FIELD DATE: (?P<value>[^\n]+)','Date')],
      'funsd-0001118259':[
        ('revision_date',r'^Revision Date: (?P<value>[^\n]+)','Date'),
        ('pcfs_substitutions',r'^PCFS Flue cured fines (?P<value>[^\n]+)','TextValue'),
        ('pcbs_substitutions',r'^PCBS Burley fines (?P<value>[^\n]+)','TextValue')],
      'funsd-82092117':[
        ('recipient',r'^TO: (?P<value>[^\n]+)','Person'),('date',r'^DATE: (?P<value>[^\n]+)','Date'),
        ('recipient_fax',r'^FAX NUMBER: (?P<value>.+?) PHONE NUMBER:','Identifier'),
        ('recipient_phone',r'PHONE NUMBER: (?P<value>[^\n]+)','Identifier'),
        ('page_count',r'^NUMBER OF PAGES INCLUDING COVER SHEET: (?P<value>\d+)','Number'),
        ('sender',r'^SENDER/PHONE NUMBER: (?P<value>.+?) for ','Person'),
        ('on_behalf_of',r'^SENDER/PHONE NUMBER: .+? for (?P<value>[^/]+)','Person')],
      'funsd-91814768_91814769':[
        ('treasurer',r'^1\. Name of Treasurer (?P<value>.+?);','Person'),
        ('assistant_treasurer',r'Assistant Treasurer: (?P<value>[^\n]+)','Person'),
        ('corporation',r'^2\. Name of Corporation (?P<value>[^\n]+)','Organization'),
        ('election_date',r'submitted to the voters on (?P<value>November \d+, \d+)','Date'),
        ('report_total',r'^Total Expenditures or Disbursements on This Report (?P<value>[\d,]+\.\d+)','Money'),
        ('previous_total',r'^Total Expenditures or Disbursements Previously Reported (?P<value>[\d,]+\.\d+)','Money'),
        ('to_date_total',r'^Total Expenditures or Disbursements to Date (?P<value>[\d,]+\.\d+)','Money')],
      'funsd-82504862':[
        ('case_name',r'^CASE NAME: (?P<value>[^\n]+)','TextValue'),
        ('court',r'^COURT: (?P<value>.+?) - No\.','Organization'),
        ('court_number',r'^COURT: .+? - No\. (?P<value>[^\n]+)','Identifier'),
        ('company',r'^LORILLARD ENTITIES: (?P<value>[^\n]+)','Organization'),
        ('date_served',r'^DATE SERVED: (?P<value>[^\n]+)','Date'),('case_type',r'^CASE TYPE: (?P<value>[^\n]+)','TextValue')],
      'funsd-86236474_6476':[
        ('recipient',r'^TO: (?P<value>[^\n]+)','Person'),('sender',r'^FROM: (?P<value>[^\n]+)','Person'),
        ('marked_submission_date',r'^(?P<value>JUNE 7) X$','Date'),
        ('only_void_chain',r'^(?P<value>Eagle Foods) is the only Void\.','Organization')],
      'funsd-86079776_9777':[
        ('document_timestamp',r'^Date/Time: (?P<value>[^\n]+)','Date')],
      'funsd-82254765':[
        ('recipient',r'^TO: (?P<value>[^\n]+)','Person'),('sender',r'^FROM: (?P<value>[^\n]+)','Person'),
        ('division',r'^DIV\. NAME/NO: (?P<value>[^\n]+)','TextValue'),
        ('date_to_nyo',r'^DATE TO NYO: (?P<value>[^\n]+)','Date'),
        ('event',r'^NAME OF EVENT: (?P<value>[^\n]+)','TextValue'),
        ('event_date',r'^\*DATE OF EVENT: (?P<value>[^\n]+)','Date'),
        ('baseball_cap_quantity',r'^BASEBALL CAP (?P<value>\d+)','Number'),
        ('water_bottle_quantity',r'^WATER BOTTLES (?P<value>\d+)','Number'),
        ('shipping_number',r'^CUSTOMER SHIPPING NUMBER (?P<value>[^\n]+)','Identifier'),
        ('date_forwarded',r'^DATE FORWARDED TO PROMOTION SERVICES: (?P<value>[^\n]+)','Date')]
    }
    for name,pattern,kind in recipes[doc]:f(name,pattern,kind,required=True,fact_scope='non_insurance_form_control')
    if doc=='funsd-82504862':a.record['blank_fields']=['date_filed','lorillard_counsel','judge','trial_date']
    if doc=='funsd-86079776_9777':a.record['blank_fields']=['prepared_by','estimated_creative_budget','client_name','matter_number','project_title','estimated_production_budget','milestone_presentation_date']


def make_questions(annotations):
    by_source={(r['document_id'],r['page']):r for r in annotations}; questions=[]
    def ref(doc,page=1): return by_source[doc,page]
    def add(question, facts, kind='single_page', join='none', absence=None):
        records=[ref(doc,page) for doc,page,field in facts]
        splits={r['split'] for r in records}
        if len(splits)!=1:raise ValueError('Question references both partitions')
        parts=[]
        if absence is None:
            for record,(_,_,field) in zip(records,facts):
                target=record['fields'][field]
                entity=next(e for e in record['entities'] if e['entity_id']==target['entity_id'])
                relation=next(r for r in record['relations'] if r['relation_id']==target['relation_id'])
                parts.append(dict(chunk_id=record['benchmark_chunk_id'],entity_id=entity['entity_id'],
                    field=field,value=entity['text'],value_mentions=entity['mentions'],evidence=relation['evidence']))
        item=dict(question_id=f'qa-{len(questions)+1:03}',question=question,kind='unanswerable' if absence else kind,
            answerable=absence is None,answer='; '.join(f"{p['field']}: {p['value']}" for p in parts) if parts else None,
            answer_parts=parts,split=next(iter(splits)),group_ids=sorted({r['group_id'] for r in records}),
            context_chunk_ids=list(dict.fromkeys(r['benchmark_chunk_id'] for r in records)),
            join_type=join,annotation_status='source_checked',independent_human_review=False,
            evaluation_scope='Only the listed context pages; no claim about absent facts elsewhere in the raw corpus')
        if absence:item.update(absence_reason=absence,requested_missing_field=facts[0][2])
        questions.append(item)
    singles=[
      ('What annual premium is stated on the declarations for policy COM-0000012?','DOC-COM-0000012-DEC',1,'annual_premium'),
      ('What building limit is shown in the coverage schedule for COM-0000012?','DOC-COM-0000012-SCHEDULE',1,'limit:Building'),
      ('What is the gross repair estimate for claim C-1047?','DOC-C-1047-ESTIMATE',1,'gross_estimate'),
      ('Which adjuster is assigned to C-1047 in its FNOL?','DOC-C-1047-FNOL',1,'adjuster'),
      ('What loss cause is recorded in the FNOL for C-1000?','DOC-C-1000-FNOL',1,'loss_cause'),
      ('What current reserve is recorded for C-1001 in its FNOL?','DOC-C-1001-FNOL',1,'reserve_amount'),
      ('On what date was C-1002 reported according to its FNOL?','DOC-C-1002-FNOL',1,'reported_date'),
      ('What net settlement payment does the letter for C-1005 state?','DOC-C-1005-SETTLEMENT',1,'settlement_amount'),
      ('Why does the determination letter deny C-1004?','DOC-C-1004-DENIAL',1,'denial_reason'),
      ('Which registration is listed for Vehicle A in the accident statement for C-1006?','DOC-C-1006-ACCIDENT',1,'registration'),
      ('Where did the accident for C-1007 occur according to its statement?','DOC-C-1007-ACCIDENT',1,'accident_location'),
      ('Which employer is the MassMutual proposal prepared for on page 1?','massmutual-proposal',1,'proposed_employer'),
      ('What effective date is proposed on MassMutual proposal page 5?','massmutual-proposal',5,'proposed_effective_date'),
      ('What Guaranteed Issue maximum appears on MassMutual proposal page 5?','massmutual-proposal',5,'guaranteed_issue_maximum'),
      ('In the illustration on MassMutual page 4, what dividend was paid in 2021 for a policy purchased in 2019?','massmutual-proposal',4,'dividend_paid_2021_for_purchase_2019'),
      ('Who is the supervisor/manager named on FUNSD form 0000971160?','funsd-0000971160',1,'supervisor'),
      ('What brand is named on the product specification FUNSD 0000989556?','funsd-0000989556',1,'brand'),
      ('What loss date is shown in the FNOL for C-1049?','DOC-C-1049-FNOL',1,'loss_date'),
      ('What reserve is shown in the FNOL for C-1020?','DOC-C-1020-FNOL',1,'reserve_amount'),
      ('What net payment is stated in the settlement letter for C-1025?','DOC-C-1025-SETTLEMENT',1,'settlement_amount'),
      ('What policy deductible is stated in the settlement letter for C-1040?','DOC-C-1040-SETTLEMENT',1,'settlement_deductible'),
      ('What reason is given for denial in the C-1056 determination letter?','DOC-C-1056-DENIAL',1,'denial_reason'),
      ('What vehicle registration is listed in the accident statement for C-1025?','DOC-C-1025-ACCIDENT',1,'registration'),
      ('What expiry date is printed on synthetic identity specimen PH-00044?','DOC-PH-00044-IDCARD',1,'expiry_date'),
      ('What given names are printed on synthetic identity specimen PH-00009?','DOC-PH-00009-IDCARD',1,'given_names'),
      ('What annual premium appears on the MOT-0000105 declarations?','DOC-MOT-0000105-DEC',1,'annual_premium'),
      ('What dwelling coverage limit appears on the HH-0000005 declarations?','DOC-HH-0000005-DEC',1,'limit:Dwelling (Coverage A)'),
      ('What building limit appears in coverage schedule COM-0000079?','DOC-COM-0000079-SCHEDULE',1,'limit:Building'),
      ('What total expenditures on this report are shown on FUNSD corporate treasurer form 91814768?','funsd-91814768_91814769',1,'report_total'),
      ('How many baseball caps are requested on FUNSD event form 82254765?','funsd-82254765',1,'baseball_cap_quantity')]
    for question,doc,page,field in singles:add(question,[(doc,page,field)])
    multis=[
      ('Using C-1047\'s FNOL and declarations for its explicitly named policy COM-0000012, give the loss date and annual premium.',
       [('DOC-C-1047-FNOL',1,'loss_date'),('DOC-COM-0000012-DEC',1,'annual_premium')],'explicit_policy_identifier'),
      ('Using the estimate and settlement letter for C-1047, give the gross repair estimate and the net settlement payment.',
       [('DOC-C-1047-ESTIMATE',1,'gross_estimate'),('DOC-C-1047-SETTLEMENT',1,'settlement_amount')],'explicit_claim_identifier'),
      ('Using C-1047\'s FNOL and settlement letter, give the assigned adjuster and the payment amount.',
       [('DOC-C-1047-FNOL',1,'adjuster'),('DOC-C-1047-SETTLEMENT',1,'settlement_amount')],'explicit_claim_identifier'),
      ('Using C-1047\'s FNOL and the coverage schedule for its named policy COM-0000012, give the loss cause and building limit.',
       [('DOC-C-1047-FNOL',1,'loss_cause'),('DOC-COM-0000012-SCHEDULE',1,'limit:Building')],'explicit_policy_identifier'),
      ('Compare the recorded claim statuses of C-1001 and C-1002 using their separate FNOLs.',
       [('DOC-C-1001-FNOL',1,'claim_status'),('DOC-C-1002-FNOL',1,'claim_status')],'explicit_comparison'),
      ('Using the settlement letter for C-1005 and determination letter for C-1008, identify each claim\'s policy number.',
       [('DOC-C-1005-SETTLEMENT',1,'policy_number'),('DOC-C-1008-DENIAL',1,'policy_number')],'explicit_comparison'),
      ('Using the accident statement and settlement letter for C-1025, give the vehicle registration and net payment.',
       [('DOC-C-1025-ACCIDENT',1,'registration'),('DOC-C-1025-SETTLEMENT',1,'settlement_amount')],'explicit_claim_identifier'),
      ('Using the accident statement and settlement letter for C-1025, give the accident location and policy deductible.',
       [('DOC-C-1025-ACCIDENT',1,'accident_location'),('DOC-C-1025-SETTLEMENT',1,'settlement_deductible')],'explicit_claim_identifier'),
      ('Compare C-1020\'s FNOL loss cause with the denial reason in C-1056\'s determination letter; treat them as separate claims.',
       [('DOC-C-1020-FNOL',1,'loss_cause'),('DOC-C-1056-DENIAL',1,'denial_reason')],'explicit_comparison'),
      ('Compare the annual premiums stated on declarations MOT-0000105 and HH-0000005.',
       [('DOC-MOT-0000105-DEC',1,'annual_premium'),('DOC-HH-0000005-DEC',1,'annual_premium')],'explicit_comparison')]
    for question,facts,join in multis:add(question,facts,'multi_document',join)
    negatives=[
      ('What number of eligible lives is entered on MassMutual proposal page 5?','massmutual-proposal',5,'eligible_lives','The Eligible lives field is blank; no employee count is supplied.'),
      ('What target participation percentage is entered on MassMutual proposal page 5?','massmutual-proposal',5,'target_participation','The Target participation field is blank; no percentage is supplied.'),
      ('What bank account received the C-1047 settlement payment according to its settlement letter?','DOC-C-1047-SETTLEMENT',1,'bank_account','The letter states a payment amount but supplies no recipient bank account.'),
      ('What exact processing completion date is promised in the C-1005 settlement letter?','DOC-C-1005-SETTLEMENT',1,'processing_completion_date','The letter says several business days; it provides no exact completion date.'),
      ('What minimum Guaranteed Issue benefit is stated on MassMutual proposal page 1?','massmutual-proposal',1,'guaranteed_issue_minimum','The cover page names the employer and product but supplies no benefit amount.'),
      ('What judge is named in the CASE FORM FUNSD 82504862?','funsd-82504862',1,'judge','The JUDGE field is blank.'),
      ('What filing date is entered in the CASE FORM FUNSD 82504862?','funsd-82504862',1,'date_filed','DATE FILED is blank; the populated DATE SERVED is a different field.'),
      ('What estimated creative budget is entered on FUNSD creative input form 86079776?','funsd-86079776_9777',1,'estimated_creative_budget','The Estimated Creative Budget field is blank.'),
      ('What other-party driver is named in the C-1025 accident statement?','DOC-C-1025-ACCIDENT',1,'other_party_driver','The statement explicitly says No third party involved; the Vehicle B signature is a dash.'),
      ('What settlement payment amount is stated in the C-1056 denial letter?','DOC-C-1056-DENIAL',1,'settlement_amount','The letter denies the claim and states no settlement payment amount.')]
    for q,doc,page,field,reason in negatives:add(q,[(doc,page,field)],absence=reason)
    # Append to the existing set; original question IDs, records and partitions stay fixed.
    extra_singles=[
      ('On what date was C-1049 reported according to its FNOL?','DOC-C-1049-FNOL',1,'reported_date'),
      ('Which adjuster is assigned to C-1049 in its FNOL?','DOC-C-1049-FNOL',1,'adjuster'),
      ('What insured vehicle registration is recorded in the FNOL for C-1020?','DOC-C-1020-FNOL',1,'vehicle_registration'),
      ('On what date was C-1020 reported according to its FNOL?','DOC-C-1020-FNOL',1,'reported_date'),
      ('Who signs the settlement letter for C-1040 as claims adjuster?','DOC-C-1040-SETTLEMENT',1,'signing_adjuster'),
      ('What accident date is printed in the C-1025 accident statement?','DOC-C-1025-ACCIDENT',1,'accident_date'),
      ('What identity-card document number is printed on synthetic specimen PH-00044?','DOC-PH-00044-IDCARD',1,'document_number'),
      ('What date of birth is printed on synthetic specimen PH-00009?','DOC-PH-00009-IDCARD',1,'birth_date'),
      ('What bodily injury limit per accident appears on the MOT-0000105 declarations?','DOC-MOT-0000105-DEC',1,'limit:Bodily injury — per accident'),
      ('What policy deductible appears on the HH-0000005 declarations?','DOC-HH-0000005-DEC',1,'deductible'),
      ('What annual premium is stated in coverage schedule COM-0000079?','DOC-COM-0000079-SCHEDULE',1,'annual_premium'),
      ('What bodily injury limit per person is stated in coverage schedule MOT-0000087?','DOC-MOT-0000087-SCHEDULE',1,'limit:Bodily injury — per person')]
    for question,doc,page,field in extra_singles:add(question,[(doc,page,field)])
    extra_multis=[
      ('Compare the loss dates recorded in the separate FNOLs for C-1049 and C-1020.',
       [('DOC-C-1049-FNOL',1,'loss_date'),('DOC-C-1020-FNOL',1,'loss_date')],'explicit_comparison'),
      ('Using C-1025\'s accident statement and settlement letter, name the driver and the adjuster who signs the letter.',
       [('DOC-C-1025-ACCIDENT',1,'driver'),('DOC-C-1025-SETTLEMENT',1,'signing_adjuster')],'explicit_claim_identifier'),
      ('Give the policy numbers recorded separately for C-1020 in its FNOL and C-1056 in its denial letter; do not merge these claims.',
       [('DOC-C-1020-FNOL',1,'policy_number'),('DOC-C-1056-DENIAL',1,'policy_number')],'explicit_comparison'),
      ('Compare the Building limit in schedule COM-0000079 with the Property damage limit in schedule MOT-0000087.',
       [('DOC-COM-0000079-SCHEDULE',1,'limit:Building'),('DOC-MOT-0000087-SCHEDULE',1,'limit:Property damage')],'explicit_comparison')]
    for question,facts,join in extra_multis:add(question,facts,'multi_document',join)
    add('What client name is filled in on FUNSD creative input form 86079776?',
        [('funsd-86079776_9777',1,'client_name')],absence='The Client Name field is blank; the timestamp does not identify a client.')
    add('What passport number is stated on synthetic identity-card specimen PH-00044?',
        [('DOC-PH-00044-IDCARD',1,'passport_number')],absence='This is an identity-card specimen; it supplies an identity-card document number but no passport number.')
    return questions


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--freeze',action='store_true',help='Seal the validated references after source review')
    parser.add_argument('--revision-reason',help='Explicit reason for a versioned, append-only QA extension of an existing frozen set')
    args=parser.parse_args()
    if args.revision_reason and not args.freeze:parser.error('--revision-reason requires --freeze')
    schema_path=ROOT/'config/reference_schema.json'
    schema=json.loads(schema_path.read_text())
    protocol_path=ROOT/'data/selection/evaluation_protocol.json'
    protocol=json.loads(protocol_path.read_text())
    for path,sha in protocol['files_sha256'].items():
        if digest(ROOT/path)!=sha:raise ValueError('Frozen parser input changed')
    pages={(p['document_id'],str(p['page'])):p for p in map(json.loads,(ROOT/'data/processed/handoff/pages.jsonl').read_text().splitlines())}
    inputs=[schema_path,Path(__file__),ROOT/'src/benchmark_reference.py',ROOT/'docs/annotation_guide.md',
        ROOT/'data/processed/handoff/pages.jsonl',ROOT/'data/processed/handoff/chunks.jsonl']
    annotations=[];source_hashes={};reference_hashes={}
    for name in ['data/reference/parsing/references.csv','data/reference/test_parsing/references.csv']:
        path=ROOT/name;inputs.append(path)
        for ref in csv.DictReader(path.open()):
            if ref['status'] not in {'provisional_review','verified'}:continue
            page=pages[ref['document_id'],ref['page']]
            source=ROOT/page['path'];reference=ROOT/ref['reference_path']
            if digest(source)!=page['sha256']:raise ValueError('Source hash mismatch')
            if ref.get('reference_sha256') and digest(reference)!=ref['reference_sha256']:
                raise ValueError('Source transcript hash mismatch')
            source_hashes[str(source.relative_to(ROOT))]=digest(source)
            reference_hashes[str(reference.relative_to(ROOT))]=digest(reference)
            text=reference.read_text()
            meta=dict(benchmark_chunk_id=f"REF-{page['document_id']}:p{page['page']}:c1",document_id=page['document_id'],
                page=page['page'],dataset=page['dataset'],synthetic=page['synthetic'],split=page['split'],group_id=page['group_id'],
                source_path=page['path'],source_sha256=page['sha256'],reference_path=ref['reference_path'],
                reference_sha256=digest(reference),linked_input_chunk_ids=[f"{page['document_id']}:p{page['page']}:c1"])
            if page['dataset']=='strata' and '-IDCARD' not in page['document_id']:
                root=rf'(?P<value>{POLICY})' if not page['document_id'].startswith('DOC-C-') else r'(?P<value>C-\d+)'
                annotation=Annotation(meta,text,page['text'],root,'Policy' if not page['document_id'].startswith('DOC-C-') else 'Claim')
                insurance(annotation)
            else:
                headings={
                    'funsd-0000971160':'SUGGESTION/SOLUTION FORM',
                    'funsd-0000989556':'PRODUCT SPECIFICATION',
                    'funsd-0000999294':'MENTHOL PRODUCT TEST',
                    'funsd-0001118259':'Reconstituted Tobacco Leaf Substitutions',
                    'funsd-82092117':'TRANSMISSION COVER SHEET',
                    'funsd-91814768_91814769':'REPORT OF CORPORATE TREASURER',
                    'funsd-82504862':'CASE FORM',
                    'funsd-86236474_6476':'NEWPORT LIGHTS HEAVY UP PROGRESS REPORT',
                    'funsd-86079776_9777':'CREATIVE INPUT DOCUMENT',
                    'funsd-82254765':'1997 SPECIAL EVENT REQUEST FORM'}
                heading=headings.get(page['document_id'])
                if '-IDCARD' in page['document_id']:heading='Identity Verification — On-File Document Copy'
                root=rf'^(?P<value>{re.escape(heading)})$' if heading else r'^(?P<value>[^\n]+)'
                annotation=Annotation(meta,text,page['text'],root,'Document')
                if page['dataset']=='massmutual':massmutual(annotation)
                elif page['dataset']=='funsd':funsd(annotation)
                else:identity_card(annotation)
            reference_page=dict(page,text=text,method='source_checked_reference')
            reference_chunks=list(chunks(reference_page))
            if len(reference_chunks)!=1:raise ValueError('Reference page requires a new multi-chunk annotation plan')
            record=dict(annotation.record,token_count=reference_chunks[0]['token_count'],tokenizer='cl100k_base')
            validate_annotation(record,schema['entity_types'],page['text'])
            annotations.append(record)
    if len(annotations)!=65:raise ValueError('Expected all 65 checked source pages')
    questions=make_questions(annotations)
    by_id={r['benchmark_chunk_id']:r for r in annotations}
    for question in questions:validate_question(question,by_id)
    if len(questions)!=68 or sum(q['split']=='test' for q in questions)!=40:
        raise ValueError('Incomplete question set')
    for group in {r['group_id'] for r in annotations}:
        if len({r['split'] for r in annotations if r['group_id']==group})!=1:raise ValueError('Group leakage')
    directory=ROOT/'data/reference/benchmarks';directory.mkdir(parents=True,exist_ok=True)
    payloads={}
    for split in ['development','test']:
        payloads[f'extraction_{split}.jsonl']=''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in annotations if r['split']==split)
        payloads[f'qa_{split}.jsonl']=''.join(json.dumps(q,ensure_ascii=False)+'\n' for q in questions if q['split']==split)
    hashes={name:text_sha(text) for name,text in payloads.items()}
    frozen_path=directory/'freeze.json'
    current_inputs={str(p.relative_to(ROOT)):digest(p) for p in inputs}
    previous=None;revision=False;parent_sha=None
    if frozen_path.exists():
        previous=json.loads(frozen_path.read_text())
        revision=previous['artifacts_sha256']!=hashes or previous['inputs_sha256']!=current_inputs
        if revision:
            if not args.revision_reason:raise ValueError('Frozen reference change requires an explicit versioned revision reason')
            parent_sha=digest(frozen_path)
            archive=directory/'versions'/f"v{previous.get('reference_version',1)}"
            if not (archive/'freeze.json').exists() or digest(archive/'freeze.json')!=parent_sha:
                raise ValueError('Preserve the prior frozen version and its construction inputs before revising')
            for name,sha in previous['artifacts_sha256'].items():
                if digest(directory/name)!=sha or digest(archive/name)!=sha:
                    raise ValueError('Previous frozen artifact changed before revision: '+name)
            for name,sha in previous['inputs_sha256'].items():
                if digest(archive/'construction_inputs'/name)!=sha:raise ValueError('Historical construction snapshot mismatch')
            for name in ['extraction_development.jsonl','extraction_test.jsonl','qa_development.jsonl']:
                if hashes[name]!=previous['artifacts_sha256'][name]:raise ValueError('This revision may only append held-out questions')
            old_questions=list(map(json.loads,(archive/'qa_test.jsonl').read_text().splitlines()))
            new_questions={q['question_id']:q for q in questions if q['split']=='test'}
            if any(new_questions.get(q['question_id'])!=q for q in old_questions):
                raise ValueError('Existing held-out questions must remain unchanged')
    for name,text in payloads.items():(directory/name).write_text(text)
    frozen=dict(schema_version=1,purpose='Future extraction/retrieval evaluation, not ingestion or parser selection',
        reference_version=(previous.get('reference_version',1)+int(revision)) if previous else 1,
        frozen_at_utc=previous['frozen_at_utc'] if previous and not revision else datetime.now(timezone.utc).isoformat(),
        annotation_status='source_checked',independent_human_review=False,
        constructed_after_parser_test=True,parser_protocol_sha256=digest(protocol_path),
        artifacts_sha256=hashes,inputs_sha256=current_inputs,
        source_documents_sha256=source_hashes,reference_text_sha256=reference_hashes)
    if revision:frozen.update(supersedes_freeze_sha256=parent_sha,revision_reason=args.revision_reason,
        revision_scope='18 held-out questions appended; existing 50 questions, 65 extraction chunks and parser settings unchanged')
    elif previous:
        for key in ['supersedes_freeze_sha256','revision_reason','revision_scope']:
            if key in previous:frozen[key]=previous[key]
    if args.freeze and (not frozen_path.exists() or revision):frozen_path.write_text(json.dumps(frozen,indent=2)+'\n')
    report=dict(scope='Source-checked Phase 1 extraction and QA reference preparation',
        extraction_chunks=len(annotations),source_pages=len(annotations),
        by_split=dict(Counter(r['split'] for r in annotations)),by_dataset=dict(Counter(r['dataset'] for r in annotations)),
        entity_mentions=sum(len(r['entities']) for r in annotations),relations=sum(len(r['relations']) for r in annotations),
        entity_types=dict(Counter(e['type'] for r in annotations for e in r['entities'])),
        entities_absent_exactly_from_parser=sum(not e['observable_exactly_in_parser_output'] for r in annotations for e in r['entities']),
        max_reference_chunk_tokens=max(r['token_count'] for r in annotations),
        questions=len(questions),question_kinds=dict(Counter(q['kind'] for q in questions)),
        questions_by_split=dict(Counter(q['split'] for q in questions)),
        questions_by_dataset=dict(Counter('+'.join(sorted({by_id[k]['dataset'] for k in q['context_chunk_ids']})) for q in questions)),
        source_groups=len({r['group_id'] for r in annotations}),independent_human_review=False,
        inter_rater_agreement=dict(status='not_measured',reason='No independent second annotation is available; no Cohen kappa is claimed.'),
        freeze_status='frozen' if frozen_path.exists() else 'draft',
        reference_version=frozen['reference_version'],
        artifacts_sha256={str((directory/n).relative_to(ROOT)):digest(directory/n) for n in [*payloads,*(['freeze.json'] if frozen_path.exists() else [])]},
        inputs_sha256={str(p.relative_to(ROOT)):digest(p) for p in inputs},
        limitations=['References are source-checked with template-assisted span selection, not independent human gold.',
            'Annotations cover the declared field inventory, not every free-text entity or possible ontology relation.',
            'The field-oriented reference schema is a starter evaluation schema; the extraction owner must document any ontology mapping.',
            'Synthetic insurance examples, real insurance proposal terms and non-insurance form controls are labeled separately.',
            'Illustrated amounts, underwriting questions and synthetic specimens must not become actual customer facts.',
            'References use corrected source text; exact visibility flags preserve upstream parser misses rather than inventing extracted evidence.',
            'Questions are document-scoped, source-authored and do not establish open-domain retrieval performance.',
            'These new extraction/QA annotations were constructed after parser evaluation and were not used to tune the frozen parser.',
            'No entity/relation extractor, retrieval model, knowledge graph or web app is implemented or evaluated here.',
            'No independent double annotation or inter-rater agreement is claimed.'])
    (ROOT/'reports/reference_benchmarks.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['extraction_chunks','by_split','by_dataset','entity_mentions','relations','questions','question_kinds','questions_by_split']},indent=2))


if __name__=='__main__': main()
