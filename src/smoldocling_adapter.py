"""Mark VLM text and locations as predictions while retaining source-page links."""
from src.docling_adapter import adapt_document


def adapt_page(saved,entry,page_number,dimensions):
    result=adapt_document(saved['document'],saved['ordered_refs'],entry,{1:dimensions},saved['elapsed_seconds'])[0]
    result.update(page=page_number,method='smoldocling',route='smoldocling_vlm',
                  text_origin='model_generated',bbox_origin='model_predicted',
                  provenance_status='source_page_linked; generated_text_not_independently_verified',
                  generation=saved['generation'],
                  elapsed_scope='per-page processor, generation and DocTags parsing; excludes rendering and model initialization')
    result['tables_status']='smoldocling_generated_structure'
    if saved['generation']['truncated']:
        result['warnings'].append('Generation reached token/time limit without an end token; output may be incomplete.')
    if not result['text'].strip():
        result['warnings'].append('No text decoded; included as empty prediction in evaluation.')
    return result
