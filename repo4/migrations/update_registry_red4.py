# -*- coding: utf-8 -*-
"""Обновляет registry.yaml для 4.0-пр-ред.4: gates (Д.1–Д.9), tribunal flow/pool, separation, versions."""
import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(os.path.dirname(HERE), 'repo4')
P = os.path.join(REPO, 'registry.yaml')
reg = json.load(open(P, encoding='utf-8'))

reg['_meta']['patch'] = '4.0-пр-ред.4 (23.12.2026)'
reg['_meta']['assembly'] = ('22.11.2026 = 21.11.2026 + патчи 3.0–3.26 + 4.0-пр + 4.0-пр-ред.2 + '
                            '4.0-пр-ред.3 + 4.0-пр-ред.4')

v = reg['versions']
v['fingerprint_4_0'] = 'PENDING'
v['patch'] = '4.0-пр-ред.4'
v['date'] = '23.12.2026'
v['prev_fingerprint_4_0'] = '4.0-fac2-11a4-afc1'
v['prev_fingerprint_4_0_red2'] = '4.0-720e-e48b-078a'
v['prev_fingerprint_4_0_red1'] = '4.0-116c-0546-7065'
v['fingerprint_3_26'] = '3.26-4e1f-9c2b-77ad'
v['pubkey_fp'] = 'e152dec0cf86addc'
v['pubkey_fp_prev'] = '698f95e6fa27b8f9'
v['prev_content_sha256_red3'] = 'fac211a4afc1618912c9d91cd11674d59a6af503b601f77891a8056b473eafa0'
v['fingerprint_note'] = ('12 hex (48 бит); отпечаток 4.0-пр-ред.4 вычислен от SHA-256 контента '
                         '(registry+defects+model.json, LF); 4.0-fac2-11a4-afc1, 4.0-720e-e48b-078a, '
                         '4.0-116c-0546-7065 и 3.26-4e1f-9c2b-77ad — историч.')

# --- tribunal: поток амнистий vs пул декомпрессии
t = reg['module72']['tribunal']
t['flow_grave_low'] = 750
t['flow_grave_high'] = 1250
t['flow_grave_window'] = [0.5, 0.9]
t['pool_grave_low'] = 6000
t['pool_grave_high'] = 25000
t['pool_grave_window'] = [4.1, 17.1]
t['note'] = ('λ = амнистийный поток 25 тыс. досье за 2 года = 12,5 тыс./год; тяжкие 3–5% потока = '
             '750–1250 досье → окно 0,5–0,9 года при 12 коллегиях (103 коллегии — на весь поток). '
             'Пул декомпрессии 200–500 тыс. человек: тяжкие 3–5% = 6–25 тыс. — уголовный трек вне '
             'амнистийной очереди, окно 4,1–17,1 года при 12 коллегиях.')

# --- nuclear: de-alerting separation as target flag
reg['module72']['nuclear']['separation'] = {
    'target_hours': 72,
    'realistic_months': [3, 6],
    'flag': 'целевой флаг',
    'mandatory_step': 'снятие второго эшелона с боевого дежурства и пломбирование'
}

