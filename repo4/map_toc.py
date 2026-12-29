# -*- coding: utf-8 -*-
"""map_toc.py — сопоставляет заголовки документа страницам PDF."""
import json
import re
import subprocess
import sys
from lxml import etree
import restyle_docx as R


def norm(s):
    return re.sub(r'[^0-9a-zа-яё]', '', s.lower().replace('ё', 'е'))


def main(xml_path, pdf_path, out_json):
    root = etree.parse(xml_path).getroot()
    body = root.find(R.W + 'body')
    heads = [h[0] for h in R.collect_headings(body)]
    txt = subprocess.check_output(['pdftotext', pdf_path, '-']).decode('utf-8', 'replace')
    pages = [norm(x) for x in txt.split('\f')]
    # start after "Правило реестра (3.4/1.80" block
    start = 0
    for i, pg in enumerate(pages):
        if 'правилореестра34180' in pg:
            start = i
    res = []
    cur = start
    for h in heads:
        key = norm(h)[:32]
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
    print('mapped', len(res), 'headings; first', res[:5], 'last', res[-3:])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
