r'''
BM25-compatible tokenizer for Phase 4 retrieval.
'''
import re

token_re = re.compile(r'\w+(?:[-./,]\w+)*')


def tokenize(text):
    r'''
    Tokenize text for BM25: lowercase, regex \w+(?:[-./,]\w+)*, add parts for tokens with letters, add comma-free and integer forms for numbers with thousands commas/decimals.
    '''
    if not text:
        return []
    tokens = []
    for match in token_re.finditer(text):
        tok = match.group(0).lower()
        tokens.append(tok)
        # If token has any letter, split on [-./,], drop single-letter alpha parts, add all remaining parts as extra tokens
        if any(c.isalpha() for c in tok):
            parts = re.split('[-./,]', tok)
            parts = [p for p in parts if not (len(p) == 1 and p.isalpha())]
            for p in parts:
                if p != tok:
                    tokens.append(p)
        # If token is a number with commas/decimals, add comma-free and integer forms
        elif any(c in tok for c in ',.') and tok.replace(',','').replace('.','').isdigit():
            no_comma = tok.replace(',', '')
            if no_comma != tok:
                tokens.append(no_comma)
            if '.' in no_comma:
                int_part = no_comma.split('.', 1)[0]
                if int_part != no_comma:
                    tokens.append(int_part)
    return tokens
