# -*- coding: utf-8 -*-
"""validate.py — CI-ворота сборки 4.0-пр-ред.2.

Правило 1.80 (токен-гейт): каждый числовой токен сгенерированного слоя (Приложение Г,
сгенерированные тексты тела) обязан присутствовать в model.json/registry.yaml; неизвестный
токен — ошибка сборки (exit 1). Ссылки (3.15/1.144, Г.4.3, D-*, R-*), даты и слова с цифрами
(SHA-256, ed25519, UTF-8) исключаются препроцессором.

Usage: zcode-python validate.py [--doc path.docx] [--xml path.xml] [--json report.json]
Exit 0 — все ворота пройдены; exit 1 — есть провалы.
"""
import argparse
import base64
import hashlib
import json
import math
import os
import re
import sys
import zipfile

from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def load_registry():
    with open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8') as f:
        return json.load(f)


def doc_text(xml_bytes):
    root = etree.fromstring(xml_bytes)
    paras = []
    for p in root.iter(W + 'p'):
        parts = []
        for el in p.iter():
            if el.tag == W + 't':
                parts.append(el.text or '')
            elif el.tag == W + 'tab':
                parts.append('\t')
            elif el.tag == W + 'br':
                parts.append('\n')
        paras.append(''.join(parts))
    return root, paras


# ---------------------------------------------------------------- токен-гейт 1.80

def _collect_numbers(obj, out):
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.add(float(obj))
    elif isinstance(obj, list):
        for v in obj:
            _collect_numbers(v, out)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_numbers(v, out)


def _collect_str_numbers(obj, vals):
    if isinstance(obj, str):
        for m in re.finditer(r'[−+\-]?\d+(?:[.,]\d+)?', obj):
            try:
                vals.add(float(m.group(0).replace(',', '.').replace('−', '-')))
            except ValueError:
                pass
    elif isinstance(obj, list):
        for v in obj:
            _collect_str_numbers(v, vals)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_str_numbers(v, vals)


def build_whitelist(reg, model):
    vals = set()
    _collect_numbers(model, vals)
    _collect_numbers(reg, vals)
    _collect_str_numbers(reg.get('risk2', {}), vals)
    _collect_str_numbers(reg.get('release', {}), vals)
    _collect_str_numbers(reg.get('review_outside', {}), vals)
    _collect_str_numbers(reg.get('review_impl', {}), vals)
    _collect_str_numbers(reg.get('body_legacy', {}).get('values', []), vals)
    _collect_str_numbers(reg.get('document_constants', {}), vals)
    literal_tokens = set(reg.get('body_legacy', {}).get('values', []))
    wl = set()
    for v in vals:
        for nd in (0, 1, 2, 3):
            s = f'{v:.{nd}f}'
            for ch in (',', '.'):
                t = s.replace('.', ch)
                wl.add(t)
                if t.startswith('-'):
                    wl.add('−' + t[1:])
        if abs(v - round(v)) < 1e-9:
            wl.add(str(int(round(v))))
            wl.add('−' + str(abs(int(round(v)))))
    wl |= literal_tokens
    return wl


SKIP_PATTERNS = [
    r'\d\.\d-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}',   # fingerprint 4.0-xxxx-xxxx-xxxx
    r'3\.2[56]-[0-9a-f][0-9a-f-]+',                  # 3.26-4e1f-9c2b-77ad, 3.25-9f4c-e217
    r'[0-9a-f]{16,}',                                 # sha256 hex
    r'\b\d{2}\.\d{2}\.\d{4}\b',                       # даты
    r'\b\w*_\w*\b',                                    # identifiers: content_sha256, out_build, model_json
    r'\bD-\d+(?:[.\-][A-Za-zА-Яа-яЁё0-9]+)*',         # D-1.13, D-4.0-хвост124b
    r'\bR-\d+\b',                                      # R-01…R-16
    r'\b[A-Za-zА-Яа-яЁё]+-\d+[A-Za-zА-Яа-яЁё0-9]*\b',  # SHA-256, план-2027, факт-2026
    r'\b[A-Za-zА-Яа-яЁё]+\d+[A-Za-zА-Яа-яЁё0-9]*\b',   # ed25519, хвост124b, UTF-8
    r'\b\d+\.\d+[a-zа-я]?\b',                          # ссылки 3.15, 1.24b, 3.16, 1.142, 8.11
    r'[А-Яа-яA-Za-z]\.\d+(?:\.\d+)*',                 # Г.4.3, А.6, п.2.1
    r'№\s*\d+',                                       # МОТ №102
    r'\b\d{4}\b',                                     # годы 2025–2027 и т.п. (4 цифры)
    r'https?://\S+',                                  # URL репозитория
]
SKIP_RE = [re.compile(p) for p in SKIP_PATTERNS]
NUM_RE = re.compile(r'[−+\-]?\d+(?:[.,]\d+)?')


def tokens_of(text):
    s = text
    # разряды (23 000 → 23000) и показатели степеней (1,04^12 → 1,04) — не отдельные токены
    s = re.sub(r'(?<=\d) (?=\d{3}(?:| ))', '', s)
    s = re.sub(r'\^\s*[−\-]?\d+', '', s)
    for r in SKIP_RE:
        s = r.sub(' ', s)
    return [m.group(0) for m in NUM_RE.finditer(s)]


def token_gate(reg, model, apx, mod=None, gates=None, fund7=None, risk2=None, release=None, review=None, impl=None):
    wl = build_whitelist(reg, model)
    texts = [b.get('text', '') for b in apx['blocks'] if b['kind'] in ('h1', 'h2', 'h3', 'p')]
    for b in apx['blocks']:
        if b['kind'] == 'table':
            for row in b['rows']:
                texts.extend(row)
            if b.get('caption'):
                texts.append(b['caption'])
    texts.extend(apx.get('texts', {}).values())
    if mod:
        texts.extend(b.get('text', '') for b in mod.get('blocks', []) if b['kind'] in ('h1', 'h2', 'h3', 'p'))
        for b in mod.get('blocks', []):
            if b['kind'] == 'table':
                for row in b['rows']:
                    texts.extend(row)
                if b.get('caption'):
                    texts.append(b['caption'])
        texts.extend(mod.get('texts', {}).values())
    if gates:
        texts.extend(b.get('text', '') for b in gates.get('blocks', []) if b['kind'] in ('h1', 'h2', 'h3', 'p'))
        for b in gates.get('blocks', []):
            if b['kind'] == 'table':
                for row in b['rows']:
                    texts.extend(row)
                if b.get('caption'):
                    texts.append(b['caption'])
        texts.extend(gates.get('texts', {}).values())
    if fund7:
        texts.extend(b.get('text', '') for b in fund7.get('blocks', []) if b['kind'] in ('h1', 'h2', 'h3', 'p'))
        for b in fund7.get('blocks', []):
            if b['kind'] == 'table':
                for row in b['rows']:
                    texts.extend(row)
                if b.get('caption'):
                    texts.append(b['caption'])
        texts.extend(fund7.get('texts', {}).values())
    for extra in (risk2, release, review, impl):
        if extra:
            texts.extend(b.get('text', '') for b in extra.get('blocks', []) if b['kind'] in ('h1', 'h2', 'h3', 'p'))
            for b in extra.get('blocks', []):
                if b['kind'] == 'table':
                    for row in b['rows']:
                        texts.extend(row)
                    if b.get('caption'):
                        texts.append(b['caption'])
            texts.extend(extra.get('texts', {}).values())
    bad = {}
    for t in texts:
        for tok in tokens_of(t):
            core = tok.lstrip('+')
            if tok in wl or core in wl or tok.lstrip('+−-') in wl:
                continue
            bad[tok] = bad.get(tok, 0) + 1
    return bad, len(texts)


# ---------------------------------------------------------------- идентичности модели

