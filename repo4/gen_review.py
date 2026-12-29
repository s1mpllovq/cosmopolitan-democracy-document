# -*- coding: utf-8 -*-
"""gen_review.py — Приложение И «Содержательные пункты рецензии вне модельного периметра»."""
import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    reg = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    r = reg['review_outside']
    B = []
    B.append({'kind': 'h1', 'text': 'Приложение И. Сборка ' + r['build'] +
              ': содержательные пункты рецензии вне модельного периметра (И.1–И.4)'})
    B.append({'kind': 'p', 'text': r['preface']})
    for i, sec in enumerate(r['sections'], 1):
        B.append({'kind': 'h2', 'text': f'И.{i}. {sec["title"]}'})
        for it in sec['items']:
            B.append({'kind': 'p', 'text': '• ' + it})
    imp = reg.get('review_impl', {}).get('items', [])
    if imp:
        B.append({'kind': 'h2', 'text': 'И.5. Реестр внедрения: пункт → раздел → статус'})
        rows = [['Пункт', 'Раздел', 'Что внедрено', 'Статус']]
        for x in imp:
            rows.append([x['id'], x['section'], x['title'], 'внедрено'])
        B.append({'kind': 'table', 'rows': rows, 'caption': 'Таблица И.5 (T-IMPL). Реестр внедрения содержательных пунктов И.1–И.4 в главы 4.0-пр-ред.8.'})
    out = {'build': r['build'], 'status': r['status'], 'blocks': B}
    with io.open(os.path.join(HERE, 'out', 'review.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('review blocks', len(B))


if __name__ == '__main__':
    main()
