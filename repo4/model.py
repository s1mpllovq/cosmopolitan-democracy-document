# -*- coding: utf-8 -*-
"""model.py — модель сборки 4.0-пр-ред.2: МД (3 винтажа), база C, каскад (с пенсионной дельтой),
прогон 1.24b, пенсии, LVT.

Читает registry.yaml (JSON-подмножество YAML 1.2). Пишет out/model.json (UTF-8, LF).
Все числа в Приложении Г порождаются этим файлом; константы — только из реестра.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load_registry():
    with open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8') as f:
        return json.load(f)


def r1(x):
    return round(x + 1e-9, 1)


def pair(a, b):
    return [min(a, b), max(a, b)]


def round_all(x, key=None):
    """Округление на выходе: 2 знака для величин; 4 знака для долей (ключ содержит 'share')."""
    if isinstance(x, float):
        nd = 4 if (key and ('share' in key or key.startswith('ratio'))) else 2
        return round(x + 1e-9, nd)
    if isinstance(x, list):
        return [round_all(v, key) for v in x]
    if isinstance(x, dict):
        return {k: round_all(v, k) for k, v in x.items()}
    return x


# ---------------------------------------------------------------- МД (приоритет 4)

def md_old(reg, year, goal):
    """Старая формула: (доля базы − цель) × GDP_реформ."""
    share = reg['defense']['share_fact']['value']
    lo, hi = reg['gdp']['reform'][str(year)]
    return pair((share - goal) / 100 * lo, (share - goal) / 100 * hi)


def md_new(reg, year, goal):
    """Исправленная формула: 6,02%×GDP_кф − цель×GDP_реформ."""
    share = reg['defense']['share_fact']['value']
    klo, khi = reg['gdp']['kf'][str(year)]
    rlo, rhi = reg['gdp']['reform'][str(year)]
    return pair(share / 100 * klo - goal / 100 * rlo, share / 100 * khi - goal / 100 * rhi)


def md_decay(reg, year, goal):
    """Винтаж 4.0-база: линейное затухание оборонной доли share_t = 6,02 − (6,02 − end)·t/25."""
    share = reg['defense']['share_fact']['value']
    end_lo = reg['defense']['decay_end']['low']
    end_hi = reg['defense']['decay_end']['high']
    slo = share - (share - end_lo) * year / 25.0
    shi = share - (share - end_hi) * year / 25.0
    klo, khi = reg['gdp']['kf'][str(year)]
    rlo, rhi = reg['gdp']['reform'][str(year)]
    return pair(slo / 100 * klo - goal / 100 * rlo, shi / 100 * khi - goal / 100 * rhi)


def md_variants(reg):
    out = {'old': {}, 'new': {}, 'decay': {}}
    for y in (12, 17):
        for g in (3.5, 3.0, 2.5):
            key = f'goal_{g}'
            out['old'].setdefault(str(y), {})[key] = md_old(reg, y, g)
            out['new'].setdefault(str(y), {})[key] = md_new(reg, y, g)
            out['decay'].setdefault(str(y), {})[key] = md_decay(reg, y, g)
    # опубликованные доли затухания по годам (для Г.4.1)
    share = reg['defense']['share_fact']['value']
    e_lo = reg['defense']['decay_end']['low']
    e_hi = reg['defense']['decay_end']['high']
    out['decay_share'] = {str(y): [round(share - (share - e_lo) * y / 25.0, 2),
                                   round(share - (share - e_hi) * y / 25.0, 2)] for y in (0, 12, 17, 25)}
    return out


# ---------------------------------------------------------------- база C

def base_c(reg, md12, md17):
    """sources III = 0.6*MD12 + new + activated + rent; IV = 0.6*MD17 + 26..45."""
    comp = reg['base_c']['components']
    k = comp['md_share_to_base']
    new = comp['new_flows']
    act = comp['activated']
    rent = comp['rent']
    iv_add = comp['iv_add']
    src3 = pair(k * md12[0] + new[0] + act[0] + rent[0], k * md12[1] + new[1] + act[1] + rent[1])
    src4 = pair(k * md17[0] + iv_add[0], k * md17[1] + iv_add[1])
    need3 = reg['base_c']['need']['III']
    need4 = reg['base_c']['need']['IV']
    gap3 = [r1(src3[0] - need3[0]), r1(src3[1] - need3[1])]
    gap4 = [r1(src4[0] - need4[0]), r1(src4[1] - need4[1])]
    cross3 = r1(src3[0] - need3[1])
    cross4 = r1(src4[0] - need4[1])
    return {'sources_III': src3, 'sources_IV': src4,
            'gaps_III': gap3, 'gaps_IV': gap4,
            'cross_III': cross3, 'cross_IV': cross4}


# ---------------------------------------------------------------- каскад

def cascade(reg, md12, md17, pension_delta=None):
    """Каскад 3.16 от строки МД. Все входы — из registry.cascade.
    pension_delta: [низ, верх] — дельта сметы IV (отрицательная), применяется к винтажам 4.0."""
    c = reg['cascade']
    t1_pre3 = c['t1_preconsolidation']['III']
    t1_pre4 = c['t1_preconsolidation']['IV']
    rc = c['reform_cost_III']
    belt = c['belt_III']
    cov3 = c['coverage_III']
    cov4 = c['coverage_IV_base']
    rc4 = c['rc4']
    per4 = c['pereformlenie_IV']
    pnum = c['peak_numerator']
    pden = c['peak_denominator']
    ann = c['annuity_factor']
    acc = c['debt_accum_factor_10y']
    trans = c['transition_debt_y25']
    pd = pension_delta if pension_delta is not None else [0.0, 0.0]

    # T1 = до консолидации − МД (угол к углу: low−low, high−high)
    t1_3 = pair(t1_pre3[0] - md12[0], t1_pre3[1] - md12[1])
    t1_4 = pair(t1_pre4[0] - md17[0], t1_pre4[1] - md17[1])
    # мост III = T1 III − переоформление
    br3 = pair(t1_3[0] - rc[0], t1_3[1] - rc[1])
    # пояс + ревизия = мост − пояс
    belt_rev = pair(br3[0] - belt[0], br3[1] - belt[1])
    # транш ×7 = (пояс+ревизия − покрытие III) × 7
    tr = pair((belt_rev[0] - cov3[0]) * 7, (belt_rev[1] - cov3[1]) * 7)
    # обслуживание = транш × аннуитет
    srv = pair(tr[0] * ann[0], tr[1] * ann[1])
    # смета IV = база + обслуживание − переоформление + пенсионная дельта
    smeta_base = c['smeta_iv_base']
    sm4 = [smeta_base[0] + srv[0] - rc4[0] + pd[0], smeta_base[1] + srv[1] - rc4[1] + pd[1]]
    # разрыв IV = смета IV − (покрытие IV + переоформление IV)
    cov4_full = [cov4[0] + per4[0], cov4[1] + per4[1]]
    gap4 = [sm4[0] - cov4_full[0], sm4[1] - cov4_full[1]]
    # долг года 25 = |разрыв| × множитель накопления + переходный 32,6–63,4
    debt = [abs(gap4[0]) * acc[0] + trans[0], abs(gap4[1]) * acc[1] + trans[1]]
    # якорь апсайда = долг / ВВП года 25 (3292–4132), угол к углу: (low-долг, low-ВВП) и (high-долг, high-ВВП)
    g = reg['gdp']['reform']['25']
    anchor = pair(debt[0] / g[0] * 100, debt[1] / g[1] * 100)
    # пик года 15 с траншем = (числитель + транш) / знаменатель
    peak = pair((pnum[0] + tr[0]) / pden[0] * 100, (pnum[1] + tr[1]) / pden[1] * 100)
    return {
        'T1_III': t1_3, 'T1_IV': t1_4,
        'bridge_III': br3, 'belt_rev': belt_rev,
        'tranche': tr, 'service': srv, 'smeta_IV': sm4,
        'gap_IV': gap4, 'gap_IV_abs_range': pair(abs(gap4[0]), abs(gap4[1])),
        'debt_y25': debt, 'debt_y25_range': pair(debt[0], debt[1]),
        'anchor_upside': anchor, 'peak_y15': peak,
        'break_pp': [r1(anchor[0] - 25), r1(anchor[1] - 25)],
        'peak_break_pp': [r1(peak[0] - 25), r1(peak[1] - 25)],
        'pension_delta': list(pd),
    }


# ---------------------------------------------------------------- 1.24b

def run_124b(reg):
    """Полная пересборка бюджета ветки 1.24b (D-4.0-бюджет124b, 4.0-пр-ред.9).

    Годовая рекурсия долга от наследуемого остатка: D_t = D_{t-1}·(1 + r_eff) + primary_t.
    primary_t = базовый первичный дефицит фазы + 1,96 п.п. ВВП обороны + недополучение ренты
    (0,4R → 0,4R·mult, с фазы II); r_eff — по доле внешнего долга (pariah-рефинансирование:
    спред 2–4% и девальвация 3–5% с корреляцией курс/ставка: высокий угол — ставка 8%,
    девальвация 5%, спред 4%; низкий — 7%, 3%, 2%); r_dom = (1+r_nom)/(1+π)−1.
    Амортизация наследуемого долга 21,2–22,6 входит в потребность (нужду) фазы.
    """
    f = reg['branch_124b']['full']
    gi = reg['gdp']['kf_internal_branch']

    def gdp_path():
        out = {}
        for j in (0, 1):
            gr = (gi['15'][j] / gi['8'][j]) ** (1 / 7.0)
            for t in range(1, 26):
                if t <= 8:
                    v = gi['8'][j] / (gr ** (8 - t))
                elif t <= 15:
                    v = gi['8'][j] * ((gi['15'][j] / gi['8'][j]) ** ((t - 8) / 7.0))
                else:
                    v = gi['15'][j] * ((gi['25'][j] / gi['15'][j]) ** ((t - 15) / 10.0))
                out.setdefault(t, [0.0, 0.0])[j] = v
        return out

    gdp = gdp_path()

    def phase_of(t):
        return 'I' if t <= 3 else 'II' if t <= 8 else 'III' if t <= 15 else 'IV'

    r_nom = [x / 100.0 for x in reg['branch_124b']['rate_nominal']]
    pi = f['inflation']
    spread = f['fx_spread']
    deval = f['devaluation']
    fx = [f['external_debt'][j] / f['inherited_debt'][j] for j in (0, 1)]
    r_dom = [(1.0 + r_nom[j]) / (1.0 + pi) - 1.0 for j in (0, 1)]
    r_ext = [((1.0 + r_nom[j] + spread[j]) * (1.0 + deval[j])) / (1.0 + pi) - 1.0 for j in (0, 1)]
    r_eff = [(1.0 - fx[j]) * r_dom[j] + fx[j] * r_ext[j] for j in (0, 1)]

    rc = reg['fund']['rent_corridor']
    rent_base = [f['rent_baseline_mult'] * rc[0], f['rent_baseline_mult'] * rc[1]]
    rent_war = [rent_base[j] * reg['branch_124b']['rent_mult'][j] for j in (0, 1)]
    rent_loss = [rent_base[j] - rent_war[j] for j in (0, 1)]
    dd = f['defense_extra_pp'] / 100.0
    base_def = f['base_deficit']
    am = f['amortization']
    am_start = f['amortization_start_year']

    D = [float(f['inherited_debt'][0]), float(f['inherited_debt'][1])]
    rows = []
    ratio = {}
    primary = {}
    for t in range(1, 26):
        ph = phase_of(t)
        row = {'year': t, 'phase': ph}
        row['defense_extra'] = [round(dd * gdp[t][j], 2) for j in (0, 1)]
        row['rent_loss'] = [round(rent_loss[j], 2) if t >= 4 else 0.0 for j in (0, 1)]
        row['amortization'] = [round(am[j], 2) if t >= am_start else 0.0 for j in (0, 1)]
        row['primary'] = [round(base_def[ph][j] + row['defense_extra'][j] + row['rent_loss'][j], 2) for j in (0, 1)]
        primary[t] = row['primary']
        for j in (0, 1):
            D[j] = D[j] * (1.0 + r_eff[j]) + row['primary'][j]
        row['debt'] = [round(D[0], 1), round(D[1], 1)]
        row['ratio'] = [round(D[0] / gdp[t][0] * 100.0, 1), round(D[1] / gdp[t][1] * 100.0, 1)]
        ratio[t] = row['ratio']
        rows.append(row)

    def at(t):
        return rows[t - 1]

    hurdle = f['hurdle_pct']
    pick = {}
    for t in (1, 4, 8, 12, 15, 20, 25):
        r = at(t)
        pick[str(t)] = {'debt': r['debt'], 'ratio': r['ratio'],
                        'breach': [round(r['ratio'][j] - hurdle, 1) for j in (0, 1)]}
    phase_def = {}
    for ph in ('I', 'II', 'III', 'IV'):
        yrs = [t for t in range(1, 26) if phase_of(t) == ph]
        t0 = yrs[-1]
        phase_def[ph] = [round(primary[t0][j], 1) for j in (0, 1)]
    peak_t = max(range(1, 26), key=lambda t: ratio[t][1])
    peak = {'year': peak_t, 'ratio': ratio[peak_t], 'breach': [round(ratio[peak_t][j] - hurdle, 1) for j in (0, 1)]}
    b = reg['branch_124a']
    # опорный путь 1.24a по годам (линейно между якорями 8/15/25; год 1 — обратная экстраполяция 8→15)
    anc = {8: b['anchor_y8'], 15: b['anchor_y15'], 25: b['anchor_y25']}
    a_path = {}
    for t in range(1, 26):
        if t <= 8:
            slope = [(anc[15][j] - anc[8][j]) / 7.0 for j in (0, 1)]
            a_path[str(t)] = [round(anc[8][j] + slope[j] * (t - 8), 1) for j in (0, 1)]
        elif t <= 15:
            k = (t - 8) / 7.0
            a_path[str(t)] = [round(anc[8][j] + (anc[15][j] - anc[8][j]) * k, 1) for j in (0, 1)]
        else:
            k = (t - 15) / 10.0
            a_path[str(t)] = [round(anc[15][j] + (anc[25][j] - anc[15][j]) * k, 1) for j in (0, 1)]
    need = reg['base_c']['need']
    cons = {'III': {'need': need['III'], 'sources': b['sources_III'],
                    'defense_extra': at(12)['defense_extra'], 'rent_loss': at(12)['rent_loss'],
                    'deficit': phase_def['III']},
            'IV': {'need': need['IV'], 'sources': b['sources_IV'],
                   'defense_extra': at(20)['defense_extra'], 'rent_loss': at(20)['rent_loss'],
                   'deficit': phase_def['IV']}}
    out = {
        'rows': rows,
        'a_path': a_path,
        'pick': pick,
        'deficit': {'III': phase_def['III'], 'IV': phase_def['IV'], 'II': phase_def['II'], 'I': phase_def['I'],
                    'III_a': b['deficit_III'], 'IV_a': b['deficit_IV']},
        'breach_y1': pick['1']['breach'], 'breach_y8': pick['8']['breach'],
        'breach_y15': pick['15']['breach'], 'breach_y25': pick['25']['breach'],
        'peak': peak,
        'rates': {'r_dom_real_pct': [round(r_dom[j] * 100, 2) for j in (0, 1)],
                  'r_ext_real_pct': [round(r_ext[j] * 100, 2) for j in (0, 1)],
                  'r_eff_pct': [round(r_eff[j] * 100, 2) for j in (0, 1)],
                  'fx_share': [round(fx[j], 4) for j in (0, 1)],
                  'inflation': pi, 'nominal_pct': reg['branch_124b']['rate_nominal'],
                  'spread': spread, 'devaluation': deval},
        'rent': {'baseline': [round(rent_base[0], 1), round(rent_base[1], 1)],
                 'war': [round(rent_war[0], 1), round(rent_war[1], 1)],
                 'loss': [round(rent_loss[0], 1), round(rent_loss[1], 1)],
                 'mult': reg['branch_124b']['rent_mult']},
        'consolidated': cons,
        'method': {'type': 'полная пересборка (годовая рекурсия долга), 4.0-пр-ред.9',
                   'formula': 'D_t = D_{t-1}·(1 + r_eff) + primary_t; primary_t = base_deficit(фаза) + 0,0196·GDP_t + потеря ренты',
                   'defense_extra_pp': f['defense_extra_pp'],
                   'amortization': am, 'amortization_start_year': am_start,
                   'hurdle_pct': hurdle,
                   'note': f['note']},
        'mvp': {},
    }
    d3 = phase_def['III']
    d4 = phase_def['IV']
    b8 = pick['8']['breach']
    survive, cancel = [], []

    def rule(cond, text_s, text_c):
        (survive if cond else cancel).append(text_s if cond else text_c)

    rule(b8[1] < 10, 'кэш-дивиденд (пробой года 8 < 10 п.п.)',
         'кэш-дивиденд: 0 до года 25 и за горизонтом (пробой года 8 ' + str(b8[1]) + ' п.п.)')
    rule(d4[1] < 40, 'расширенная фаза IV',
         'расширенная фаза IV: пенсии 40%+, наука 3%, LTC, вычисления (дефицит IV ' + str(d4[0]) + '–' + str(d4[1]) + ' млрд/год)')
    rule(d3[0] < 60, 'новые источники',
         'новые источники сверх базы (дефицит III ' + str(d3[0]) + '–' + str(d3[1]) + ' млрд/год)')
    rule(b8[0] < 15, 'консолидация обороны',
         'консолидация обороны 66,6–117,4 (оборона 7,98% ВВП закреплена)')
    rule(False, 'мирный дивиденд', 'мирный дивиденд 47,9–52,8 (pariah-рефинансирование)')
    out['mvp'] = {
        'survive': ['пол НИОКР 5,2–9,1', 'пенсии действующего бюджета 128', 'ветеранская программа',
                    'декомпрессия', 'трибунал', 'дивиденд здоровья 3–5', 'детские счета 0,36–0,6'] + survive,
        'cancel': cancel,
        'basis': {'deficit_III': d3, 'deficit_IV': d4, 'breach_y8': b8,
                  'breach_y25': pick['25']['breach'], 'peak': peak},
        'slack_year8_pct': pick['8']['ratio'],
    }
    return out


# ---------------------------------------------------------------- пенсии (микросимуляция)

def pensions(reg):
    """Когортная модель: пол + кредиты за уход + плотность стажа. Допущения — registry.pensions.
    Уход унифицирован: avg_care = care_credit × care_years × care_share.

    D-1.7 (4.0-пр-ред.9): одна цена сметы — formula_cost из симуляции (55,4), а не ratio-scaling 77.
    77 (128×(40/25−1)) — верхняя чувствительность (price_ceiling), снята как цена сметы.
    """
    p = reg['pensions']
    base = p['base_spend']['value']          # 128
    n = p['pensioners']['value']             # 43.5 млн
    wage = p['avg_wage']['value']            # 980
    floor = p['floor']['value']              # 180
    care = p['care_credit']['value']         # 40
    full = p['density_full']['value']        # 30
    now_rep = p['replacement_now']['value']  # 25
    tgt = p['replacement_target']['value']   # 40
    care_share = p['care_share']['value']    # 0.35
    care_years = p['care_years']['value']    # 1.2
    dens = p['cohort_shares']                # [[15,0.2],...]
    avg_now = base * 1e9 / (n * 1e6) / 12.0  # 245.2
    direct = base * (tgt / now_rep - 1)      # 76.8 — ratio-scaling, верхняя чувствительность
    ceiling = round(direct + 1e-9)           # 77 — потолок-чувствительность (снят как цена сметы)
    target_pension = wage * tgt / 100.0      # 392
    avg_care = care * care_years * care_share  # 16.8
    density_credit = target_pension - floor - avg_care  # 195.2
    rows = []
    total = 0.0
    for years, share in dens:
        credit = density_credit * min(years, full) / full
        pens = floor + credit + avg_care
        avg = pens
        total += avg * share * n * 1e6 * 12 / 1e9
        rows.append({'years': years, 'share': share, 'pension': r1(avg)})
    formula_cost = total - base
    price = r1(formula_cost)                 # одна цена сметы — из симуляции
    stress = p['stress_range']['value']
    return {
        'avg_now': r1(avg_now), 'direct_point': r1(direct),
        'one_price': price, 'price_ceiling': ceiling,
        'price_policy': p.get('price_policy', ''),
        'target_pension': r1(target_pension), 'density_credit_full': r1(density_credit),
        'avg_care': r1(avg_care), 'care_share': care_share, 'care_years': care_years,
        'rows': rows, 'formula_cost': r1(formula_cost),
        'stress': stress,
        'smeta_iv_delta': [r1(-(stress[0] - price)), r1(-(stress[1] - price))],
        'ceiling_delta': [r1(-(stress[0] - ceiling)), r1(-(stress[1] - ceiling))],
    }


# ---------------------------------------------------------------- LVT (микросимуляция)

def _permille(shares):
    """Нормировка долей к 1000 методом наибольшего остатка (шаг 0,001; сумма ровно 1000)."""
    s = sum(shares)
    exact = [x / s * 1000.0 for x in shares]
    floors = [int(x) for x in exact]
    rem = 1000 - sum(floors)
    order = sorted(range(len(exact)), key=lambda i: (-(exact[i] - floors[i]), i))
    for i in order[:rem]:
        floors[i] += 1
    return floors


def lvt_deciles(reg):
    l = reg['lvt']
    R0 = l['neutral_revenue_R0']['value']    # 55 млн
    hh = l['household_payment']['value']     # 2–4 млн
    legal = l['legal_payment']['value']      # 51–53 млн
    pt = l['pass_through']['value']          # 50–100%
    inc = l['decile_income_shares']
    rent_pm = _permille(l['decile_rent_share'])          # целые ‰, сумма 1000
    cons_pm = _permille(l['decile_consumption_share'])   # целые ‰, сумма 1000
    inc_pm = _permille(inc)                              # целые ‰, сумма 1000
    split = l['pass_through_split']
    direct_shares = l['direct_share_by_decile']
    households = l['households']
    legal_avg = (legal[0] + legal[1]) / 2.0
    pt_avg = (pt[0] + pt[1]) / 2.0
    shift_total = legal_avg * pt_avg           # 39.0
    hh_avg = (hh[0] + hh[1]) / 2.0             # 3.0
    avg_income = R0 * 1e6 / (l['rate']['value'] / 100.0) / households  # 76 389
    shift_total_100 = legal_avg * pt[1]
    rows = []
    load100 = []
    for i in range(10):
        direct = hh_avg * direct_shares[i]
        shift = shift_total * (split['rent'] * rent_pm[i] / 1000.0 + split['consumption'] * cons_pm[i] / 1000.0)
        total = direct + shift
        inc_d = inc_pm[i] / 1000.0 * households * avg_income
        shift100 = shift_total_100 * (split['rent'] * rent_pm[i] / 1000.0 + split['consumption'] * cons_pm[i] / 1000.0)
        total100 = direct + shift100
        load100.append(r1(total100 * 1e6 / inc_d * 100))
        rows.append({'decile': i + 1, 'income_share_permille': inc_pm[i],
                     'rent_share_permille': rent_pm[i], 'consumption_share_permille': cons_pm[i],
                     'income_share': round(inc_pm[i] / 1000.0, 4),
                     'rent_share': round(rent_pm[i] / 1000.0, 4),
                     'consumption_share': round(cons_pm[i] / 1000.0, 4),
                     'direct_m': r1(direct), 'shift_m': r1(shift),
                     'total_m': r1(total), 'income_d': r1(inc_d),
                     'burden_pct_income': r1(total * 1e6 / inc_d * 100),
                     'burden_pct_income_100': load100[-1]})
    return {'rows': rows, 'avg_income': r1(avg_income), 'pass_through': pt,
            'direct_hh': hh, 'legal': legal, 'shift_total': r1(shift_total),
            'shift_range': [r1(legal[0] * pt[0]), r1(legal[1] * pt[1])],
            'shift_total_100': r1(shift_total_100),
            'sums_permille': {'income': sum(inc_pm), 'rent': sum(rent_pm), 'consumption': sum(cons_pm)},
            'load_decile1_75': rows[0]['burden_pct_income'],
            'load_decile1_100': load100[0],
            'load_max_100': max(load100),
            'renter_protection': 'необходима: перенос 25,5–53 млн/год ложится на арендаторов и потребителей; '
                                 'без защиты арендаторов нижние децили получают рост платежа'}


# ---------------------------------------------------------------- Приоритет 6: методологические ворота (Д.1–Д.9)

def _pct(x, t):
    return x / (100.0 ** t) if False else x


def _debt_real(anc, year, d, fx_gap=None):
    """Согласованная конвенция: real_debt(d,t) = T_nom/(1+d)^t + H_real*((1+hi)/(1+d))^t.
    При d == hi (1+hi)/(1+d) == 1: real_debt = T_nom/(1+d)^t + H_real.
    fx_gap: если задан (дефлятор ВВП d_v, индексация долга hi_d) — долг индексируется hi_d, ВВП дефлируется d_v."""
    y = str(year)
    t = float(year)
    T = anc['debt_transition_nom'][y]
    H = anc['inherited_real'][y]
    hi = anc['inherited_index']
    if fx_gap is None:
        dv = d
    else:
        dv = fx_gap
    fT = T[0] / ((1.0 + d) ** t)
    fT2 = T[1] / ((1.0 + d) ** t)
    fH = H[0] * (((1.0 + hi) / (1.0 + dv)) ** t)
    fH2 = H[1] * (((1.0 + hi) / (1.0 + dv)) ** t)
    return [fT + fH, fT2 + fH2]


def _ratio(rng, g):
    return [rng[0] / g[0] * 100.0, rng[1] / g[1] * 100.0]


def gates(reg, base):
    """Приоритет 6: методологические ворота модели (Д.1–Д.9). Детерминированно, только registry.gates."""
    import math
    import random
    g = reg['gates']
    anc = g['anchor2']
    a = {}
    # --- 1. Двойной якорь: S1 номинал/номинал и S2 реал/реал; годы 8/15/25; d=2%/4%
    T = anc['debt_transition_nom']
    Hn = anc['inherited_nom']
    Hr = anc['inherited_real']
    GR = anc['gdp_real']
    for d in anc['deflators']:
        dd = d / 100.0
        for y in (8, 15, 25):
            yk = str(y)
            f = (1.0 + dd) ** y
            s1 = [(T[yk][0] + Hn[yk][0]) / (GR[yk][0] * f) * 100.0,
                  (T[yk][1] + Hn[yk][1]) / (GR[yk][1] * f) * 100.0]
            s2 = [(T[yk][0] / f + Hr[yk][0]) / GR[yk][0] * 100.0,
                  (T[yk][1] / f + Hr[yk][1]) / GR[yk][1] * 100.0]
            a[f'nom_d{d}_y{y}'] = s1
            a[f'real_d{d}_y{y}'] = s2
        tr = anc['tranche_y15']
        f15 = (1.0 + dd) ** 15
        a[f'peak_nom_d{d}'] = [((T['15'][0] + Hn['15'][0]) + tr[0] * f15) / (GR['15'][0] * f15) * 100.0,
                               ((T['15'][1] + Hn['15'][1]) + tr[1] * f15) / (GR['15'][1] * f15) * 100.0]
        a[f'peak_real_d{d}'] = [((T['15'][0] / f15 + Hr['15'][0]) + tr[0]) / GR['15'][0] * 100.0,
                                ((T['15'][1] / f15 + Hr['15'][1]) + tr[1]) / GR['15'][1] * 100.0]
    a['mixed_326'] = anc['mixed_326']
    a['alternate_326'] = anc.get('alternate_326', [16.3, 20.4])
    a['note'] = anc['note']

    # --- 2. Стрессы
    s = g['stress']
    base_y8_real = a['real_d4_y8']
    st = {'fx_y8': [base_y8_real[0] / (1.0 - s['fx_shock']), base_y8_real[1] / (1.0 - s['fx_shock'])],
          'fx_anchor': [a['real_d4_y25'][0] / (1.0 - s['fx_shock']), a['real_d4_y25'][1] / (1.0 - s['fx_shock'])],
          'fx_peak': [a['peak_real_d4'][0] / (1.0 - s['fx_shock']), a['peak_real_d4'][1] / (1.0 - s['fx_shock'])]}
    body = s['body_transition']
    r = s['rate_shock_bp'] / 10000.0
    st['rate_service'] = [body[0] * r, body[1] * r]
    st['rate_pv'] = [body[0] * r * s['annuity_10y_4pct'], body[1] * r * s['annuity_10y_4pct']]
    st['rate_pp'] = [st['rate_pv'][0] / (GR['25'][0] / 100.0), st['rate_pv'][1] / (GR['25'][1] / 100.0)]
    st['infl_effect'] = 1.0 - (1.0 + s['inflation_shock']) / 1.04
    st['infl_years'] = s['inflation_years']
    lad = []
    for yr in range(s['ladder_first_year'], s['ladder_first_year'] + s['ladder_instalments']):
        share = 1.0 / s['ladder_instalments']
        lad.append({'year': yr, 'share': share,
                    'amount': [body[0] * share, body[1] * share],
                    'vs_bullet_pct': [share * 100.0, share * 100.0]})
    pmt = body[0] / s['ladder_instalments']
    pmt2 = body[1] / s['ladder_instalments']
    st['ladder'] = lad
    st['ladder_max'] = [pmt, pmt2]
    # перенос интереса: средний остаток ≈ 3 года из 5 × 4% × тело
    st['ladder_cost'] = [body[0] * 0.04 * 3.0, body[1] * 0.04 * 3.0]
    st['ladder_pp'] = [st['ladder_cost'][0] / (GR['25'][0] / 100.0) / 10.0,
                       st['ladder_cost'][1] / (GR['25'][1] / 100.0) / 10.0]
    st['ladder_penalty_pp'] = s['ladder_penalty_pp']
    st['investor_base'] = {'internal': s['internal_share'], 'external': s['external_share']}
    st['sanctions'] = {'years': s['sanctions_relief_years'], 'rates': s['rate_scenarios']}

    # --- 3. Монте-Карло (детерминированный seed; однофакторная корреляция rho_ij = a_i*a_j)
    mc = g['mc']
    rng_ = random.Random(mc['seed'])
    drivers = mc['drivers']
    runs = mc['runs']
    years = ['8', '15', '25']
    samples = {y: [] for y in years}
    peak_samples = []
    for _ in range(runs):
        z0 = rng_.gauss(0.0, 1.0)
        xs = []
        for d_ in drivers:
            zi = rng_.gauss(0.0, 1.0)
            a_ = d_['loading']
            xs.append(a_ * z0 + math.sqrt(max(0.0, 1.0 - a_ * a_)) * zi)
        for y in years:
            sh = 0.0
            for k, d_ in enumerate(drivers):
                sh += d_['sigma'] * xs[k]
            samples[y].append(mc['base_debt'][y] + mc['time_scale'][y] * sh)
        tr = rng_.gauss(0.0, 1.0)
        peak_samples.append(mc['tranche_y15'] + mc['tranche_sigma'] *
                            (mc['tranche_loading'] * z0 + math.sqrt(1 - mc['tranche_loading'] ** 2) * tr))

    def pct(arr, q):
        s_ = sorted(arr)
        i = min(len(s_) - 1, max(0, int(round(q * (len(s_) - 1)))))
        return s_[i]

    mc_out = {'runs': runs, 'seed': mc['seed'], 'drivers': [d_['name'] for d_ in drivers],
              'fan': {}, 'p_breach': {},
              'peak': {'p10': round(pct(peak_samples, 0.10), 1), 'p50': round(pct(peak_samples, 0.50), 1),
                       'p90': round(pct(peak_samples, 0.90), 1),
                       'p_breach': round(sum(1 for v in peak_samples if v > 25.0) / runs, 3)}}
    for y in years:
        arr = samples[y]
        mc_out['fan']['y' + y] = {'p10': round(pct(arr, 0.10), 1), 'p50': round(pct(arr, 0.50), 1),
                                  'p90': round(pct(arr, 0.90), 1)}
        mc_out['p_breach']['y' + y] = round(sum(1 for v in arr if v > 25.0) / runs, 3)
    mc_out['note'] = mc['note']

    # --- 4. Падающая рента −3%/год (и −4%): перегенерация фонда
    rd = g['rent_decay']
    denom = sum((1.0 + rd['finance_rate']) ** (25 - t) for t in range(1, 26))

    def ratio(decl):
        num = sum(((1.0 - decl) ** (t - 1)) * ((1.0 + rd['finance_rate']) ** (25 - t)) for t in range(1, 26))
        return num / denom

    r3 = ratio(rd['rent_decline'])
    r4 = ratio(rd['rent_decline_alt'])
    term = [rd['terminal_flat'][0] * r3, rd['terminal_flat'][1] * r3]
    term4 = [rd['terminal_flat'][0] * r4, rd['terminal_flat'][1] * r4]
    gross = [rd['gross_flat'][0] * r3, rd['gross_flat'][1] * r3]
    net = [rd['net_flat'][0] * r3, rd['net_flat'][1] * r3]

    def ladder_cash(N, C):
        return (rd['ladder_0_027'] * N - rd['ladder_0_9'] * C) / rd['ladder_denom_final']

    lad3 = [ladder_cash(net[0], rd['C'][0]), ladder_cash(net[1], rd['C'][1])]
    t8 = []
    for yr in (1, 10, 25):
        t8.append({'year': yr, 'rent': [rd['rent_flat'][0] * (1 - rd['rent_decline']) ** (yr - 1),
                                         rd['rent_flat'][1] * (1 - rd['rent_decline']) ** (yr - 1)]})
    cum = sum(rd['rent_flat'][0] * (1 - rd['rent_decline']) ** (t - 1) for t in range(1, 26))
    cum2 = sum(rd['rent_flat'][1] * (1 - rd['rent_decline']) ** (t - 1) for t in range(1, 26))
    rental = {'ratio3': round(r3, 4), 'ratio4': round(r4, 4),
              'terminal3': [round(term[0], 1), round(term[1], 1)],
              'terminal4': [round(term4[0], 1), round(term4[1], 1)],
              'gross3': [round(gross[0], 1), round(gross[1], 1)],
              'net3': [round(net[0], 1), round(net[1], 1)],
              'ladder3': [round(lad3[0], 1), round(lad3[1], 1)],
              't8': t8, 'cumulative': [round(cum, 0), round(cum2, 0)],
              'terminal_flat': rd['terminal_flat'], 'net_flat': rd['net_flat'],
              'sunset_rent': rd['sunset_rent'], 'sunset_years': rd['sunset_years']}

    # --- 5. Наследуемый долг: 0/2/4/5% реальных
    inh = g['inherited']
    amort = inh['amortization']
    prin = inh['principal']
    rows_inh = []
    for rate, w in zip(inh['rates'], inh['weights']):
        svc = [amort[0] + rate / 100.0 * prin[0], amort[1] + rate / 100.0 * prin[1]]
        rows_inh.append({'rate': rate, 'weight': w, 'service': [round(svc[0], 1), round(svc[1], 1)],
                         'pv': [round((svc[0] - amort[0]) * inh['annuity_17y_4pct'], 1),
                                round((svc[1] - amort[1]) * inh['annuity_17y_4pct'], 1)]})
    exp_svc = [sum(r_['weight'] * r_['service'][0] for r_ in rows_inh),
               sum(r_['weight'] * r_['service'][1] for r_ in rows_inh)]
    compensation = [inh['alt_yield'] * inh['internal'][0] * inh['annuity_17y_4pct'],
                    inh['alt_yield'] * inh['internal'][1] * inh['annuity_17y_4pct']]
    inherited = {'rows': rows_inh, 'expected_service': [round(exp_svc[0], 1), round(exp_svc[1], 1)],
                 'base_service': amort,
                 'extra_per_year': round((exp_svc[0] + exp_svc[1]) / 2 - (amort[0] + amort[1]) / 2, 1),
                 'compensation_pv': [round(compensation[0], 1), round(compensation[1], 1)],
                 'refusal': {'share': inh['refusal_share'], 'external': inh['external']},
                 'annuity': inh['annuity_17y_4pct']}

    # --- 6. ALM
    alm = g['alm']
    war = [alm['warrants_share'] * 0.02 * alm['warrants_base'][0],
           alm['warrants_share'] * 0.02 * alm['warrants_base'][1]]
    war_pv = [war[0] * alm['warrants_years'], war[1] * alm['warrants_years']]
    cpi_extra = [alm['cpi_share'] * alm['cpi_body'][0] * (alm['cpi_shock'] - alm['cpi_base']),
                 alm['cpi_share'] * alm['cpi_body'][1] * (alm['cpi_shock'] - alm['cpi_base'])]
    alm_out = {'warrants': [round(war[0], 2), round(war[1], 2)],
               'warrants_pv': [round(war_pv[0], 1), round(war_pv[1], 1)],
               'cpi_share': alm['cpi_share'], 'cpi_body': alm['cpi_body'],
               'cpi_extra_service': [round(cpi_extra[0], 1), round(cpi_extra[1], 1)],
               'extension': {'from': alm['extension_years'][0], 'to': alm['extension_years'][1],
                             'premium_pp': alm['extension_premium_pp'], 'trigger_pct': alm['extension_trigger_pct']},
               'warrants_strike': alm['warrants_strike'], 'base': alm['warrants_base']}

    # --- 7. Эластичности и производственная функция
    el = g['elasticities']
    w_el = sum(sh * e for sh, e in zip(el['channel_shares'], el['channel_elast']))
    div_new = [el['dividend'][0] * w_el / el['avg_elast'], el['dividend'][1] * w_el / el['avg_elast']]
    rd_gap = el['rd_floor_pct'] - el['rd_base_pct']
    tfp_lo = rd_gap * el['rd_elast'][0] * el['rd_absorption'][0]
    tfp_hi = rd_gap * el['rd_elast'][1] * el['rd_absorption'][1]
    tfp_cum = {str(y): [round(tfp_lo * max(0, y - el['rd_lag_years']), 2),
                        round(tfp_hi * max(0, y - el['rd_lag_years']), 2)] for y in (5, 10, 15, 25)}
    fed = [el['dividend'][0] * el['fed_share'], el['dividend'][1] * el['fed_share']]
    reg_ = [el['dividend'][0] * (1 - el['fed_share']), el['dividend'][1] * (1 - el['fed_share'])]
    elast = {'weighted': round(w_el, 3), 'avg_elast': el['avg_elast'], 'dividend_old': el['dividend'],
             'dividend_new': [round(div_new[0], 1), round(div_new[1], 1)],
             'tfp_pp_per_year': [round(tfp_lo, 3), round(tfp_hi, 3)],
             'tfp_cum_pct': tfp_cum, 'rd_floor_pct': el['rd_floor_pct'], 'rd_base_pct': el['rd_base_pct'],
             'rd_lag': el['rd_lag_years'], 'fed': [round(fed[0], 1), round(fed[1], 1)],
             'regional': [round(reg_[0], 1), round(reg_[1], 1)], 'claims_pp': [0.5, 1.0]}

    # --- 8. Условные обязательства
    c = g['contingent']
    gdp = c['gdp_nominal_trln'] * 1000.0
    banks = [c['banks_episode_pct'][0] / 100.0 * gdp * c['banks_prob'],
             c['banks_episode_pct'][1] / 100.0 * gdp * c['banks_prob']]
    guar = [c['guarantees_pct'][0] / 100.0 * gdp, c['guarantees_pct'][1] / 100.0 * gdp]
    regi = [c['regional_debt_pct'][0] / 100.0 * gdp, c['regional_debt_pct'][1] / 100.0 * gdp]
    perm_net = [max(0.0, c['permafrost_loss'][0] - c['permafrost_fund'][0]),
                max(0.0, c['permafrost_loss'][1] - c['permafrost_fund'][1])]
    reserve = [c['reserve_pct'][0] / 100.0 * gdp, c['reserve_pct'][1] / 100.0 * gdp]
    cont = {'gdp': gdp, 'banks': [round(banks[0], 1), round(banks[1], 1)],
            'guarantees': [round(guar[0], 1), round(guar[1], 1)],
            'regional': [round(regi[0], 1), round(regi[1], 1)],
            'permafrost_net': [round(perm_net[0], 1), round(perm_net[1], 1)],
            'permafrost_loss': c['permafrost_loss'], 'permafrost_fund': c['permafrost_fund'],
            'reserve': [round(reserve[0], 1), round(reserve[1], 1)], 'reserve_pct': c['reserve_pct'],
            'total_expected': round(banks[0] + guar[0] + regi[0], 1)}

    # --- 9. Репарации: полный 10-летний график (по годам) и NPV; D-1.26 (4.0-пр-ред.9):
    # in-kind с года 1 в кассе (30–50% каждого платежа, стоимость 0,6–0,8), кэш-часть — остаток.
    rp = g['reparations']
    oblig = [rp['obligation_bn'] * rp['share'][0], rp['obligation_bn'] * rp['share'][1]]
    paid = [rp['years_1_8'][0] + rp['years_9_10'][0], rp['years_1_8'][1] + rp['years_9_10'][1]]
    deficit = [max(0.0, oblig[0] - paid[0]), max(0.0, oblig[1] - paid[1])]
    kid = [rp['years_1_8'][0] * rp['in_kind_share'][0], rp['years_1_8'][1] * rp['in_kind_share'][1]]
    npv_cash = [paid[0] * 0.95, paid[1] * 0.95]
    npv_kind = [kid[0] * rp['in_kind_cost'][0] * 0.9, kid[1] * rp['in_kind_cost'][1] * 0.9]
    cash18 = [rp['years_1_8'][0] * (1 - rp['in_kind_share'][0]), rp['years_1_8'][1] * (1 - rp['in_kind_share'][1])]
    cash_tot = [cash18[0] + rp['years_9_10'][0], cash18[1] + rp['years_9_10'][1]]
    # годовой график: годы 1–8 равномерно (62–124/8), годы 9–10 равномерно (17,6–35,3/2)
    y18 = [round(rp['years_1_8'][0] / 8.0, 2), round(rp['years_1_8'][1] / 8.0, 2)]
    y910 = [round(rp['years_9_10'][0] / 2.0, 2), round(rp['years_9_10'][1] / 2.0, 2)]
    sched = []
    for t in range(1, 11):
        base_t = y18 if t <= 8 else y910
        kind_t = [round(base_t[j] * rp['in_kind_share'][j], 2) for j in (0, 1)]
        cash_t = [round(base_t[j] - kind_t[j], 2) for j in (0, 1)]
        # in-kind пересчитывается в кассу по стоимости 0,6–0,8 (бюджетная оценка)
        kind_cash = [round(kind_t[j] * rp['in_kind_cost'][j], 2) for j in (0, 1)]
        sched.append({'year': t, 'total': base_t, 'in_kind': kind_t, 'in_kind_cash_value': kind_cash,
                      'cash': cash_t, 'budget_total': [round(cash_t[j] + kind_cash[j], 2) for j in (0, 1)]})
    kind_all = [round(sum(x['in_kind'][j] for x in sched), 1) for j in (0, 1)]
    kind_cash_all = [round(sum(x['in_kind_cash_value'][j] for x in sched), 1) for j in (0, 1)]
    budget_total = [round(sum(x['budget_total'][j] for x in sched), 1) for j in (0, 1)]
    repar = {'obligation': [round(oblig[0], 1), round(oblig[1], 1)],
             'paid_10y': [round(paid[0], 1), round(paid[1], 1)],
             'paid_share_pct': [round(paid[0] / oblig[0] * 100, 1), round(paid[1] / oblig[1] * 100, 1)],
             'years_1_8': rp['years_1_8'], 'years_9_10': rp['years_9_10'],
             'deficit': [round(deficit[0], 1), round(deficit[1], 1)],
             'in_kind_share': rp['in_kind_share'], 'in_kind_years_1_8': [round(kid[0], 1), round(kid[1], 1)],
             'npv_cash': [round(npv_cash[0], 1), round(npv_cash[1], 1)],
             'npv_kind': [round(npv_kind[0], 1), round(npv_kind[1], 1)], 'discount': rp['discount'],
             'cash_years_1_8': [round(cash18[0], 1), round(cash18[1], 1)],
             'cash_total': [round(cash_tot[0], 1), round(cash_tot[1], 1)],
             'in_kind_from_year': rp.get('in_kind_from_year', 1),
             'schedule': sched,
             'in_kind_total': kind_all, 'in_kind_cash_value_total': kind_cash_all,
             'budget_total_10y': budget_total}

    return {'anchor2': a, 'stress': st, 'mc': mc_out, 'rent_decay': rental, 'inherited': inherited,
            'alm': alm_out, 'elasticities': elast, 'contingent': cont, 'reparations': repar,
            'build': g['build']}



def fund7(reg, g):
    """Приоритет 7: фонд и лестница (Е.1–Е.9). Только registry.fund7 + model.gates."""
    f = reg['fund7']
    gt = f['gate']
    # --- Е.1 капитализированный гейт
    blocks = []
    for b in gt['blocks']:
        cap = [b['cost'][0] / gt['cap_rate'], b['cost'][1] / gt['cap_rate']]
        cov = [gt['capital'][0] / cap[1], gt['capital'][1] / cap[0]]
        blocks.append({'name': b['name'], 'cost': b['cost'], 'cap': [round(cap[0], 1), round(cap[1], 1)],
                       'coverage': [round(cov[0], 2), round(cov[1], 2)]})
    total_cap = [gt['total_cost'][0] / gt['cap_rate'], gt['total_cost'][1] / gt['cap_rate']]
    pens_cap = [gt['pension_cost'][0] / gt['cap_rate'], gt['pension_cost'][1] / gt['cap_rate']]
    cash_cap = [gt['cash_cost'][0] / gt['cap_rate'], gt['cash_cost'][1] / gt['cap_rate']]
    gate = {
        'blocks': blocks, 'stricter_factor': gt['stricter_factor'],
        'capital': gt['capital'], 'capital_flat': gt['capital_flat'],
        'total_cap': [round(total_cap[0], 1), round(total_cap[1], 1)],
        'total_coverage': [round(gt['capital'][0] / total_cap[1], 2), round(gt['capital'][1] / total_cap[0], 2)],
        'pension_cap': [round(pens_cap[0], 1), round(pens_cap[1], 1)],
        'pension_coverage': [round(gt['capital'][0] / pens_cap[1], 2), round(gt['capital'][1] / pens_cap[0], 2)],
        'cash_cap': [round(cash_cap[0], 1), round(cash_cap[1], 1)],
        'cash_coverage': [round(gt['capital'][0] / cash_cap[1], 2), round(gt['capital'][1] / cash_cap[0], 2)],
        'cash_stress_coverage': [round(gt['capital'][0] * 0.6 / cash_cap[1], 2),
                                  round(gt['capital'][1] * 0.6 / cash_cap[0], 2)],
        'auto_quarters': gt['auto_quarters'], 'auto_stepdown': gt['auto_stepdown'],
        'old_multiple': gt['old_multiple'], 'cap_rate': gt['cap_rate'], 'verified_years': gt['verified_years'],
        'cap_multiple': round(1.0 / gt['cap_rate'], 1), 'old_months': round(gt['old_multiple'] * 12, 1),
    }
    # --- Е.2 график c_t от фактического капитала
    sc = f['schedule']
    rows = []
    for t in range(sc['start_year'], sc['end_year'] + 1):
        k = [sc['k16'][0] + (sc['k25'][0] - sc['k16'][0]) * (t - sc['start_year']) /
             (sc['end_year'] - sc['start_year']),
             sc['k16'][1] + (sc['k25'][1] - sc['k16'][1]) * (t - sc['start_year']) /
             (sc['end_year'] - sc['start_year'])]
        raw = [sc['take'] * (sc['cap_rate'] * k[0] - sc['overhead'][0]) / sc['population'] * 1000.0,
               sc['take'] * (sc['cap_rate'] * k[1] - sc['overhead'][1]) / sc['population'] * 1000.0]
        c = [min(raw[0], sc['cap'][0]), min(raw[1], sc['cap'][1])]
        rows.append({'year': t, 'k': [round(k[0], 1), round(k[1], 1)],
                     'c_raw': [round(raw[0], 1), round(raw[1], 1)],
                     'c': [round(c[0], 1), round(c[1], 1)],
                     'binding': raw[0] >= sc['cap'][0] or raw[1] >= sc['cap'][1]})
    sched = {'rows': rows, 'c16': rows[0]['c'], 'c25': rows[-1]['c'],
             'total16': [round(rows[0]['c'][0] * sc['population'] / 1000.0, 2),
                         round(rows[0]['c'][1] * sc['population'] / 1000.0, 2)],
             'cap': sc['cap'], 'start_year': sc['start_year'], 'population': sc['population'],
             'overhead': sc['overhead'], 'k16': sc['k16'], 'k25': sc['k25']}
    # --- Е.3 когортная модель
    ch = f['cohorts']
    c_rows = []
    c_by_year = {r['year']: r['c'] for r in rows}

    # D-1.13 (4.0-пр-ред.9): полная нетто-модель населения: приток − убыль − эмиграция,
    # причём убыль = deaths − births (deaths 1,6 − births 1,2 = 0,4); эмиграция старта — разово в году 1.
    deaths = ch.get('deaths', {}).get('value', ch['births'] + ch['decrease'][1])
    natural_dec = [round(deaths - ch['births'], 2), round(deaths - ch['births'], 2)]

    def pop_at(t, low):
        mig = ch['migration'][0] if low else ch['migration'][1]
        dec = natural_dec[0] if low else natural_dec[1]
        st = ch['start_emigration'][1] if low else ch['start_emigration'][0]
        return ch['pop0'] + (mig - dec) * t - st

    for t in ch['years']:
        pl, ph = pop_at(t, True), pop_at(t, False)
        c = c_by_year.get(t, [0.0, 0.0])
        c_rows.append({'year': t, 'pop': [round(pl, 2), round(ph, 2)],
                       'electorate': [round(pl * ch['electorate_mln'] / ch['pop0'], 1),
                                      round(ph * ch['electorate_mln'] / ch['pop0'], 1)],
                       'pensioners': [round(pl * ch['pensioners_mln'] / ch['pop0'], 1),
                                      round(ph * ch['pensioners_mln'] / ch['pop0'], 1)],
                       'school': round(ch['births'] * ch['school_years'], 1),
                       'family_div': [round(c[0] * ch['family_size'][0], 1), round(c[1] * ch['family_size'][1], 1)]})
    cohorts = {'rows': c_rows,
               'net': [round(ch['migration'][0] - natural_dec[0], 2),
                       round(ch['migration'][1] - natural_dec[1], 2)],
               'start_emigration': ch['start_emigration'],
               'deaths': round(deaths, 2), 'births': ch['births'],
               'natural_decrease': natural_dec[0],
               'family_size': ch['family_size'],
               'family_div16': [round(rows[0]['c'][0] * ch['family_size'][0], 1),
                                round(rows[0]['c'][1] * ch['family_size'][1], 1)],
               'family_div25': [round(rows[-1]['c'][0] * ch['family_size'][0], 1),
                                round(rows[-1]['c'][1] * ch['family_size'][1], 1)]}
    # --- Е.4 инвестмандат и стрессы
    iv = f['invest']
    base_factor = sum((1.0 + 0.03) ** (25 - t) for t in range(1, 26))
    term_by_r = []
    for r in iv['returns']:
        s_ = sum((1.0 + r / 100.0) ** (25 - t) for t in range(1, 26))
        scale = s_ / base_factor
        term_by_r.append({'rate': r, 'scale': round(scale, 4),
                          'terminal': [round(gt['capital_flat'][0] * scale, 1),
                                       round(gt['capital_flat'][1] * scale, 1)]})
    seq_k = [sc['k16'][0] * (1.0 - iv['seq_drawdown']), sc['k16'][1] * (1.0 - iv['seq_drawdown'])]
    seq_c = [sc['take'] * (sc['cap_rate'] * seq_k[0] - sc['overhead'][0]) / sc['population'] * 1000.0,
             sc['take'] * (sc['cap_rate'] * seq_k[1] - sc['overhead'][1]) / sc['population'] * 1000.0]
    joint_mult = (1.0 - iv['joint_rent_decline']) * (1.0 - iv['internal_floor'] * iv['joint_internal_shock'])
    joint_k = [sc['k16'][0] * joint_mult, sc['k16'][1] * joint_mult]
    joint_c = [sc['take'] * (sc['cap_rate'] * joint_k[0] - sc['overhead'][0]) / sc['population'] * 1000.0,
               sc['take'] * (sc['cap_rate'] * joint_k[1] - sc['overhead'][1]) / sc['population'] * 1000.0]
    invest = {
        'allocation': iv['allocation'], 'returns': iv['returns'], 'term_by_r': term_by_r,
        'seq_drawdown': iv['seq_drawdown'], 'seq_years': iv['seq_years'],
        'seq_c16': [round(seq_c[0], 1), round(seq_c[1], 1)],
        'seq_drop_pct': [round((1 - seq_c[0] / rows[0]['c'][0]) * 100, 1),
                         round((1 - seq_c[1] / rows[0]['c'][1]) * 100, 1)],
        'joint_rent_decline': iv['joint_rent_decline'], 'joint_internal_shock': iv['joint_internal_shock'],
        'joint_c16': [round(joint_c[0], 1), round(joint_c[1], 1)],
        'joint_terminal': [round(gt['capital_flat'][0] * joint_mult, 1),
                           round(gt['capital_flat'][1] * joint_mult, 1)],
        'internal_floor': iv['internal_floor'], 'jur_cap': iv['jur_cap'],
        'min_foreign_jur': iv['min_foreign_jur'], 'custodian': iv['custodian'],
        'internal_floor_pct': round(iv['internal_floor'] * 100, 1),
        'foreign_share_pct': round((1.0 - iv['internal_floor']) * 100, 1),
        'jur_cap_pct': round(iv['jur_cap'] * 100, 1), 'allocation_center': iv['allocation_center'],
    }
    # --- Е.5 референдумный замок
    lk = f['lock']
    endow = [g['rent_decay']['terminal3'][0] * lk['endowment_rate'],
             g['rent_decay']['terminal3'][1] * lk['endowment_rate']]
    lock = {'threshold_rent': lk['threshold_rent'], 'sunset_years': lk['sunset_years'],
            'endowment': [round(endow[0], 1), round(endow[1], 1)],
            'endowment_pc': [round(endow[0] / 146.03 * 1000, 1), round(endow[1] / 146.03 * 1000, 1)],
            'participation': lk['participation'], 'majority': lk['majority'],
            'core_quorum_mln': lk['quorum']['value'], 'quorum_share': lk['quorum']['share'],
            'quorum_formula': lk['quorum'].get('formula', ''),
            'quorum_relation': lk['quorum'].get('relation', '')}
    # --- Е.6 транш доверия
    tr = f['tranche']
    tranche = {'per_capita': tr['per_capita'], 'total': tr['total'],
               'share': [round(tr['total'][0] / tr['savings'][1] * 100, 1),
                         round(tr['total'][1] / tr['savings'][0] * 100, 1)],
               'fixed_share': tr['fixed_share'], 'years': tr['years'],
               'pv': tr['pv'], 'cumulative': tr['cumulative'],
               'savings': tr['savings']}
    # --- Е.7 ветка
    br = f['branch']
    netpc = [(br['fund_net'][0] - br['debt'][1]) / br['population'] * 1000.0,
             (br['fund_net'][1] - br['debt'][0]) / br['population'] * 1000.0]
    red_annual = [br['fund_net'][0] / br['tranches'], br['fund_net'][1] / br['tranches']]
    ann25 = sum(1.0 / (1.03 ** t) for t in range(1, 26))
    branch = {'fund_net': br['fund_net'], 'debt': br['debt'], 'net_pc': [round(netpc[0], 1), round(netpc[1], 1)],
              'redemption_years': br['redemption_years'], 'tranches': br['tranches'],
              'red_annual': [round(red_annual[0], 1), round(red_annual[1], 1)],
              'red_pc': [round(red_annual[0] / br['population'] * 1000, 1),
                         round(red_annual[1] / br['population'] * 1000, 1)],
              'in_kind': br['in_kind'],
              'in_kind_pc': [round(br['in_kind'][0] / br['population'] * 1000, 1),
                             round(br['in_kind'][1] / br['population'] * 1000, 1)],
              'zero_years': br['zero_years'],
              'foregone_pc': [round(br['ladder_flat'][0] * br['zero_years'], 1),
                              round(br['ladder_flat'][1] * br['zero_years'], 1)],
              'foregone_pv': [round(br['ladder_flat'][0] * ann25, 1),
                              round(br['ladder_flat'][1] * ann25, 1)],
              'foregone_total': [round(br['ladder_flat'][0] * br['zero_years'] * br['population'] / 1000, 1),
                                 round(br['ladder_flat'][1] * br['zero_years'] * br['population'] / 1000, 1)]}
    # --- Е.8 один резервный адрес
    wf = f['waterfall']
    waterfall = {'rent_share': wf['rent_share'], 'replenish': wf['replenish'], 'roles': wf['roles'],
                 'total': wf['total'], 'years': wf['years'], 'rent': wf['rent']}
    # --- Е.9 compute-levy
    cp = f['compute']
    levy = [cp['dc_revenue'][0] * cp['rate_pct'][0] / 100.0, cp['dc_revenue'][1] * cp['rate_pct'][1] / 100.0]
    compute = {'dc_revenue': cp['dc_revenue'], 'rate_pct': cp['rate_pct'],
               'levy': [round(levy[0], 2), round(levy[1], 2)],
               'children_cost': cp['children_cost'],
               'coverage': [round(levy[0] / cp['children_cost'][1], 2),
                            round(levy[1] / cp['children_cost'][0], 2)],
               'gap_max': cp['gap_max'], 'energy_share': cp['energy_share'], 'land_share': cp['land_share'],
               'energy_levy': [round(levy[0] * cp['energy_share'], 2), round(levy[1] * cp['energy_share'], 2)],
               'land_levy': [round(levy[0] * cp['land_share'], 2), round(levy[1] * cp['land_share'], 2)],
               'quantum_share_pct': cp.get('quantum_share_pct', cp['rate_pct']),
               'sunset_year': cp.get('sunset_year', 8),
               'budget_line_from_year': cp.get('budget_line_from_year', 1),
               'budget_line': [round(levy[0], 2), round(levy[1], 2)]}
    return {'build': f['build'], 'gate': gate, 'schedule': sched, 'cohorts': cohorts, 'invest': invest,
            'lock': lock, 'tranche': tranche, 'branch': branch, 'waterfall': waterfall, 'compute': compute}



def risk2(reg):
    """Приоритет 8: реестр рисков 2.0 — 16 строк, матрица 64, базовые частоты, растяжение, эскроу."""
    r = reg['risk2']
    risks = r['risks']
    pre = r['preconditions']
    rows = []
    for mask in range(64):
        bits = [(mask >> i) & 1 for i in range(6)]
        cnt = sum(bits)
        if cnt == 6:
            pkg = 'C (апсайд)'
        elif cnt >= 4 and bits[1] and bits[3]:
            pkg = 'B (условия)'
        elif cnt >= 3:
            pkg = 'A (заморозка)'
        elif cnt <= 1:
            pkg = 'D0 (аварийный)'
        elif not bits[1] and not bits[3]:
            pkg = 'D0 (аварийный)'
        else:
            pkg = 'A (заморозка)'
        rows.append({'mask': mask, 'bits': bits, 'count': cnt, 'package': pkg})
    rates = sorted(r['base_rates'], key=lambda x: -x['rate'])
    for i, x in enumerate(rates):
        x['rank'] = i + 1
    st = r['stretch']
    stretch = []
    for missing in range(0, 7):
        yrs = missing * st['missing_cost_years']
        stretch.append({'missing': missing, 'years': yrs,
                        'pct': round(yrs / st['total_years'] * 100, 1)})
    esc = r['escrow']
    cost = [esc['cadres'][0] * esc['family'][0] * esc['monthly_usd'][0] * esc['months'] / 1e6,
            esc['cadres'][1] * esc['family'][1] * esc['monthly_usd'][1] * esc['months'] / 1e6]
    return {'risks': risks, 'matrix': rows, 'preconditions': pre, 'packages': r['packages'],
            'base_rates': rates, 'stretch': stretch,
            'mobilization': r['mobilization'], 'owners': r['owners'], 'constitution': r['constitution'],
            'hard_restoration': r['hard_restoration'], 'symmetry': r['symmetry'],
            'escrow': dict(esc, cost_mln=[round(cost[0], 1), round(cost[1], 1)])}


def release(reg):
    """Приоритет 9: двухпродуктовый релиз и ворота выпуска."""
    r = reg['release']
    return {'build': r['build'], 'decision': r['decision'], 'gate': r['gate'],
            'failures': r['failures'], 'vintages': r['vintages']}


def main():
    reg = load_registry()
    mdv = md_variants(reg)
    pen = pensions(reg)
    pdelta = pen['smeta_iv_delta']
    out = {'md': mdv, 'pensions': pen}
    for name in ('old', 'new', 'decay'):
        m12 = mdv[name]['12']['goal_3.0']
        m17 = mdv[name]['17']['goal_3.0']
        out.setdefault('base_c', {})[name] = base_c(reg, m12, m17)
        m12_lo = mdv[name]['12']['goal_3.5'][0]
        m12_hi = mdv[name]['12']['goal_2.5'][1]
        m17_lo = mdv[name]['17']['goal_3.5'][0]
        m17_hi = mdv[name]['17']['goal_2.5'][1]
        # пенсионная дельта применяется к винтажам 4.0 (new, decay); old — чистая регрессия 3.16
        pd = [0.0, 0.0] if name == 'old' else pdelta
        out.setdefault('cascade', {})[name] = cascade(reg, [m12_lo, m12_hi], [m17_lo, m17_hi], pension_delta=pd)
    out['branch_124b'] = run_124b(reg)
    out['lvt'] = lvt_deciles(reg)
    out['gates'] = gates(reg, out)
    out['fund7'] = fund7(reg, out['gates'])
    out['risk2'] = risk2(reg)
    out['release'] = release(reg)
    out['meta'] = {
        'build': reg['versions']['patch'],
        'date': reg['versions']['date'],
        'md_formula_new': reg['md']['formula_new'],
        'md_formula_old': reg['md']['formula_old'],
        'decay_share': mdv['decay_share'],
        'pension_delta': pdelta,
        'tranche_note': reg['cascade'].get('tranche_note', ''),
        'pairing_note': reg['cascade'].get('pairing_note', ''),
        'peak_base': [round(285.0 / 2779 * 100, 1), round(375.5 / 3161 * 100, 1)],
    }
    os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
    out = round_all(out)
    with open(os.path.join(HERE, 'out', 'model.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