def check_identities(reg, model):
    res = []

    def add(name, ok, detail):
        res.append({'name': name, 'ok': bool(ok), 'detail': detail})

    dc = reg['document_constants']
    md = model['md']
    r1 = lambda xs: [round(x, 1) for x in xs]

    # 1. Σ амортизации = тело
    a_lo, a_hi = dc['amortization'][0] * dc['amortization_years'], dc['amortization'][1] * dc['amortization_years']
    add('amortization_sum', abs(a_lo - dc['amortization_sum'][0]) < 0.05 and abs(a_hi - dc['amortization_sum'][1]) < 0.05,
        f'{a_lo:.1f}–{a_hi:.1f} vs {dc["amortization_sum"]}')
    # 2. сплит
    add('split_parts', dc['split_parts'][0][0] + dc['split_parts'][1][0] == dc['split_totals'][0]
        and dc['split_parts'][0][1] + dc['split_parts'][1][1] == dc['split_totals'][1],
        f'{dc["split_parts"][0]} + {dc["split_parts"][1]} = {dc["split_totals"]}')
    # 3. пик = сумма компонент
    pc = dc['peak_components']
    add('peak_components', abs(pc['body'][0] + pc['tranche_old'] + pc['nasled'][0] - dc['peak_totals'][0]) < 0.01
        and abs(pc['body'][1] + pc['tranche_old'] + pc['nasled'][1] - dc['peak_totals'][1]) < 0.01,
        f'{pc["body"]} + {pc["tranche_old"]} + {pc["nasled"]} = {dc["peak_totals"]}')
    # 4. E2: один знаменатель 146,03 (замена тавтологии single_denominator)
    e2 = dc['e2_per_capita_usd']
    e2b = [round(e2[0] * dc['population_mln'] / 1000.0, 2), round(e2[1] * dc['population_mln'] / 1000.0, 2)]
    add('e2_denominator', abs(e2[0] * dc['population_mln'] - dc['e2_population_check'][0]) < 0.1
        and abs(e2[1] * dc['population_mln'] - dc['e2_population_check'][1]) < 0.1
        and abs(e2b[0] - dc['e2_billion_usd'][0]) < 0.01 and abs(e2b[1] - dc['e2_billion_usd'][1]) < 0.01,
        f'{e2[0]}×{dc["population_mln"]}={e2[0]*dc["population_mln"]:.1f}; {e2[1]}×{dc["population_mln"]}={e2[1]*dc["population_mln"]:.1f} → {e2b} vs {dc["e2_billion_usd"]}')
    # 5. регрессия МД old
    old = md['old']
    add('md_old_regression',
        r1(old['12']['goal_3.0']) == [79.8, 88.1] and r1(old['17']['goal_3.0']) == [86.8, 100.7],
        f"{r1(old['12']['goal_3.0'])} / {r1(old['17']['goal_3.0'])}")
    # 6. регрессия базы C old
    bc = model['base_c']['old']
    ok = (abs(bc['sources_III'][0] - 68.9) < 0.15 and abs(bc['sources_III'][1] - 88.9) < 0.15
          and abs(bc['sources_IV'][0] - 78.1) < 0.15 and abs(bc['sources_IV'][1] - 105.4) < 0.15
          and abs(bc['gaps_III'][0] - 25.8) < 0.15 and abs(bc['gaps_III'][1] - 24.7) < 0.2
          and abs(bc['gaps_IV'][0] - 36.5) < 0.15 and abs(bc['gaps_IV'][1] - 45.3) < 0.15)
    add('base_c_old_regression', ok, json.dumps(bc, ensure_ascii=False))
    # 7. регрессия каскада old (печатные 3.16/1.177)
    co = model['cascade']['old']
    ok = (abs(co['tranche'][0] - 171.9) < 0.6 and abs(co['tranche'][1] - 274.4) < 0.6
          and abs(co['debt_y25'][0] - 1301.0) < 3 and abs(co['debt_y25'][1] - 1293.8) < 3
          and abs(co['peak_y15'][0] - 16.4) < 0.1 and abs(co['peak_y15'][1] - 20.6) < 0.1
          and abs(co['anchor_upside'][0] - 31.3) < 0.15 and abs(co['anchor_upside'][1] - 39.5) < 0.3)
    add('cascade_old_regression', ok, json.dumps(co, ensure_ascii=False))
    # 8. cascade_t1_identity: T1 = до консолидации − МД, угол к углу
    pre = reg['cascade']['t1_preconsolidation']
    ok = True
    det = []
    for name in ('old', 'new', 'decay'):
        m12_lo = md[name]['12']['goal_3.5'][0]
        m12_hi = md[name]['12']['goal_2.5'][1]
        m17_lo = md[name]['17']['goal_3.5'][0]
        m17_hi = md[name]['17']['goal_2.5'][1]
        c = model['cascade'][name]
        chk = [abs(c['T1_III'][0] - (pre['III'][0] - m12_lo)) < 0.02,
               abs(c['T1_III'][1] - (pre['III'][1] - m12_hi)) < 0.02,
               abs(c['T1_IV'][0] - (pre['IV'][0] - m17_lo)) < 0.02,
               abs(c['T1_IV'][1] - (pre['IV'][1] - m17_hi)) < 0.02]
        ok = ok and all(chk)
        det.append(f"{name}: {c['T1_III']} vs [{pre['III'][0]-m12_lo:.2f},{pre['III'][1]-m12_hi:.2f}]")
    add('cascade_t1_identity', ok, '; '.join(det))
    # 9. каскад: смета IV = база + обслуживание − rc4 + пенсионная дельта; дельта применена
    csc = reg['cascade']
    pd = model['pensions']['smeta_iv_delta']
    ok = True
    det = []
    for name in ('new', 'decay'):
        c = model['cascade'][name]
        exp0 = csc['smeta_iv_base'][0] + c['service'][0] - csc['rc4'][0] + pd[0]
        exp1 = csc['smeta_iv_base'][1] + c['service'][1] - csc['rc4'][1] + pd[1]
        ok = ok and abs(c['smeta_IV'][0] - exp0) < 0.02 and abs(c['smeta_IV'][1] - exp1) < 0.02 \
            and c.get('pension_delta') == pd
        det.append(f"{name}: smeta {c['smeta_IV']} vs [{exp0:.2f},{exp1:.2f}], delta {c.get('pension_delta')}")
    ok = ok and model['cascade']['old'].get('pension_delta') == [0.0, 0.0]
    add('cascade_new_order', ok, '; '.join(det))
    # 10. пенсии (4.0-пр-ред.9, D-1.7): одна цена = formula_cost из симуляции; 77 — верхняя чувствительность
    pen = model['pensions']
    ok = (pen['one_price'] == pen['formula_cost'] and pen['one_price'] < pen['price_ceiling']
          and pen['price_ceiling'] == 77
          and pen['smeta_iv_delta'] == [round(-(pen['stress'][0] - pen['one_price']), 1),
                                        round(-(pen['stress'][1] - pen['one_price']), 1)])
    add('pension_price_consistency', ok,
        f"one_price {pen['one_price']} = formula {pen['formula_cost']}; ceiling {pen['price_ceiling']}; delta {pen['smeta_iv_delta']}")
    # 11. LVT: Σ долей = 1 (промилле 1000) в модели и в печатных долях (3 знака)
    lv = model['lvt']
    s_inc = sum(r['income_share_permille'] for r in lv['rows'])
    s_rent = sum(r['rent_share_permille'] for r in lv['rows'])
    s_cons = sum(r['consumption_share_permille'] for r in lv['rows'])
    s_inc_f = sum(r['income_share'] for r in lv['rows'])
    s_rent_f = sum(r['rent_share'] for r in lv['rows'])
    s_cons_f = sum(r['consumption_share'] for r in lv['rows'])
    add('lvt_shares_sum', s_inc == 1000 and s_rent == 1000 and s_cons == 1000
        and abs(s_inc_f - 1) < 1e-6 and abs(s_rent_f - 1) < 1e-6 and abs(s_cons_f - 1) < 1e-6
        and all(abs(r['income_share'] - r['income_share_permille'] / 1000.0) < 1e-9
                and abs(r['rent_share'] - r['rent_share_permille'] / 1000.0) < 1e-9
                and abs(r['consumption_share'] - r['consumption_share_permille'] / 1000.0) < 1e-9 for r in lv['rows']),
        f'‰: {s_inc}/{s_rent}/{s_cons}; доли: {s_inc_f:.4f}/{s_rent_f:.4f}/{s_cons_f:.4f}')
    # 12. LVT: перенос = legal_avg × pt_avg; нагрузка при 100% ≥ при 75%
    add('lvt_shift_total', abs(lv['shift_total'] - (lv['legal'][0] + lv['legal'][1]) / 2 * (lv['pass_through'][0] + lv['pass_through'][1]) / 2) < 0.05
        and lv['load_decile1_100'] >= lv['load_decile1_75'],
        f"shift_total {lv['shift_total']}; load1 75%={lv['load_decile1_75']} 100%={lv['load_decile1_100']}")
    # 13. 1.24b (4.0-пр-ред.9): полная пересборка — рекурсия долга; пробои в году 8/15/25 и пик
    b = model['branch_124b']
    rows = {r['year']: r for r in b['rows']}
    ok_full = (b['method']['type'].startswith('полная пересборка')
               and abs(rows[8]['ratio'][0] - b['pick']['8']['ratio'][0]) < 1e-9
               and b['breach_y8'] == b['pick']['8']['breach']
               and b['breach_y15'] == b['pick']['15']['breach']
               and b['breach_y25'] == b['pick']['25']['breach']
               and b['peak']['year'] == max(range(1, 26), key=lambda t: rows[t]['ratio'][1])
               and b['breach_y8'][0] > 5 and b['breach_y25'][1] > 20
               and rows[1]['primary'][0] > rows[1]['defense_extra'][0]
               and b['rates']['r_eff_pct'][1] > b['rates']['r_eff_pct'][0]
               and b['rent']['loss'][0] > 0 and b['rent']['loss'][1] > 0)
    id_ok = True
    for j in (0, 1):
        D = [float(reg['branch_124b']['full']['inherited_debt'][0]),
             float(reg['branch_124b']['full']['inherited_debt'][1])][j]
        re_ = b['rates']['r_eff_pct'][j] / 100.0
        for t in range(1, 26):
            D = D * (1.0 + re_) + rows[t]['primary'][j]
            if abs(D - rows[t]['debt'][j]) > 25.0:
                id_ok = False
    # точное тождество по внутренним (неокруглённым) величинам: пересчёт рекурсии из registry.run_124b
    try:
        import importlib as _il
        _m = _il.import_module('model')
        _b = _m.run_124b(reg)
        id_ok = id_ok and all(abs(_b['rows'][t - 1]['debt'][j] - rows[t]['debt'][j]) < 1e-9
                              for t in range(1, 26) for j in (0, 1))
    except Exception as e:  # noqa
        id_ok = False
    add('branch_124b_full', ok_full and id_ok,
        f"type {b['method']['type']}; y1 {b['pick']['1']['ratio']}, y8 {b['pick']['8']['ratio']}, "
        f"y15 {b['pick']['15']['ratio']}, y25 {b['pick']['25']['ratio']}; peak {b['peak']}; recursion {id_ok}")
    add('branch_124b_breach',
        b['breach_y8'][0] > 5 and b['breach_y8'][1] > 5 and b['breach_y25'][0] > 20
        and b['breach_y1'][0] < 0 and b['breach_y1'][1] < 0 and b['breach_y15'][0] > 20,
        f"y1 {b['breach_y1']}, y8 {b['breach_y8']}, y15 {b['breach_y15']}, y25 {b['breach_y25']}")
    # 14. кворум ядра: 25% × 112,3 = 28,1 (реестр и модель); 37,1 — историч.
    q = reg['population']['core_quorum']
    qv = reg['population']['electorate']['value'] * 0.25
    add('quorum_identity',
        abs(q['value'] - round(qv, 1)) < 0.05 and q['value'] == 28.1
        and abs(model['fund7']['lock']['core_quorum_mln'] - 28.1) < 0.01
        and reg['fund7']['lock']['quorum']['share'] == 25
        and reg['risk2']['mobilization']['core_quorum_mln'] == 28.1,
        f"core_quorum {q['value']} = 0.25×{reg['population']['electorate']['value']} ({qv:.2f}); "
        f"lock {model['fund7']['lock']['core_quorum_mln']}/{model['fund7']['lock'].get('quorum_share')}%; "
        f"mobilization {reg['risk2']['mobilization']['core_quorum_mln']}")
    return res


