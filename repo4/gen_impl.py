# -*- coding: utf-8 -*-
"""gen_impl.py — внедрение пунктов И.1–И.4 в главы (реестр review_impl)."""
import io, json, os
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    reg = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    r = reg['review_impl']
    blocks = []
    for x in r['items']:
        blocks.append({'kind': 'impl', 'id': x['id'], 'section': x['section'], 'heading': x.get('heading'),
                       'title': x['title'], 'text': x['text']})
    out = {'build': r['build'], 'status': r['status'], 'blocks': blocks}
    with io.open(os.path.join(HERE, 'out', 'impl.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('impl blocks', len(blocks))


if __name__ == '__main__':
    main()
