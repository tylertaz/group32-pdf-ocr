"""spaCy NER component of the classical baseline (en_core_web_sm), mapped to ontology types."""
import functools

SPACY_TO_ONTOLOGY = {
    'PERSON': 'Person', 'ORG': 'Organization', 'DATE': 'Date', 'MONEY': 'Money',
    'GPE': 'TextValue', 'LOC': 'TextValue', 'PRODUCT': 'Product', 'CARDINAL': 'Number',
}
MODEL = 'en_core_web_sm'


@functools.lru_cache(maxsize=1)
def nlp():
    import spacy
    return spacy.load(MODEL)


def model_info():
    import spacy
    meta = nlp().meta
    return {'spacy': spacy.__version__, 'model': f"{meta['lang']}_{meta['name']}", 'model_version': meta['version']}


def entities(text):
    """[(start, end, text, ontology_type, spacy_label)] over the chunk text."""
    doc = nlp()(text)
    return [(e.start_char, e.end_char, e.text, SPACY_TO_ONTOLOGY[e.label_], e.label_)
            for e in doc.ents if e.label_ in SPACY_TO_ONTOLOGY]


@functools.lru_cache(maxsize=4096)
def type_of_value(value):
    """Type a stand-alone value string with spaCy; None when no entity covers most of it."""
    doc = nlp()(value)
    for ent in doc.ents:
        if ent.label_ in SPACY_TO_ONTOLOGY and len(ent.text) >= 0.6 * len(value.strip()):
            return SPACY_TO_ONTOLOGY[ent.label_]
    return None
