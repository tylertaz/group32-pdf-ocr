"""Validate human-attested transcript submissions; never promote drafts automatically."""
from datetime import datetime


def validate_record(record,expected):
    if record.get('review_id')!=expected['review_id'] or record.get('source_sha256')!=expected['source_sha256']:
        raise ValueError('Review/source identity mismatch')
    status=record.get('status','needs_human_review')
    if record.get('review_type')=='provisional':
        if status not in {'provisional_review','needs_adjudication','needs_human_review'} or record.get('human_attestation') is True:
            raise ValueError('A provisional draft cannot claim verified human review')
        return None
    if status=='provisional_review':
        if record.get('human_attestation') is True:
            raise ValueError('A provisional draft cannot claim human attestation')
        return None
    if status=='needs_human_review':
        return None
    if status not in {'verified','needs_adjudication'}:
        raise ValueError('Unknown review status')
    if record.get('review_type')!='human' or record.get('human_attestation') is not True:
        raise ValueError('Human review and explicit attestation are required')
    if not isinstance(record.get('reviewer'),str) or not record['reviewer'].strip():
        raise ValueError('A human reviewer name is required')
    if record.get('source_checked') is not True:
        raise ValueError('Original source must be checked')
    if not isinstance(record.get('text'),str):
        raise ValueError('Transcript must be text')
    date=datetime.fromisoformat(record.get('reviewed_at_utc','').replace('Z','+00:00'))
    if date.tzinfo is None:
        raise ValueError('Review timestamp must include a timezone')
    if status=='verified':
        if record.get('reading_order_checked') is not True:
            raise ValueError('Reading order must be checked')
        if record.get('tables_checked') not in {'yes','not_applicable'}:
            raise ValueError('Table text must be checked or explicitly absent')
        if record.get('unresolved_text') is not False:
            raise ValueError('Unresolved text needs adjudication, not verified scoring')
        if not record['text'].strip() and record.get('blank_page') is not True:
            raise ValueError('Empty transcript needs an explicit blank-page decision')
    return dict(record,reviewer=record['reviewer'].strip(),
                reading_order_checked=record.get('reading_order_checked',False),
                tables_checked=record.get('tables_checked','pending'))