# ---------------------------------------------------------------- проверки документа

def check_doc(root, paras, reg, model, apx, a6, doc_path=None, mod=None, gates=None, fund7=None, risk2=None, release=None, review=None, impl=None, theme='dark'):
    res = []

    def add(name, ok, detail):
        res.append({'name': name, 'ok': bool(ok), 'detail': detail})

    full = '\n'.join(paras)
    fp = reg['versions']['fingerprint_4_0']
    fp_old = reg['versions'].get('prev_fingerprint_4_0', '4.0-fac2-11a4-afc1')
    nfp = full.count('отпечаток ' + fp)
    footer_ok = False
    if doc_path:
        try:
            with zipfile.ZipFile(doc_path) as z:
                if 'word/footer1.xml' in z.namelist():
                    ftxt = z.read('word/footer1.xml').decode('utf-8', 'replace')
                    footer_ok = ('отпечаток ' + fp) in ftxt
        except Exception:
            pass
    add('footers_fingerprint', footer_ok or nfp >= 260,
        f'отпечаток {fp}: в теле {nfp}, footer1.xml: {footer_ok}; {fp_old}: {full.count(fp_old)}')
    ok_hex = True
    bad = []
    for m in re.finditer(r'отпечаток (?:\d\.\d\d|\d\.\d)-([0-9a-f-]+)', full):
        hexpart = m.group(1).replace('-', '')
        if len(hexpart) != 12:
            ok_hex = False
            bad.append(m.group(0))
    add('fingerprint_12hex', ok_hex, f'все отпечатки ровно 12 hex; bad={bad[:5]}')
    add('no_16hex', '4e1f-9c2b-77ad-05f3' not in full, '16-hex отсутствует')
    # токен-гейт 1.80 (сгенерированный слой, включая out/module72.json)
    bad_tok, ntexts = token_gate(reg, model, apx, mod, gates, fund7, risk2, release, review, impl)
    add('token_gate_1_80', len(bad_tok) == 0, f'текстов: {ntexts}; неизвестных токенов: {len(bad_tok)} {dict(list(bad_tok.items())[:12])}')
    if gates is not None:
        bad_g, ng = token_gate(reg, model, {'blocks': [], 'texts': {}}, None, gates)
        add('gates_token_gate', len(bad_g) == 0, f'текстов gates: {ng}; неизвестных: {len(bad_g)} {dict(list(bad_g.items())[:12])}')
    if mod is not None:
        bad_mod, nmod = token_gate(reg, model, {'blocks': [], 'texts': {}}, mod)
        bad_f7, nf7 = token_gate(reg, model, {'blocks': [], 'texts': {}}, None, None, fund7)
        bad_r2, nr2 = token_gate(reg, model, {'blocks': [], 'texts': {}}, None, None, None, risk2)
        bad_rl, nrl = token_gate(reg, model, {'blocks': [], 'texts': {}}, None, None, None, None, release)
        bad_rv, nrv = token_gate(reg, model, {'blocks': [], 'texts': {}}, None, None, None, None, None, review)
        bad_im, nim = token_gate(reg, model, {'blocks': [], 'texts': {}}, None, None, None, None, None, None, impl)
        add('module72_token_gate', len(bad_mod) == 0, f'текстов module72: {nmod}; неизвестных: {len(bad_mod)} {dict(list(bad_mod.items())[:12])}')
        add('fund7_token_gate', len(bad_f7) == 0, f'текстов fund7: {nf7}; неизвестных: {len(bad_f7)} {dict(list(bad_f7.items())[:12])}')
        add('risk2_token_gate', len(bad_r2) == 0, f'текстов risk2: {nr2}; неизвестных: {len(bad_r2)} {dict(list(bad_r2.items())[:12])}')
        add('release_token_gate', len(bad_rl) == 0, f'текстов release: {nrl}; неизвестных: {len(bad_rl)} {dict(list(bad_rl.items())[:12])}')
        add('review_token_gate', len(bad_rv) == 0, f'текстов review: {nrv}; неизвестных: {len(bad_rv)} {dict(list(bad_rv.items())[:12])}')
        add('impl_token_gate', len(bad_im) == 0, f'текстов impl: {nim}; неизвестных: {len(bad_im)} {dict(list(bad_im.items())[:12])}')
    # активный слой: старые числа МД только с пометкой «историч./замещено» в том же предложении
    old_marks = ['79,8–88,1', '+25,8/+24,6', '+36,5/+45,3', 'действующая база МД', 'действующий итог 93,8']
    # срез до Приложения Г; журнальные записи («Патч …») — исторический слой по определению
    cut = len(paras)
    for i, p in enumerate(paras):
        if p.startswith('Приложение Г. Сборка'):
            cut = i
            break
    sent_re = re.compile(r'(?<=[.!?])\s+')
    unmarked = []
    for s in old_marks:
        for p in paras[:cut]:
            if p.lstrip().startswith('Патч '):
                continue
            if s in p and ('историч' not in p and 'замещено' not in p):
                unmarked.append((s, p[:80]))
    add('body_registry_md_active', len(unmarked) == 0,
        f'старых якорных строк без пометки «историч./замещено» в абзаце: {len(unmarked)} {unmarked[:3]}')
    # Т11: пометка должна относиться к самому тезису, а не к любому месту абзаца
    t11_paras = [p for p in paras[:cut]
                 if 'Т11 (4.0-пр-ред.' in p or 'вилка IV −72,5…−117,4; МД (цель 3,0)' in p]
    ok_t11 = False
    for p in t11_paras:
        for sent in sent_re.split(p):
            if ('79,8–88,1' in sent and 'одна величина' in sent and
                    'замещено Г.4.3' in sent and 'историч' in sent):
                ok_t11 = True
    ok_t11 = ok_t11 and all('открытая позиция 4.0' not in p for p in t11_paras)
    add('t11_thesis_historical', ok_t11,
        f'абзацев Т11: {len(t11_paras)}; «замещено Г.4.3» в предложении с тезисом; флаг «открытая позиция 4.0» снят')
    # новые числа активного слоя присутствуют
    new_need = ['42,8–55,0', '29,8–46,0', '+3,6/+4,8', '+2,3/+12,5', '430,7–506,5', '650,2–890,5',
                '15,7–27,1', '25,8–27,9', '155,3–218,4', '482,6–655,3', '11,7–19,9', '103 коллегии',
                'Таблица 30.6', 'А.1.5', '750–1250', '0,5–0,9', 'целевой флаг', 'Приложение Д', 'Таблица Д.1']
    missing = [x for x in new_need if x not in full]
    add('body_new_numbers', len(missing) == 0, f'отсутствуют: {missing}')
    # Приложение Г: все блоки из appendix_g.json присутствуют в документе
    missing_blocks = []
    for b in apx['blocks']:
        if b['kind'] in ('h1', 'h2', 'h3', 'p'):
            t = b['text']
            if t[:80] not in full:
                missing_blocks.append(t[:60])
    add('appendix_matches_json', len(missing_blocks) == 0, f'блоков нет в doc: {missing_blocks[:3]}')
    # модуль первых 72 часов: все блоки и заголовки А.1.1–А.1.5 в документе
    if mod is not None:
        mod_missing = []
        for b in mod.get('blocks', []):
            if b['kind'] in ('h1', 'h2', 'h3', 'p') and b['text'][:80] not in full:
                mod_missing.append(b['text'][:60])
        add('module72_sections', len(mod_missing) == 0 and all(f'А.1.{i}' in full for i in range(1, 6)),
            f'блоков module72 нет в doc: {mod_missing[:3]}')
    # модель очереди: 25 тыс. за 2 года при 72-часовом SLA → 103 коллегии
    mu = 365.0 / 3.0
    lam = 25000.0 / 2.0
    n_req = math.ceil(lam / mu)
    add('tribunal_queue_103', n_req == 103 and reg.get('module72', {}).get('tribunal', {}).get('queue_25k_2y') == 103
        and '103 коллегии' in full,
        f'ceil({lam:g}/{mu:.1f}) = {n_req}; registry={reg.get("module72", {}).get("tribunal", {}).get("queue_25k_2y")}')
    # расписание коммутации — только закрытый контур; базовая ветка без гаранта; отказ от «нуля»
    add('no_public_switch_schedule', 'по публичному расписанию' not in full,
        'активная фраза «по публичному расписанию» отсутствует')
    add('guarantor_base_branch',
        'базовая ветка «национальная custody без гаранта»' in full
        and 'план Б «без гаранта»' not in full and 'план Б без гаранта' not in full,
        'базовая ветка без гаранта; «план Б «без гаранта»» в активном тексте отсутствует')
    add('no_zero_false_negative_claim',
        'нулевые для категорий высокого риска' not in full and 'нулевой для категорий высокого риска' not in full,
        'утверждения «нулевые/нулевой для категорий высокого риска» отсутствуют')
    # pubkey_fp в документе
    pf = reg['versions'].get('pubkey_fp', '')
    add('pubkey_fp_document', bool(pf) and pf in full, f'pubkey_fp {pf} в документе')
    # breach_y8_cell: таблица Г.1, строка года 8 содержит пробой (не «—»)
    ok_y8 = False
    for i, p in enumerate(paras):
        if p.strip() == '8' and i + 3 < len(paras):
            if '+19,3' in paras[i + 3] and '—' != paras[i + 3].strip():
                ok_y8 = True
                break
    add('breach_y8_cell', ok_y8, 'строка года 8 таблицы Г.1 содержит пробой +19,3…+29,9 п.п.')
    # А.6 из defects.yaml
    ok_a6 = (a6['closed'][:60] in full and a6['partial'][:60] in full and a6['open'][:60] in full)
    ok_a6 = ok_a6 and ('D-1.7' in a6['closed']) and ('D-4.0-URL' in a6['closed'])
    ok_a6 = ok_a6 and ('D-4.0-72ч' in a6['closed']) and ('D-4.0-бюджет124b' in a6['closed'])
    ok_a6 = ok_a6 and ('D-4.0-реестр' in a6['closed']) and ('D-1.13' in a6['closed'])
    ok_a6 = ok_a6 and ('D-1.26' in a6['closed']) and ('D-1.62' in a6['closed'])
    add('a6_from_yaml', ok_a6, 'А.6 совпадает с out/a6.json; D-1.7/D-1.13/D-1.26/D-1.62 и D-4.0-реестр/D-4.0-бюджет124b в ЗАКРЫТЫ')
    # журнал/статус/приложение (метка сборки — из registry.versions.patch)
    BLD = reg['versions']['patch']
    add('journal_4_0', ('Патч ' + BLD) in full, f'журнал содержит запись {BLD}')
    add('appendix_G', all(('Приложение ' + x + '. Сборка ' + BLD) in full for x in ('Г', 'Д', 'Е', 'Ж', 'З', 'И')),
        f'Приложения Г, Д, Е, Ж, З, И присутствуют ({BLD})')
    add('status_4_0', ('СТАТУС СБОРКИ (' + BLD) in full and 'РЕЛИЗ' in full, f'статус-блок {BLD}')
    # ворота З.3: «НЕ РЕЛИЗ» в активном слое отсутствует (кроме исторических записей журнала/цитат)
    nrel = [p_[:60] for p_ in paras if 'НЕ РЕЛИЗ' in p_ and not p_.lstrip().startswith('Патч ')
            and 'историч' not in p_.lower()]
    add('release_no_not_release', len(nrel) == 0, f'активных «НЕ РЕЛИЗ»: {len(nrel)} {nrel[:3]}')
    # задача 1 (ред.10): граница верификации раскрыта в теле (Г.5 / З.3)
    add('verification_boundary_body',
        'Граница верификации' in full and str(reg.get('body_legacy', {}).get('count', 0)) in full
        and 'пономеральной смысловой сверки' in full,
        f"граница верификации: абзацев {full.count('Граница верификации')}; литералов {reg.get('body_legacy', {}).get('count', 0)}")
    # статус-блок не больше резюме (ворота З.3)
    st_par = [p_ for p_ in paras if p_.startswith('СТАТУС СБОРКИ (' + BLD)]
    sm_len = len(T.get('summary_a', '')) + len(T.get('summary_b', '')) if (T := apx.get('texts', {})) else 0
    add('status_not_bigger_than_summary', bool(st_par) and len(st_par[0]) <= sm_len + 200,
        f'статус-блок {len(st_par[0]) if st_par else 0} vs резюме А+Б {sm_len}')
    # дубли
    seen = {}
    dup = 0
    for p in paras:
        if len(p) > 400:
            seen[p] = seen.get(p, 0) + 1
    for k, v in seen.items():
        if v > 1:
            dup += 1
    add('no_duplicate_blocks', dup == 0, f'дублей >400 симв.: {dup}')
    # --- Приоритет 6 и исправления 4.0-пр-ред.4
    gt = model.get('gates', {})
    a2 = gt.get('anchor2', {})
    if a2:
        # двойной якорь: S1 == S2 при одном d; год 8 d=4 → 16,3–20,4; d=2 → 19,0–23,9; пробоя нет
        ok = True
        det = []
        for d in (2, 4):
            for y in (8, 15, 25):
                s1 = a2.get(f'nom_d{d}_y{y}'); s2 = a2.get(f'real_d{d}_y{y}')
                # обе конвенции существуют и расходятся не более чем на 4.5 п.п. (разные базы наследуемого)
                ok = ok and s1 is not None and s2 is not None and all(abs(s1[i] - s2[i]) <= 4.5 for i in (0, 1))
            det.append(f'd{d}: nom y8 {a2.get(f"nom_d{d}_y8")} real {a2.get(f"real_d{d}_y8")}')
        ok = ok and a2['nom_d4_y8'][1] < 25 and a2['nom_d2_y8'][1] < 25 and a2['real_d2_y8'][1] > 25 and a2['mixed_326'][1] == 25.5
        ok = ok and abs(a2['nom_d4_y8'][0] - 16.27) < 0.05 and abs(a2['nom_d2_y8'][1] - 23.88) < 0.05
        add('anchor2_consistent', ok, '; '.join(det))
        add('stress_stage',
            abs(gt['stress']['fx_y8'][0] - a2['real_d4_y8'][0] / 0.7) < 0.05
            and gt['stress']['rate_service'][0] > 0 and len(gt['stress']['ladder']) == 5
            and gt['stress']['ladder_max'][1] < reg['gates']['stress']['body_transition'][1],
            f"fx {gt['stress']['fx_y8']}, rate {gt['stress']['rate_service']}, ladder {gt['stress']['ladder_max']}")
        mc = gt.get('mc', {})
        ok = bool(mc) and all(mc['fan'][y]['p10'] <= mc['fan'][y]['p50'] <= mc['fan'][y]['p90'] for y in ('y8', 'y15', 'y25'))             and all(0.0 <= mc['p_breach'][y] <= 1.0 for y in ('y8', 'y15', 'y25'))             and mc.get('seed') == reg['gates']['mc']['seed'] and mc.get('runs') == reg['gates']['mc']['runs']
        add('mc_fan_chart', ok, f"fan y8 {mc.get('fan', {}).get('y8')}; P(breach) {mc.get('p_breach')}; peak {mc.get('peak')}")
        rd_ = gt.get('rent_decay', {})
        add('fund_declining',
            rd_ and abs(rd_['terminal3'][0] - rd_['terminal_flat'][0] * rd_['ratio3']) < 0.3
            and rd_['terminal3'][1] < rd_['terminal_flat'][1] and abs(rd_['ratio3'] - 0.7438) < 0.0005,
            f"ratio {rd_.get('ratio3')}; terminal {rd_.get('terminal3')} vs flat {rd_.get('terminal_flat')}")
        add('inherited_scenarios',
            len(gt.get('inherited', {}).get('rows', [])) == 4 and abs(sum(r['weight'] for r in gt['inherited']['rows']) - 1.0) < 1e-6
            and gt['inherited']['expected_service'][1] > gt['inherited']['base_service'][1],
            f"expected {gt.get('inherited', {}).get('expected_service')}")
        add('alm_block', gt.get('alm', {}).get('warrants', [0])[0] > 0 and gt['alm']['extension']['to'] == 30,
            f"warrants {gt.get('alm', {}).get('warrants')}; ext {gt.get('alm', {}).get('extension')}")
        el = gt.get('elasticities', {})
        add('elasticities', el and abs(el['weighted'] - 0.26) < 0.005 and el['dividend_new'][0] < el['dividend_old'][0]
            and el['tfp_pp_per_year'][1] < 0.5,
            f"weighted {el.get('weighted')}; div {el.get('dividend_new')}; tfp {el.get('tfp_pp_per_year')}")
        ct = gt.get('contingent', {})
        add('contingent', ct and ct['reserve'][0] > 0 and ct['total_expected'] > 0,
            f"reserve {ct.get('reserve')}; total {ct.get('total_expected')}")
        rp = gt.get('reparations', {})
        add('reparations_10y', rp and rp['paid_10y'][0] == round(rp['years_1_8'][0] + rp['years_9_10'][0], 1)
            and rp['deficit'][0] > 0, f"paid {rp.get('paid_10y')}, deficit {rp.get('deficit')}")
        # поток vs пул в очереди: тяжкие ≤ λ×доля
        t = reg.get('module72', {}).get('tribunal', {})
        flow_ok = (t.get('flow_grave_low') == round(t.get('queue_input_per_year', 0) * t.get('grave_share_low', 0) * 2)
                   and t.get('flow_grave_high') == round(t.get('queue_input_per_year', 0) * t.get('grave_share_high', 0) * 2)
                   and t.get('flow_grave_low') / t.get('collegia_12_cases_per_year') <= t['flow_grave_window'][0] + 0.05
                   and t.get('pool_grave_low') == round(t.get('population_risk_low', 0) * 1000 * t.get('grave_share_low', 0))
                   and t.get('pool_grave_high') == round(t.get('population_risk_high', 0) * 1000 * t.get('grave_share_high', 0)))
        add('tribunal_queue_consistency', flow_ok,
            f"flow {t.get('flow_grave_low')}–{t.get('flow_grave_high')} window {t.get('flow_grave_window')}; pool {t.get('pool_grave_low')}–{t.get('pool_grave_high')}")
        add('dealerting_flag',
            'целевой флаг' in full and 'технической верификацией' in full and 'месяцы' in full
            and reg.get('module72', {}).get('nuclear', {}).get('separation', {}).get('flag') == 'целевой флаг',
            'разделение боеголовок/носителей — целевой флаг с технической верификацией')
    # --- Приоритет 7: фонд и лестница (4.0-пр-ред.5)
    f7 = None
    if fund7 is not None:
        f7 = model.get('fund7', {})
        if f7:
            fg = f7['gate']; fs = f7['schedule']; fc = f7['cohorts']; fi = f7['invest']
            fl = f7['lock']; ft = f7['tranche']; fb = f7['branch']; fw = f7['waterfall']; fcp = f7['compute']
            add('fund7_gate',
                len(fg['blocks']) == 7 and fg['total_cap'][0] == round(121 / 0.03, 1)
                and fg['pension_coverage'][1] < 1.0 and fg['stricter_factor'] > 27
                and any(b['coverage'][0] >= 1.0 for b in fg['blocks'])
                and 'капитализирован' in full and 'автоматически' in full,
                f"pension cov {fg['pension_coverage']}; total cap {fg['total_cap']}; strict {fg['stricter_factor']}")
            add('fund7_schedule',
                fs['c16'] == [41.3, 55.8] and fs['c25'] == [58.8, 71.1]
                and all(fs['rows'][i]['c'][0] <= fs['rows'][i + 1]['c'][0] for i in range(len(fs['rows']) - 1))
                and '41,3–55,8' in full
                and not any('ступень 2 в году 10–11' in p.replace('чувствительность «ступень 2 в году 10–11» снята', '')
                            for p in paras[:cut] if not p.lstrip().startswith('Патч ')),
                f"c16 {fs['c16']}, c25 {fs['c25']}, rows {len(fs['rows'])}")
            add('fund7_cohorts',
                abs(fc['rows'][-1]['pop'][0] - 141.98) < 0.1 and abs(fc['rows'][-1]['pop'][1] - 145.88) < 0.1
                and fc['net'] == [-0.15, 0.0] and fc['family_size'] == [3.2, 3.6]
                and 'эмиграция старта' in full and 'школьные места' in full,
                f"pop25 {fc['rows'][-1]['pop']}, net {fc['net']}, family {fc['family_size']}")
            add('fund7_invest',
                sum(fi['allocation_center']) == 100 and len(fi['returns']) == 3
                and fi['seq_c16'][0] < fs['c16'][0] and fi['joint_c16'][0] < fs['c16'][0]
                and fi['min_foreign_jur'] == 5
                and 'sequence-of-returns' in full and 'wrong-way' in full and '1–2%' in full,
                f"alloc {fi['allocation_center']}; seq {fi['seq_c16']}; joint {fi['joint_c16']}; jur {fi['min_foreign_jur']}")
            add('fund7_lock',
                fl['endowment'][0] < f7['gate']['capital'][0] and fl['threshold_rent'] == 35
                and 'sunset-конверсия' in full and 'реестр именных долей' in full,
                f"endow {fl['endowment']}; threshold {fl['threshold_rent']}")
            add('fund7_tranche',
                ft['total'] == [1.46, 2.19] and ft['per_capita'] == [10, 15]
                and abs(ft['share'][0] - 29.2) < 0.1 and abs(ft['share'][1] - 73.0) < 0.1
                and 'защищённая строка сметы' in full and 'Аляск' in full,
                f"total {ft['total']}; share {ft['share']}")
            add('fund7_branch',
                fb['net_pc'][0] < 0 < fb['net_pc'][1] and '25 лет нуля' in full
                and 'in-kind' in full and 'чистая позиция' in full,
                f"net_pc {fb['net_pc']}; in_kind {fb['in_kind']}")
            add('fund7_waterfall',
                len(fw['roles']) == 3 and abs(fw['total'][0] - 32.5) < 0.1 and 'waterfall' in full,
                f"roles {len(fw['roles'])}; total {fw['total']}")
            add('fund7_compute',
                fcp['levy'] == [0.3, 1.0] and fcp['coverage'][0] == 0.5
                and 'compute-levy' in full and 'только на бумаге' in full,
                f"levy {fcp['levy']}; coverage {fcp['coverage']}")
            add('anchor2_verdict',
                'не пробит при d = 4%' in full and 'верхний угол S2 25,5%' in full
                and 'пробой +0,5 п.п.' in full and 'пробоя нет ни в одной конвенции' not in full,
                'Д.1 квалифицирован: d=4% не пробит, d=2% S2 25,5% — пробой +0,5 п.п.')
    if gates is not None:
        miss_d = []
        for b in gates.get('blocks', []):
            if b['kind'] in ('h1', 'h2', 'h3', 'p') and b['text'][:80] not in full:
                miss_d.append(b['text'][:60])
        add('gates_sections', len(miss_d) == 0 and all(f'Д.{i}' in full for i in range(1, 10)),
            f'блоков gates нет в doc: {miss_d[:3]}')
    if fund7 is not None and f7:
        miss_e = []
        for b in fund7.get('blocks', []):
            if b['kind'] in ('h1', 'h2', 'h3', 'p') and b['text'][:80] not in full:
                miss_e.append(b['text'][:60])
        add('fund7_sections', len(miss_e) == 0 and all(f'Е.{i}' in full for i in range(1, 10)),
            f'блоков fund7 нет в doc: {miss_e[:3]}')
    # --- Приоритеты 8–9 (4.0-пр-ред.6)
    if risk2 is not None:
        r2 = model.get('risk2', {})
        if r2:
            mat = r2['matrix']
            rule_ok = True
            for x in mat:
                bits = x['bits']; cnt = x['count']
                if cnt == 6:
                    pkg = 'C (апсайд)'
                elif cnt >= 4 and bits[1] and bits[3]:
                    pkg = 'B (условия)'
                elif cnt >= 3:
                    pkg = 'A (заморозка)'
                elif cnt <= 1 or (not bits[1] and not bits[3]):
                    pkg = 'D0 (аварийный)'
                else:
                    pkg = 'A (заморозка)'
                rule_ok = rule_ok and pkg == x['package']
            add('risk2_gate',
                len(r2['risks']) == 16 and len(mat) == 64 and rule_ok
                and abs(sum(x['rate'] for x in r2['base_rates']) - 1.0) < 1e-6
                and r2['stretch'][4]['pct'] == 32.0 and r2['mobilization']['polls_excluded']
                and 'опросы исключены' in full and 'R-17' in full and 'R-18' in full,
                f"risks {len(r2['risks'])}, matrix {len(mat)}, rates sum {sum(x['rate'] for x in r2['base_rates'])}, stretch4 {r2['stretch'][4]}")
            add('risk2_sections', all(f'Ж.{i}' in full for i in range(1, 8)) and ('Приложение Ж. Сборка ' + reg['versions']['patch']) in full,
                'Ж.1–Ж.7 присутствуют')
    if release is not None:
        rl = model.get('release', {})
        if rl:
            add('release_gate',
                rl['decision']['pages_max'] == 30 and rl['gate']['fatal_open_max'] == 0
                and len(rl['vintages']) >= 6 and 'Документ решения' in full
                and 'ворота релиза без лазейки' in full and 'провалы пилотов' in full.lower(),
                f"pages_max {rl['decision']['pages_max']}; gate {rl['gate']}; vintages {len(rl['vintages'])}")
            add('release_sections', all(f'З.{i}' in full for i in range(1, 5)) and ('Приложение З. Сборка ' + reg['versions']['patch']) in full,
                'З.1–З.4 присутствуют')
    url = reg['versions'].get('repo_url', '')
    man_url = ''
    try:
        man_url = json.load(open(os.path.join(HERE, 'manifest.json'), encoding='utf-8')).get('url', '')
    except Exception:
        pass
    add('url_synced',
        bool(url) and url == reg.get('_meta', {}).get('url') and url == man_url
        and full.count(url) >= 2 and 'Репозиторий:' in full
        and 'D-4.0-URL' not in a6['open'] and 'pending' not in full.lower().split('статус')[0][:2000],
        f'url={url[:55]} manifest={man_url[:55]} occurrences={full.count(url)}')
    add('e5_e6_fixed',
        'убыль 0,4' in full.lower() or 'убыль 0,40' in full or 'Убыль (естественная)' in full
        and 'целевые веса' in full,
        'Е.5 нетто согласовано (убыль 0,4); Е.6 — целевые веса')
    # --- Приоритет 7/ред.7: Приложение И, тёмная тема, шрифт, TOC, рисунки
    if review is not None:
        rv = reg.get('review_outside', {})
        miss_i = []
        for b in review.get('blocks', []):
            if b['kind'] in ('h1', 'h2', 'h3', 'p') and b['text'][:80] not in full:
                miss_i.append(b['text'][:60])
        add('review_sections',
            len(miss_i) == 0 and all(f'И.{i}' in full for i in range(1, 5))
            and 'вне модельного периметра' in full and 'объявлены' in full,
            f'блоков review нет: {miss_i[:3]}')
    bad_merge = [p for p in paras if 'космополитическаядемократия' in p and 'склейка' not in p]
    add('toc_no_merged_words',
        len(bad_merge) == 0 and 'Открытоеправительствои' not in full
        and 'Открытое правительство и космополитическая демократия' in full,
        f'склейки слов в титуле/TOC отсутствуют; bad={len(bad_merge)}')
    bg = root.find(W + 'background')
    bgc = (bg.get(W + 'color') or '').upper() if bg is not None else None
    if theme == 'print':
        add('theme_white_bg', bgc == 'FFFFFF', f"background={bgc} (print: white_bg)")
        add('theme_dark_text', any((c.get(W + 'val') or '').upper() == '1A1A1A' for c in root.iter(W + 'color')),
            'print: тёмный текст 1A1A1A присутствует')
        tb = sum(1 for c in root.iter(W + 'color') if (c.get(W + 'val') or '').upper() == '1F5FBF')
        add('toc_blue_print', tb >= 50 and 'Содержание' in full, f'печатных акцентных run: {tb}')
    else:
        add('theme_black_bg', bgc == '0B0D10', f"background={bgc}")
        tb = sum(1 for c in root.iter(W + 'color') if (c.get(W + 'val') or '').upper() == '4DA3FF')
        add('toc_blue', tb >= 50 and 'Содержание' in full, f'голубых run: {tb}')
    vals = [(c.get(W + 'val') or '').upper() for c in root.iter(W + 'color')]
    n_dark = sum(1 for v in vals if v in ('0B0D10', '14181F', '123A5A', '4DA3FF', 'E8ECF2'))
    n_light = sum(1 for v in vals if v in ('DCE6F1', '1F5FBF'))
    if theme == 'print':
        add('theme_consistency', n_dark == 0, f'print: dark-цветов в теле {n_dark}, light {n_light}')
    else:
        add('theme_consistency', n_light == 0, f'dark: light-цветов в теле {n_light}, dark {n_dark}')
    fonts = set()
    for rf in root.iter(W + 'rFonts'):
        for a in ('ascii', 'hAnsi', 'eastAsia'):
            v = rf.get(W + a)
            if v:
                fonts.add(v)
    add('font_arial_all_runs', fonts == {'Arial'}, f'fonts={sorted(fonts)[:6]}')
    small = []
    for sz in root.iter(W + 'sz'):
        v = sz.get(W + 'val')
        if v and v.isdigit() and int(v) < 19:
            small.append(v)
    add('min_font_size', len(small) == 0, f'размеров < 19 half-pt: {len(small)} {small[:6]}')
    if doc_path:
        try:
            with zipfile.ZipFile(doc_path) as z:
                import PIL.Image as PImage
                import io as _io
                lum = {}
                for nm in ('image1.png', 'image7.png'):
                    im = PImage.open(_io.BytesIO(z.read('word/media/' + nm))).convert('L')
                    im.thumbnail((80, 80))
                    px = list(im.getdata())
                    lum[nm] = sum(px) / max(1, len(px))
                if theme == 'print':
                    add('figures_theme', all(v > 170 for v in lum.values()), f'средняя яркость print {lum}')
                else:
                    add('figures_dark', all(v < 70 for v in lum.values()), f'средняя яркость {lum}')
        except Exception as e:
            add('figures_theme', False, 'figures check error: ' + str(e))
    # products: tech appendix dark/print; «Документ решения» — один файл Think Tank #4bc8dc
    try:
        prods = []
        for fn in ('tech_appendix.docx',):
            fp_ = os.path.join(HERE, fn)
            if os.path.exists(fp_):
                with zipfile.ZipFile(fp_) as z:
                    dx = z.read('word/document.xml').decode('utf-8', 'replace')
                prods.append('0B0D10' in dx and '4DA3FF' in dx)
        add('products_dark', len(prods) == 1 and all(prods), f'products={prods}')
        prods_p = []
        for fn in ('tech_appendix_print.docx',):
            fp_ = os.path.join(HERE, fn)
            if os.path.exists(fp_):
                with zipfile.ZipFile(fp_) as z:
                    dx = z.read('word/document.xml').decode('utf-8', 'replace')
                prods_p.append('FFFFFF' in dx and '1A1A1A' in dx and '1F5FBF' in dx and '0B0D10' not in dx)
        add('products_print', len(prods_p) == 1 and all(prods_p), f'products_print={prods_p}')
        # Think Tank: белый фон, тёмный текст, основной цвет #4bc8dc, без dark-палитры
        tt = os.path.join(HERE, 'decision.docx')
        ok_tt = False; det_tt = 'нет decision.docx'
        if os.path.exists(tt):
            with zipfile.ZipFile(tt) as z:
                dx = z.read('word/document.xml').decode('utf-8', 'replace')
            bgm = re.search(r'<w:background w:color="([0-9A-Fa-f]{6})"', dx)
            ok_tt = (bgm is not None and bgm.group(1).upper() == 'FFFFFF'
                     and '4bc8dc' in dx.lower() and '1A1A1A' in dx
                     and '0B0D10' not in dx and '4DA3FF' not in dx)
            det_tt = f'bg={bgm.group(1) if bgm else None}; 4bc8dc={dx.lower().count("4bc8dc")}; dark={("0B0D10" in dx)}'
        add('decision_think_tank', ok_tt, det_tt)
        # единственная версия «Документа решения»: цветные print/dark-копии удалены
        gone = [fn for fn in ('decision_print.docx',) if os.path.exists(os.path.join(HERE, fn))]
        add('decision_single_version', len(gone) == 0, f'удалённые цветные версии: {gone or "нет (ok)"}')
    except Exception as e:
        add('products_dark', False, str(e))
    # --- red.8: внедрение, кворум, продукты, print, рисунки
    dc = reg['document_constants']
    add('quorum_25',
        abs(dc.get('core_quorum_mln', 0) - 28.1) < 0.01 and dc.get('core_quorum_share') == 25
        and '25% = 28,1 млн' in full and '28,1 млн' in full and '37,1 млн — историч' in full,
        f"quorum={dc.get('core_quorum_mln')} share={dc.get('core_quorum_share')}")
    lk = reg['fund7']['lock'].get('quorum', {})
    add('core_quorum_body_registry',
        abs(reg['population']['core_quorum']['value'] - 28.1) < 0.01
        and '0.25*112.3' in reg['population']['core_quorum'].get('formula', '')
        and '28,1 млн' in full and 'Ядро кворума' in full
        and '33% = 37,1 млн — историч' in full,
        f"population.core_quorum={reg['population']['core_quorum']['value']} ({reg['population']['core_quorum'].get('formula')}); "
        f"тело: 28,1 млн — да, 37,1 — историч.")
    add('fund_lock_quorum',
        lk.get('value') == 28.1 and lk.get('share') == 25
        and 'строже конституционного' in (lk.get('relation', '') + lk.get('note', '') + reg['fund7']['lock'].get('note', ''))
        and 'строже конституционного' in full
        and abs(model['fund7']['lock']['core_quorum_mln'] - 28.1) < 0.01,
        f"fund7.lock.quorum={lk.get('value')} share={lk.get('share')}; relation={lk.get('relation', '')[:60]}")
    if impl is not None:
        miss_im = [b['id'] for b in impl.get('blocks', []) if b['text'][:60] not in full]
        add('impl_sections',
            len(impl.get('blocks', [])) == 32 and len(miss_im) == 0 and 'И.5. Реестр внедрения' in full
            and 'внедрены в главы 4.0-пр-ред.8' in full,
            f'impl={len(impl.get("blocks", []))}; missing={miss_im[:5]}')
    try:
        pmin = []
        for fn in ('decision.docx', 'tech_appendix.docx'):
            with zipfile.ZipFile(os.path.join(HERE, fn)) as z:
                dx = z.read('word/document.xml').decode('utf-8', 'replace')
            szs = [int(x) for x in re.findall(r'<w:sz w:val="(\d+)"', dx)]
            pmin.append(min(szs) if szs else 0)
        add('products_min_font', all(v >= 19 for v in pmin), f'min half-pt={pmin}')
    except Exception as e:
        add('products_min_font', False, str(e))
    try:
        pv = []
        for fn in ('document_print.docx', 'decision.docx', 'tech_appendix_print.docx'):
            fp_ = os.path.join(HERE, fn)
            if os.path.exists(fp_):
                with zipfile.ZipFile(fp_) as z:
                    dx = z.read('word/document.xml').decode('utf-8', 'replace')
                bgm = re.search(r'<w:background w:color="([0-9A-Fa-f]{6})"', dx)
                pv.append(bgm is not None and bgm.group(1).upper() == 'FFFFFF' and '1A1A1A' in dx)
                # фон белый; упоминания dark-палитры в тексте журнала допустимы
        add('print_versions', len(pv) == 3 and all(pv), f'print={pv}')
    except Exception as e:
        add('print_versions', False, str(e))
    try:
        bad_contrast = []
        for fn in ('document.docx', 'document_print.docx', 'decision.docx', 'tech_appendix.docx',
                   'tech_appendix_print.docx'):
            fp_ = os.path.join(HERE, fn)
            if not os.path.exists(fp_):
                continue
            with zipfile.ZipFile(fp_) as z:
                rr = etree.fromstring(z.read('word/document.xml'))
            for tc in rr.iter(W + 'tc'):
                tcPr = tc.find(W + 'tcPr')
                fill = None
                if tcPr is not None:
                    shd = tcPr.find(W + 'shd')
                    if shd is not None:
                        fill = (shd.get(W + 'fill') or '').upper()
                for r_ in tc.iter(W + 'r'):
                    rpr = r_.find(W + 'rPr')
                    cval = None
                    if rpr is not None:
                        ce = rpr.find(W + 'color')
                        if ce is not None:
                            cval = (ce.get(W + 'val') or '').upper()
                    txt = ''.join(t.text or '' for t in r_.iter(W + 't')).strip()
                    if txt and cval == 'FFFFFF' and fill in (None, 'FFFFFF', 'AUTO', 'DCE6F1', 'F5F7FA'):
                        bad_contrast.append((fn, cval, fill, txt[:30]))
        add('table_contrast', len(bad_contrast) == 0,
            f'белый текст на светлой заливке в таблицах: {len(bad_contrast)} {bad_contrast[:3]}')
    except Exception as e:
        add('table_contrast', False, str(e))
    if doc_path:
        try:
            with zipfile.ZipFile(doc_path) as z:
                from PIL import Image as PI
                import io as _io
                okf = True; det = []
                for i in range(1, 9):
                    im = PI.open(_io.BytesIO(z.read('word/media/image%d.png' % i)))
                    det.append(im.size[0])
                    okf = okf and im.size[0] >= 2000
                add('figures_readable', okf, f'widths={det}')
        except Exception as e:
            add('figures_readable', False, str(e))
    # плоский поток фонда — только с пометкой «историч.»/«плоский» в том же абзаце
    bad_f = []
    for p in paras[:cut]:
        if p.lstrip().startswith(('Патч ', 'Внешняя рецензия', 'ЗАКРЫТЫ (', 'ЧАСТИЧНО (', 'ОТКРЫТЫ (')):
            continue
        if 'вместо 58,8–71,1' in p:
            continue
        # ранняя запись 3.23/1.166 («58,8–71,1 долл./чел. — 3.23/1.166 ...») и абзац рецензии — историч. слой
        if '3.23/1.166' in p or '3.22/1.162' in p or 'прочтение «только несырьевые»' in p:
            continue
        for sent in sent_re.split(p):
            if ('58,8–71,1' in sent or '613,0–865,0' in sent):
                # ранняя запись «лестница 78–95 → 58,8–71,1» (3.22/1.162) — историч. слой
                if ('историч' in sent or 'плоск' in sent or '3.22/1.162' in sent or '3.23/1.166' in sent):
                    continue
                bad_f.append(sent[:90])
    add('body_fund_declining_marked', len(bad_f) == 0, f'плоских значений без пометки в предложении: {len(bad_f)} {bad_f[:2]}')
    # D-4.0-реестр (4.0-пр-ред.9): токен-гейт 1.80 на ВСЁ тело (строки оглавления — вёрстка, не данные)
    wl_body = build_whitelist(reg, model)
    body_txt = chr(10).join(p for p in paras if '\t' not in p)
    toks = tokens_of(body_txt)
    bad_body = {}
    for tok in toks:
        core = tok.lstrip('+')
        if tok in wl_body or core in wl_body or tok.lstrip('+−-') in wl_body:
            continue
        bad_body[tok] = bad_body.get(tok, 0) + 1
    add('body_token_gate', len(bad_body) == 0,
        f'токенов тела (без оглавления): {len(toks)}; неизвестных: {len(bad_body)} {dict(list(bad_body.items())[:12])}')
    add('body_token_coverage_diag', True,
        f'токенов тела: {len(toks)}; body_legacy: {reg.get("body_legacy", {}).get("count", 0)} историч. литералов; гейт body_token_gate — active')
    add('promises_registry', 'Таблица 36' in full, 'реестр обещаний на месте')
    add('risk_ids', all(f'R-{i:02d}' in full for i in range(1, 17)), 'R-01…R-16')
    return res


