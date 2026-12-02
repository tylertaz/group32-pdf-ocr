"""Reference-anchor ordering and numeric table-cell checks for parsing evaluation."""
import unicodedata
from src.value_metrics import currency_values


def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC',text or '').split()).casefold()


def reading_order(text,anchors):
    text=normalized(text)
    positions=[text.find(normalized(anchor)) for anchor in anchors]
    matched=[(i,p) for i,p in enumerate(positions) if p>=0]
    pairs=[(left,right) for k,left in enumerate(matched) for right in matched[k+1:]]
    inversions=sum(a[1]>b[1] for a,b in pairs)
    return dict(expected_anchors=len(anchors),matched_anchors=len(matched),
        compared_pairs=len(pairs),inverted_pairs=inversions,
        inversion_rate=inversions/len(pairs) if pairs else None,
        order_indeterminate=len(matched)<2)


def numeric_table_cells(candidate_tables,gold_cells):
    if not gold_cells or not gold_cells[0]:
        raise ValueError('Reference table requires headers and rows')
    headers=gold_cells[0];results=[]
    if any(len(row)!=len(headers) for row in gold_cells):
        raise ValueError('Reference table must be rectangular')
    for row_index,row in enumerate(gold_cells[1:],1):
        for column_index,expected in enumerate(row[1:],1):
            gold_value=currency_values(expected)
            if not gold_value:
                continue
            correct=False
            for table in candidate_tables:
                grid=table.get('cells',[])
                for header_index,predicted_headers in enumerate(grid):
                    normalized_headers=[normalized(v) for v in predicted_headers]
                    if normalized(headers[0]) not in normalized_headers or normalized(headers[column_index]) not in normalized_headers:
                        continue
                    row_label_column=normalized_headers.index(normalized(headers[0]))
                    value_column=normalized_headers.index(normalized(headers[column_index]))
                    for predicted_row in grid[header_index+1:]:
                        if max(row_label_column,value_column)>=len(predicted_row):continue
                        if normalized(predicted_row[row_label_column])==normalized(row[0]) and currency_values(predicted_row[value_column] or '')==gold_value:
                            correct=True
            results.append(dict(row=row_index,column=column_index,correct=correct))
    return dict(expected_numeric_cells=len(results),correct_numeric_cells=sum(r['correct'] for r in results),
                cell_results=results)
