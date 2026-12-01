import re

token_re = re.compile(r'\w+(?:[-./,]\w+)*')


def tokenize(text):

    if not text:
        return []
    tokens = []
    for match in token_re.finditer(text):
        tok = match.group(0).lower()
        tokens.append(tok)
        
        if any(c.isalpha() for c in tok):
            parts = re.split('[-./,]', tok)
            parts = [p for p in parts if not (len(p) == 1 and p.isalpha())]
            for p in parts:
                if p != tok:
                    tokens.append(p)

        elif any(c in tok for c in ',.') and tok.replace(',','').replace('.','').isdigit():
            no_comma = tok.replace(',', '')
            if no_comma != tok:
                tokens.append(no_comma)
            if '.' in no_comma:
                int_part = no_comma.split('.', 1)[0]
                if int_part != no_comma:
                    tokens.append(int_part)
    return tokens