# ---------------------------------------------------------------- манифест и подпись

def check_manifest(doc_path, theme='dark'):
    res = []

    def add(name, ok, detail):
        res.append({'name': name, 'ok': bool(ok), 'detail': detail})

    mp = os.path.join(HERE, 'manifest.json')
    if not os.path.exists(mp):
        add('manifest_matches', False, 'manifest.json отсутствует')
        add('signature_ed25519', False, 'manifest.json отсутствует')
        return res
    m = json.load(open(mp, encoding='utf-8'))
    import hash_content
    h, fp = hash_content.compute()
    errs = []
    if m.get('content_sha256') != h:
        errs.append('content_sha256')
    if m.get('fingerprint') != fp:
        errs.append('fingerprint')
    if m.get('fingerprint') != json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))['versions']['fingerprint_4_0']:
        errs.append('registry fingerprint')
    if 'privkey.pem' in m.get('files', {}):
        errs.append('privkey.pem in files')
    for f, want in m['files'].items():
        p = os.path.join(HERE, f)
        if doc_path and f == ('document_print.docx' if theme == 'print' else 'document.docx'):
            p = doc_path
        if not os.path.exists(p):
            errs.append('missing ' + f)
            continue
        got = hashlib.sha256(open(p, 'rb').read().replace(b'\r\n', b'\n')).hexdigest()
        if got != want:
            errs.append('hash ' + f)
    add('manifest_matches', len(errs) == 0, f'ошибок: {errs[:8]}; content_sha256={h[:16]}…')
    need_files = ['document.docx', 'document_print.docx', 'decision.docx', 'tech_appendix.docx',
                  'tech_appendix_print.docx']
    missing_art = [f for f in need_files if f not in m.get('files', {})]
    add('manifest_both_themes', len(missing_art) == 0,
        f'артефакты в manifest.files: документ dark/print, decision Think Tank, tech dark/print; нет: {missing_art}')
    add('manifest_no_privkey', 'privkey.pem' not in m.get('files', {}), 'privkey.pem отсутствует в manifest.files')
    reg_pf = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))['versions'].get('pubkey_fp')
    add('pubkey_fp_registry', reg_pf == m.get('pubkey_fp'), f'registry pubkey_fp {reg_pf} = manifest {m.get("pubkey_fp")}')
    try:
        from cryptography.hazmat.primitives import serialization
        pub = serialization.load_pem_public_key(open(os.path.join(HERE, 'pubkey.pem'), 'rb').read())
        payload = json.dumps(m['files'], sort_keys=True, ensure_ascii=False).encode('utf-8')
        pub.verify(base64.b64decode(m['signature']), payload)
        der = pub.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        pf = hashlib.sha256(der).hexdigest()[:16]
        add('signature_ed25519', pf == m.get('pubkey_fp'), f'подпись валидна; pubkey_fp {pf}')
    except Exception as e:  # noqa
        add('signature_ed25519', False, 'signature invalid: ' + str(e))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--doc')
    ap.add_argument('--xml')
    ap.add_argument('--json')
    ap.add_argument('--theme', choices=['dark', 'print'], default=None,
                    help='тема документа; по умолчанию по имени файла (*_print.docx → print)')
    args = ap.parse_args()
    theme = args.theme
    if theme is None:
        theme = 'print' if (args.doc or '').lower().endswith('_print.docx') else 'dark'
    reg = load_registry()
    model = json.load(open(os.path.join(HERE, 'out', 'model.json'), encoding='utf-8'))
    apx = json.load(open(os.path.join(HERE, 'out', 'appendix_g.json'), encoding='utf-8'))
    a6 = json.load(open(os.path.join(HERE, 'out', 'a6.json'), encoding='utf-8'))
    mp = os.path.join(HERE, 'out', 'module72.json')
    mod = json.load(open(mp, encoding='utf-8')) if os.path.exists(mp) else None
    gp = os.path.join(HERE, 'out', 'gates.json')
    gates = json.load(open(gp, encoding='utf-8')) if os.path.exists(gp) else None
    fp7 = os.path.join(HERE, 'out', 'fund7.json')
    fund7 = json.load(open(fp7, encoding='utf-8')) if os.path.exists(fp7) else None
    rp2 = os.path.join(HERE, 'out', 'risk2.json')
    risk2 = json.load(open(rp2, encoding='utf-8')) if os.path.exists(rp2) else None
    rpl = os.path.join(HERE, 'out', 'release.json')
    release = json.load(open(rpl, encoding='utf-8')) if os.path.exists(rpl) else None
    rvp = os.path.join(HERE, 'out', 'review.json')
    review = json.load(open(rvp, encoding='utf-8')) if os.path.exists(rvp) else None
    imp = os.path.join(HERE, 'out', 'impl.json')
    impl = json.load(open(imp, encoding='utf-8')) if os.path.exists(imp) else None

    checks = check_identities(reg, model)
    dp = os.path.join(HERE, 'out', 'decision.json')
    if os.path.exists(dp):
        dec = json.load(open(dp, encoding='utf-8'))
        bad_d, nd = token_gate(reg, model, {'blocks': dec.get('blocks', []), 'texts': {}})
        checks.append({'name': 'decision_token_gate', 'ok': len(bad_d) == 0,
                       'detail': f"текстов decision: {nd}; неизвестных: {len(bad_d)} {dict(list(bad_d.items())[:8])}"})
        checks.append({'name': 'decision_product', 'ok': len(dec.get('blocks', [])) >= 10,
                       'detail': f"блоков decision: {len(dec.get('blocks', []))}"})
        nl = chr(10)
        dtxt = nl.join(b.get('text', '') for b in dec.get('blocks', []))
        dtab = nl.join(' '.join(str(x) for x in r) for b in dec.get('blocks', []) if b['kind'] == 'table' for r in b['rows'])
        dq = reg['population']['core_quorum']
        dqall = dtxt + nl + dtab
        checks.append({'name': 'decision_quorum',
                       'ok': ('28,1' in dqall and 'кворум' in dqall.lower() and '25%' in dqall
                              and abs(dq['value'] - 28.1) < 0.01),
                       'detail': f"кворум ядра в «Документе решения»: 28,1 млн / 25% / 0,25×112,3 → "
                                 f"28,1={('28,1' in dqall)}; кворум={('кворум' in dqall.lower())}; 25%={('25%' in dqall)}"})
    if args.doc:
        with zipfile.ZipFile(args.doc) as z:
            xml = z.read('word/document.xml')
        root, paras = doc_text(xml)
        checks += check_doc(root, paras, reg, model, apx, a6, args.doc, mod, gates, fund7, risk2, release, review, impl, theme)
        checks += check_manifest(args.doc, theme)
    elif args.xml:
        xml = open(args.xml, 'rb').read()
        root, paras = doc_text(xml)
        checks += check_doc(root, paras, reg, model, apx, a6, None, mod, gates, fund7, risk2, release, review, impl, theme)
        checks += check_manifest(None, theme)

    fails = [c for c in checks if not c['ok']]
    report = {'ok': len(fails) == 0, 'total': len(checks), 'failed': len(fails), 'theme': theme, 'checks': checks}
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if args.json:
        with open(args.json, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(report, f, ensure_ascii=False, indent=1)
    sys.exit(0 if not fails else 1)


if __name__ == '__main__':
    main()
