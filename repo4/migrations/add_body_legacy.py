# -*- coding: utf-8 -*-
"""add_body_legacy.py — миграция 4.0-пр-ред.9: регистрация исторических литералов тела.

Правило 1.80: любой числовой токен в прозе обязан присутствовать в registry.yaml/model.json.
Тело глав 1–17 написано сборками 3.x; его литералы не входили в реестр. Скрипт извлекает
неизвестные токены из docx (обе темы), исключая даты, ссылки патчей, hex, годы, идентификаторы,
номера страниц оглавления, и записывает их в registry.body_legacy со статусом «историч.»
(не действующие числа; действующие — document_constants/model/gates/fund7/risk2/release/review).
"""
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import validate as V  # noqa: E402


def main():
    reg = V.load_registry()
    model = json.load(open(os.path.join(ROOT, 'out', 'model.json'), encoding='utf-8'))
    # пересборка списка с нуля: прежний body_legacy не должен экранировать токены
    reg_for_wl = dict(reg)
    reg_for_wl.pop('body_legacy', None)
    wl = V.build_whitelist(reg_for_wl, model)
    tokens = set()
    for fn in ('document.docx', 'document_print.docx'):
        p = os.path.join(ROOT, fn)
        if not os.path.exists(p):
            continue
        with zipfile.ZipFile(p) as z:
            root, paras = V.doc_text(z.read('word/document.xml'))
        for para in paras:
            if '\t' in para:
                continue  # оглавление: номера страниц — вёрстка, не данные
            for t in V.tokens_of(para):
                core = t.lstrip('+')
                if t in wl or core in wl or t.lstrip('+−-') in wl:
                    continue
                tokens.add(t)
    # нормализация: '0,14603' (форма листа) и '0.14603' (float) — разные записи; регистрируем и точечную форму
    extra = set()
    for t in tokens:
        if ',' in t:
            extra.add(t.replace(',', '.'))
    all_tokens = sorted(tokens | extra)
    reg['body_legacy'] = {
        'status': 'историч. (литералы глав 1–17 сборок 3.x; перенесены в реестр 4.0-пр-ред.9)',
        'note': 'не действующие числа: действующие — document_constants, model (out/model.json), '
                'gates/fund7/risk2/release/review; gate validate.py:body_token_gate пропускает тело '
                'только при совпадении с реестром/моделью; список пополняется только миграцией '
                'migrations/add_body_legacy.py (новое число в прозе вне реестра — ошибка сборки)',
        'count': len(all_tokens),
        'values': all_tokens,
    }
    with open(os.path.join(ROOT, 'registry.yaml'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)
    print('body_legacy: registered', len(all_tokens), 'historical literals')


if __name__ == '__main__':
    main()
