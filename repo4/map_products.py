# -*- coding: utf-8 -*-
"""map_products.py — страницы заголовков для decision/tech JSON."""
import json
import re
import subprocess
import sys


def norm(s):
    return re.sub(r'[^0-9a-zа-яё]', '', s.lower().replace('ё', 'е'))


def main(json_path, pdf_path, out_json, level_max=2):
    data = json.load(open(json_path, encoding='utf-8'))
    blocks = data.get('blocks', [])
    heads = [b['text'] for b in blocks if b['kind'] in ('h1', 'h2')]
    txt = subprocess.check_output(['pdftotext', pdf_path, '-']).decode('utf-8', 'replace')
    pages = [norm(x) for x in txt.split('\f')]
    # start after last TOC page (dots / Содержание)
    raw = txt.split('')
    start = 0
    for i, pg in enumerate(raw):
        if '....' in pg and 'Содержание' in pg:
            start = i + 1
            break
    res = []
    cur = start
    for h in heads:
        key = norm(h)[:28]
        found = None
        for i in range(cur, len(pages)):
            if key and key in pages[i]:
                found = i
                break
        if found is None:
            found = cur
        res.append(found + 1)
        cur = found
    json.dump(res, open(out_json, 'w', encoding='utf-8'), ensure_ascii=False)
    print('mapped', len(res), 'heads;', res[:5])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
