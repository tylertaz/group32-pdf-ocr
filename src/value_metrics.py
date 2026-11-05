"""Text-level currency retention; this is not table-structure evaluation."""
import re
import unicodedata
from collections import Counter
from decimal import Decimal, InvalidOperation


def currency_values(text):
    values=Counter()
    text=unicodedata.normalize('NFKC',text)
    # VLMs may serialize a footnote as $^{8}$. Its closing math delimiter
    # must not turn the following year or line number into a dollar amount.
    text=re.sub(r'\$\s*\^\{[^{}]*\}\s*\$', '', text)
    for symbol,number in re.findall(r'([€$£])\s*([0-9][0-9,]*(?:\.[0-9]+)?)',text):
        try:
            values[(symbol,str(Decimal(number.replace(',','')).normalize()))]+=1
        except InvalidOperation:
            continue
    return values


def currency_retention(pairs):
    expected=predicted=matched=0
    for reference,prediction in pairs:
        gold,actual=currency_values(reference),currency_values(prediction)
        expected+=sum(gold.values())
        predicted+=sum(actual.values())
        matched+=sum((gold & actual).values())
    return dict(expected_occurrences=expected,predicted_occurrences=predicted,matched_occurrences=matched,
                recall=matched/expected if expected else None,
                precision=matched/predicted if predicted else None)