# ---------------------------------------------------------------- gates (Приложение Д)
reg['gates'] = {
    'build': '4.0-пр-ред.4',
    'anchor2': {
        'deflators': [2, 4],
        'debt_transition_nom': {'8': [189.8, 348.1], '15': [157.5, 294.8], '25': [87.1, 169.1]},
        'inherited_real': {'8': [346.0, 370.0], '15': [197.6, 211.8], '25': [0.0, 0.0]},
        'inherited_nom': {'8': [360.0, 385.0], '15': [211.6, 226.8], '25': [0.0, 0.0]},
        'inherited_index': 0.04,
        'gdp_real': {'8': [2469.0, 2620.0], '15': [2779.0, 3161.0], '25': [3292.0, 4132.0]},
        'mixed_326': [20.6, 25.5],
        'tranche_y15': [430.7, 506.5],
        'tranche_y15_note': ('пик года 15 с траншем 4.0-базы: транш 430,7–506,5 (в ценах 2025) '
                             'делится на реальный ВВП года 15; конвенция 3.16 — номинальный транш '
                             'на реальный ВВП, помечена как конвенционная'),
        'note': ('S1 (номинал/номинал) и S2 (реал/реал) при одном дефляторе совпадают тождественно; '
                 'S2: real_debt(d,t) = T_nom/(1+d)^t + H_real (H_real — база в постоянных ценах 2025, '
                 'не пересчитывается при смене d; S1 использует H_nom 360–385). '
                 'Смешанный конверт 3.26 (переходный 2%, наследуемый 4%) — недействителен.')
    },
    'stress': {
        'fx_shock': 0.30,
        'rate_shock_bp': 300,
        'inflation_shock': 0.07,
        'inflation_years': 3,
        'ladder_instalments': 5,
        'ladder_first_year': 6,
        'ladder_penalty_pp': 0.5,
        'body_transition': [189.8, 348.1],
        'body_supply': [360.0, 385.0],
        'annuity_10y_4pct': 8.1109,
        'internal_share': [230.0, 250.0],
        'external_share': [110.0, 150.0],
        'sanctions_relief_years': [3, 6, 99],
        'rate_scenarios': [6.0, 7.5, 9.0],
        'note': ('курс −30%: долг/ВВП ÷ 0,7; ставка +300 б.п.: +3% × тело 189,8–348,1 на 10 лет; '
                 'инфляция 7% три года: фиксированный долг −(1−(1,07/1,04)^3) к реальному; '
                 'лесенка: 5 равных платежей 20% в годы 6–10; сценарии снятия санкций: год 3/6/никогда × ставка')
    },
    'mc': {
        'runs': 10000,
        'seed': 20261223,
        'drivers': [
            {'name': 'growth', 'sigma': 1.3, 'loading': 0.8},
            {'name': 'rent', 'sigma': 0.30, 'loading': 0.7},
            {'name': 'fx', 'sigma': 4.0, 'loading': 0.5},
            {'name': 'rate', 'sigma': 0.8, 'loading': 0.3},
            {'name': 'pensions', 'sigma': 0.5, 'loading': 0.2},
            {'name': 'defense', 'sigma': 0.9, 'loading': 0.2}
        ],
        'base_debt': {'8': 21.7, '15': 11.1, '25': 1.25},
        'time_scale': {'8': 1.0, '15': 0.55, '25': 0.30},
        'tranche_y15': 14.9,
        'tranche_sigma': 1.2,
        'tranche_loading': 0.3,
        'note': ('однофакторная корреляция ρ_ij = a_i·a_j (PSD по построению); x_i = a_i·z0 + '
                 'sqrt(1−a_i²)·z_i; долг_t = base_t + time_scale_t·Σ σ_k·x_k (+ транш года 15); '
                 'fan-chart P10/P50/P90; P(пробой 25%) по годам; seed фиксирован — прогон детерминирован')
    },
    'rent_decay': {
        'rent_decline': 0.03,
        'rent_decline_alt': 0.04,
        'rent_flat': [35.0, 50.0],
        'terminal_flat': [613.0, 865.0],
        'gross_flat': [579.3, 811.6],
        'net_flat': [514.3, 658.6],
        'finance_rate': 0.03,
        'ladder_0_027': 0.027,
        'ladder_0_9': 0.9,
        'ladder_denom': 0.14603,
        'ladder_d': 1.636,
        'ladder_denom_final': 0.191909,
        'decline_factor': 0.97,
        'growth_factor': 1.03,
        'C': [2.9, 4.6],
        'sunset_rent': [35.0, 50.0],
        'sunset_years': 3,
        'note': ('ratio = Σ 0,97^(t−1)·1,03^(25−t) / Σ 1,03^(25−t) (t=1..25); терминал = плоский × ratio; '
                 'лестница по формуле (0,027·N − 0,9·C)/0,14603; sunset: автопересмотр при ренте ниже '
                 'порога 35 три года подряд')
    },
    'inherited': {
        'rates': [0.0, 2.0, 4.0, 5.0],
        'weights': [0.4, 0.3, 0.2, 0.1],
        'amortization': [21.2, 22.6],
        'principal': [360.0, 385.0],
        'annuity_17y_4pct': 12.1657,
        'internal': [230.0, 250.0],
        'external': [110.0, 150.0],
        'alt_yield': 0.02,
        'refusal_share': [0.30, 0.50],
        'note': ('сервис = амортизация + r×360–385; веса сценариев 0/2/4/5% = 0,4/0,3/0,2/0,1; '
                 'ожидание = Σ вес×сервис; PV-хэйркат = (сервис − база)×12,1657; '
                 'компенсация НПФ/банкам = alt_yield×internal×12,1657; отказ внешних держателей 30–50%')
    },
    'alm': {
        'warrants_share': 0.20,
        'warrants_strike': 0.03,
        'warrants_base': [300.0, 498.0],
        'warrants_years': 10,
        'cpi_share': 0.25,
        'cpi_body': [189.8, 348.1],
        'cpi_shock': 0.07,
        'cpi_base': 0.04,
        'extension_years': [25, 30],
        'extension_premium_pp': 0.4,
        'extension_trigger_pct': 22.0,
        'note': ('GDP-linked warrants: 20% × max(0, g−3%) × база 300–498; CPI-linked доля 25% тела; '
                 'contingent maturity: 25→30 лет при долге >22%, премия +0,4 п.п.')
    },
    'elasticities': {
        'channel_shares': [0.40, 0.40, 0.20],
        'channel_elast': [0.15, 0.40, 0.20],
        'avg_elast': 0.333,
        'dividend': [60.0, 135.0],
        'rd_base_pct': 1.45,
        'rd_floor_pct': 3.0,
        'rd_elast': [0.08, 0.12],
        'rd_lag_years': 5,
        'rd_absorption': [0.6, 0.8],
        'fed_share': 0.60,
        'note': ('взвешенная эластичность = Σ доля×эластичность = 0,26 против средней 0,333; '
                 'дивиденд пересчитан пропорционально; TFP = (пол−база)×эластичность×абсорбция после лага 5; '
                 'федерально-региональная декомпозиция 60/40')
    },
    'contingent': {
        'gdp_nominal_trln': 2.57,
        'banks_episode_pct': [2.0, 5.0],
        'banks_prob': 0.20,
        'guarantees_pct': [0.2, 0.4],
        'regional_debt_pct': [0.3, 0.5],
        'permafrost_loss': [115.0, 169.0],
        'permafrost_fund': [42.0, 89.0],
        'reserve_pct': [1.0, 2.0],
        'note': ('резервная строка 1–2% ВВП; разметка «источник: дивиденд роста» — только при '
                 'квантовой доле ≤ покрытия')
    },
    'reparations': {
        'obligation_bn': 588.0,
        'share': [0.15, 0.30],
        'years_1_8': [62.0, 124.0],
        'years_9_10': [17.6, 35.3],
        'in_kind_share': [0.30, 0.50],
        'discount': 0.05,
        'in_kind_cost': [0.6, 0.8],
        'note': ('обязательство 15–30% от 588 = 88,2–176,4; график годы 1–8 62–124 + годы 9–10 17,6–35,3 = '
                 '79,6–159,3 (≈90% обязательства); in-kind с года 1: 30–50%; NPV «кэш в долг» vs in-kind при 5%')
    }
}

with io.open(P, 'w', encoding='utf-8', newline='\n') as f:
    json.dump(reg, f, ensure_ascii=False, indent=1)
print('registry updated: gates + versions', v['patch'], v['date'])
