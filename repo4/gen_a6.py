# -*- coding: utf-8 -*-
"""gen_a6.py — генерирует абзацы А.6 (ЗАКРЫТЫ / ЧАСТИЧНО / ОТКРЫТЫ) из defects.yaml.

Пишет out/a6.json: {"closed": "...", "partial": "...", "open": "..."}.
Правило: А.6 — только из реестра дефектов; ручные пересказы статусов запрещены.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))['versions']['patch']


def main():
    d = json.load(open(os.path.join(HERE, 'defects.yaml'), encoding='utf-8'))
    defects = d['defects']
    closed, partial, open_ = [], [], []
    for x in sorted(defects, key=lambda z: (str(z.get('priority', 9)), z['id'])):
        s = x.get('status', 'open')
        entry = f"{x['id']} — {x['title']} ({x.get('evidence', '')})"
        if s == 'closed':
            closed.append(entry)
        elif s == 'partial':
            partial.append(entry)
        else:
            open_.append(entry)
    out = {
        'closed': ('ЗАКРЫТЫ (действующий статус; ' + BUILD + '; генерируется из defects.yaml): ' +
                   '; '.join(closed) + '.'),
        'partial': ('ЧАСТИЧНО (закрыты частично; ' + BUILD + '): ' +
                    ('; '.join(partial) if partial else 'нет — все дефекты закрыты счётом или редактурной правкой') + '.'),
        'open': ('ОТКРЫТЫ (переносятся в следующую сборку с приоритетом; ' + BUILD + '): ' +
                 ('; '.join(open_) if open_ else 'нет — открытых дефектов не осталось; ворота З.3 пройдены') + '.'),
    }
    with open(os.path.join(HERE, 'out', 'a6.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('closed', len(closed), 'partial', len(partial), 'open', len(open_))


if __name__ == '__main__':
    main()
