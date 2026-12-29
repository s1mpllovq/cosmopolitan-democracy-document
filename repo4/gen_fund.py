# -*- coding: utf-8 -*-
"""gen_fund.py — Приложение Е «Фонд и лестница» (приоритет 7, Е.1–Е.9) из out/model.json.

Пишет out/fund7.json: {"build": ..., "blocks": [...], "texts": {...}}.
Все числа — только из model.fund7 / registry (правило 1.80).
"""
import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def fmt(x):
    if isinstance(x, int):
        return str(x)
    s = f'{x:.2f}'.rstrip('0').rstrip('.')
    return s.replace('.', ',').replace('-', '−')


def f1(x):
    s = f'{x:.1f}'
    return s.replace('.', ',').replace('-', '−')


def rng(p, fn=f1):
    return f'{fn(p[0])}–{fn(p[1])}'


def rng2(p):
    return f'{fmt(p[0])}–{fmt(p[1])}'


def main():
    reg = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    m = json.load(open(os.path.join(HERE, 'out', 'model.json'), encoding='utf-8'))
    f = m['fund7']
    g = f['gate']
    sc = f['schedule']
    ch = f['cohorts']
    iv = f['invest']
    lk = f['lock']
    tr = f['tranche']
    br = f['branch']
    wf = f['waterfall']
    cp = f['compute']
    B = []

    def h1(t):
        B.append({'kind': 'h1', 'text': t})

    def h2(t):
        B.append({'kind': 'h2', 'text': t})

    def h3(t):
        B.append({'kind': 'h3', 'text': t})

    def p(t):
        B.append({'kind': 'p', 'text': t})

    def table(rows, caption):
        B.append({'kind': 'table', 'rows': rows, 'caption': caption})

    # ------------------------------------------------------------ Е.1
    h1('Приложение Е. Сборка ' + f['build'] + ': фонд и лестница — приоритет 7 (Е.1–Е.9)')
    h2('Е.1. Гейт лестницы против капитализированной стоимости')
    p('Правило лестницы заменено. Блок разблокируется, только если его капитализированная стоимость — '
      'стоимость блока / ' + fmt(g['cap_rate']) + ' (' + f1(g['cap_multiple']) + '× годового расхода) либо ' +
      fmt(g['verified_years']) + ' лет верифицированного потока плюс постоянный источник — покрыта фондом. '
      'Старый гейт ' + fmt(g['old_multiple']) + '× годового расхода (' + f1(g['old_months']) + ' месяца) '
      'снят как исторический: он сравнивал годовую стоимость с накопленным профицитом, а не бессрочное '
      'обязательство с капиталом. Действующий капитал при падающей ренте — ' + rng(g['capital']) +
      '; суммарная капитализированная стоимость лестницы — ' + rng(g['total_cap']) + ', покрытие ' +
      rng(g['total_coverage']) + '. Полностью проходит только блок 4 (ясли); блоки 2, 3 и 6 — лишь '
      'нижним углом; пенсионная формула и наука не проходят. Новый гейт строже старого в ' +
      f1(g['stricter_factor']) + ' раза.')
    rows = [['Блок', 'Стоимость', 'Капитализированная (÷ ' + fmt(g['cap_rate']) + ')', 'Покрытие фондом', 'Вердикт']]
    for b in g['blocks']:
        if b['coverage'][0] >= 1.0:
            v = 'проходит'
        elif b['coverage'][1] >= 1.0:
            v = 'частично (нижний угол)'
        else:
            v = 'не проходит'
        rows.append([b['name'], rng(b['cost']), rng(b['cap']), rng2(b['coverage']), v])
    table(rows, 'Таблица Е.1 (T-CAPGATE). Лестница против капитализированной стоимости: стоимость блока, '
                'капитализация при ' + fmt(g['cap_rate']) + ' и покрытие фондом (млрд долл. в постоянных ценах 2025 года).')
    p('Для пенсий и кэша действует отдельный, более жёсткий гейт: 100% капитализация бессрочного обязательства '
      'и стресс-буфер ' + fmt(reg['fund7']['gate']['stress_buffer']) + '×. Пенсионная формула (' +
      rng(reg['fund7']['gate']['pension_cost']) + ' млрд/год) капитализируется в ' + rng(g['pension_cap']) +
      ' при покрытии ' + rng2(g['pension_coverage']) + ' — не проходит. Кэш-дивиденд (' +
      rng(reg['fund7']['gate']['cash_cost']) + ' млрд/год) капитализируется в ' + rng(g['cash_cap']) +
      ', покрытие ' + rng2(g['cash_coverage']) + ' — база проходит, но совместный стресс даёт ' +
      rng2(g['cash_stress_coverage']) + ': нижний угол ниже ' + fmt(g['auto_stepdown']) + '.')
    rows = [['Обязательство', 'Годовой расход', 'Капитализированная стоимость', 'Покрытие', 'Вердикт']]
    rows.append(['Пенсионная формула', rng(reg['fund7']['gate']['pension_cost']), rng(g['pension_cap']),
                 rng2(g['pension_coverage']), 'не проходит'])
    rows.append(['Кэш-дивиденд', rng(reg['fund7']['gate']['cash_cost']), rng(g['cash_cap']),
                 rng2(g['cash_coverage']) + ' (стресс ' + rng2(g['cash_stress_coverage']) + ')',
                 'база проходит; стресс — ступень вниз'])
    rows.append(['Вся лестница', rng(reg['fund7']['gate']['total_cost']), rng(g['total_cap']),
                 rng2(g['total_coverage']), 'не проходит'])
    table(rows, 'Таблица Е.2 (T-STRICTGATE). Более жёсткий гейт пенсий и кэша: капитализированное бессрочное '
                'обязательство и стресс-буфер.')
    p('Приостановка переведена из политического решения в автоматику: если покрытие ниже 1 ' +
      fmt(g['auto_quarters']) + ' квартала подряд, блок приостанавливается; если ниже ' +
      fmt(g['auto_stepdown']) + ' — ступень вниз; голосование и усмотрение министерства не требуются. '
      'Проверка идёт по публикуемому реестру (Е.5), формула и порог закреплены референдумным замком.')

    # ------------------------------------------------------------ Е.2
    h2('Е.2. График c_t от фактического капитала года t')
    p('Печатные ' + rng(sc['cap']) + ' долл./чел. посчитаны от терминала года 25; платить начинается с года ' +
      fmt(sc['start_year']) + ', когда чистый капитал ещё ' + rng(reg['fund7']['schedule']['k16']) + '. График '
      'c_t считается от фактического капитала года t: c_t = min(' + fmt(reg['fund7']['schedule']['take']) +
      '·(' + fmt(reg['fund7']['schedule']['cap_rate']) + '·K_t − C)/' + fmt(sc['population']) + '·1000, потолок ' +
      rng(sc['cap']) + '), K_t линейно от ' + rng(reg['fund7']['schedule']['k16']) + ' к ' +
      rng(reg['fund7']['schedule']['k25']) + ', C = ' + rng(reg['fund7']['schedule']['overhead']) + '. '
      'Ранний кэш — ' + rng(sc['c16']) + ' долл./чел. (' + rng(sc['total16']) + ' млрд/год), к году 21 выходит '
      'на потолок ' + rng(sc['c25']) + '. Чувствительность «ступень 2 в году 10–11» снята: она нарушала '
      'календарный гейт фазы IV.')
    rows = [['Год', 'K_t', 'c_t (без потолка)', 'c_t (действующая)', 'Связывание потолком']]
    for r in sc['rows']:
        rows.append([str(r['year']), rng(r['k']), rng(r['c_raw']), rng(r['c']),
                     'да' if r['binding'] else 'нет'])
    table(rows, 'Таблица Е.3 (T-CSCHED). График c_t от фактического капитала года t (млрд долл.; долл./чел. в год).')

    # ------------------------------------------------------------ Е.3
    h2('Е.3. Когортная модель и единые знаменатели')
    p('Константа 146,03 на 25 лет заменена когортной моделью: население года t = ' + fmt(reg['fund7']['cohorts']['pop0']) +
      ' + (приток − убыль)·t − эмиграция старта; низ: ' + fmt(ch['net'][0]) + '/год и старт ' +
      fmt(ch['start_emigration'][1]) + ', верх: ' + fmt(ch['net'][1]) + '/год и старт ' +
      fmt(ch['start_emigration'][0]) + '. Население года 25 — ' + rng2(ch['rows'][-1]['pop']) + ' млн. '
      'Электорат = население×' + fmt(reg['fund7']['cohorts']['electorate_mln']) + '/' +
      fmt(reg['fund7']['cohorts']['pop0']) + '; пенсионеры = население×' +
      fmt(reg['fund7']['cohorts']['pensioners_mln']) + '/' + fmt(reg['fund7']['cohorts']['pop0']) +
      '; школьные места = ' + fmt(reg['fund7']['cohorts']['births']) + '×' +
      fmt(reg['fund7']['cohorts']['school_years']) + ' = ' + f1(ch['rows'][0]['school']) + ' млн; дивиденд — '
      'от c_t (Е.2). Это единый источник всех знаменателей: население, электорат, пенсионеры, школьные места, '
      'дивиденд.')
    rows = [['Год', 'Население', 'Электорат', 'Пенсионеры', 'Школьные места', 'Дивиденд семьи']]
    for r in ch['rows']:
        fd = rng2(r['family_div']) if r['family_div'][1] > 0 else '0'
        rows.append([str(r['year']), rng2(r['pop']), rng2(r['electorate']), rng2(r['pensioners']),
                     f1(r['school']), fd])
    table(rows, 'Таблица Е.4 (T-COHORT). Когортная таблица получателей по годам (млн человек; дивиденд семьи — '
                'долл./год).')
    def same(p):
        return fmt(p[0]) if abs(p[0] - p[1]) < 1e-9 else rng2(p)
    rows = [['Компонент', 'Низ', 'Верх'],
            ['Приток (иммиграция)', fmt(reg['fund7']['cohorts']['migration'][0]), fmt(reg['fund7']['cohorts']['migration'][1])],
            ['Убыль (естественная)', same(reg['fund7']['cohorts']['decrease']), same(reg['fund7']['cohorts']['decrease'])],
            ['Эмиграция старта (разово, год 1)', fmt(ch['start_emigration'][1]), fmt(ch['start_emigration'][0])],
            ['Нетто-баланс в год', fmt(ch['net'][0]), fmt(ch['net'][1])]]
    table(rows, 'Таблица Е.5 (T-COHORTBAL). Нетто-баланс когорт: приток 0,25–0,4 − убыль 0,4 = ' +
                fmt(ch['net'][0]) + ' / ' + fmt(ch['net'][1]) + ' млн человек в год; эмиграция старта — разово в году 1.')
    p('Калькулятор репатриации считает семью, а не одного человека: размер семьи ' +
      rng(ch['family_size']) + ' человека; дивиденд семьи в году 16 — ' + rng2(ch['family_div16']) +
      ', в году 25 — ' + rng2(ch['family_div25']) + ' долл./год.')

    # ------------------------------------------------------------ Е.4
    h2('Е.4. Инвестмандат, кастодиан, аллокация и стрессы')
    p('Инвестмандат: ' + iv['custodian'] + '. Базовая реальная доходность — ' +
      rng([iv['returns'][0], iv['returns'][1]]) + '% (нижняя), ' + fmt(iv['returns'][2]) + '% — ориентир; '
      'терминал при ' + rng([iv['returns'][0], iv['returns'][1]]) + '% падает до ' +
      rng(iv['term_by_r'][0]['terminal']) + '–' + rng(iv['term_by_r'][1]['terminal']) + ' (при ' +
      fmt(iv['returns'][2]) + '% — ' + rng(iv['term_by_r'][2]['terminal']) + ').')
    rows = [['Класс', 'Центр', 'Диапазон']]
    for a, c in zip(iv['allocation'], iv['allocation_center']):
        rows.append([a[0], str(c), f1(a[1]) + '–' + f1(a[2])])
    rows.append(['Итого', str(sum(iv['allocation_center'])), '—'])
    table(rows, 'Таблица Е.6 (T-ALLOC). Аллокация инвестмандата, %: ' +
                reg['fund7']['invest'].get('allocation_note', 'целевые веса') + '.')
    p('Sequence-of-returns: просадка ' + f1(iv['seq_drawdown'] * 100) + '% в годы ' +
      rng(iv['seq_years']) + ' (старт выплат) снижает c_16 до ' + rng(iv['seq_c16']) + ' — на ' +
      rng(iv['seq_drop_pct']) + '% ниже базы. Совместный стресс «рента −' +
      f1(iv['joint_rent_decline'] * 100) + '% и внутренние активы −' + f1(iv['joint_internal_shock'] * 100) +
      '%» (wrong-way risk) даёт терминал ' + rng(iv['joint_terminal']) + ' и c_16 ' + rng(iv['joint_c16']) +
      '. Внутренние активы — не менее ' + f1(iv['internal_floor_pct']) + '% (пол), но не более ' +
      f1(iv['jur_cap_pct']) + '% на одну иностранную юрисдикцию (потолок): при иностранной доле ' +
      f1(iv['foreign_share_pct']) + '% нужно не менее ' + str(iv['min_foreign_jur']) + ' иностранных юрисдикций.')
    rows = [['Сценарий', 'Терминал', 'c_16', 'Примечание']]
    rows.append(['База 3%', rng(iv['term_by_r'][2]['terminal']), rng(sc['c16']), 'ориентир'])
    rows.append(['Нижняя 2%', rng(iv['term_by_r'][1]['terminal']), '—', 'база 1–2%'])
    rows.append(['Нижняя 1%', rng(iv['term_by_r'][0]['terminal']), '—', 'база 1–2%'])
    rows.append(['Просадка ' + f1(iv['seq_drawdown'] * 100) + '% в годы ' + rng(iv['seq_years']),
                 '—', rng(iv['seq_c16']), 'падение ' + rng(iv['seq_drop_pct']) + '%'])
    rows.append(['Рента −' + f1(iv['joint_rent_decline'] * 100) + '% и активы −' + f1(iv['joint_internal_shock'] * 100) + '%',
                 rng(iv['joint_terminal']), rng(iv['joint_c16']), 'wrong-way risk'])
    table(rows, 'Таблица Е.7 (T-INVSTRESS). Доходность, sequence-of-returns и совместный стресс (млрд долл.; долл./чел.).')

    # ------------------------------------------------------------ Е.5
    h2('Е.5. Референдумный замок, реестр именных долей и sunset-конверсия')
    p('Изъятие тела фонда и смена правила источника — только референдумом: участие не ниже ' +
      f1(lk['participation'] * 100) + '%, большинство больше ' + f1(lk['majority'] * 100) + '% — ' +
      'строже конституционного кворума ядра (' + fmt(lk['quorum_share']) + '% = ' +
      fmt(lk['core_quorum_mln']) + ' млн); ядро кворума замка — ' + fmt(lk['core_quorum_mln']) +
      ' млн (' + fmt(lk['quorum_share']) + '%; прежние 33% = 37,1 млн — историч.), параметр fund7.lock.quorum. '
      'Публичный реестр именных долей рассылается '
      'каждому гражданину ежегодно; свидетельство показывает и актив (доля в фонде), и пассив (долг), то есть '
      'чистую позицию (Е.7). Sunset-конверсия: если рента ниже ' + fmt(lk['threshold_rent']) + ' млрд ' +
      fmt(lk['sunset_years']) + ' года подряд, фонд автоматически конвертируется в endowment с выплатой ' +
      fmt(reg['fund7']['lock']['endowment_rate'] * 100) + '% капитала: ' + rng(lk['endowment']) +
      ' млрд/год, или ' + rng(lk['endowment_pc']) + ' долл./чел. — без решения парламента.')

    # ------------------------------------------------------------ Е.6
    h2('Е.6. «Транш доверия»: решение, строка сметы и защита от аукциона')
    p('Предложение столбца А переведено в решение: «транш доверия» ' + rng(tr['per_capita']) +
      ' долл./чел. с года 1 — ' + rng(tr['total']) + ' млрд/год из верифицированной экономии прозрачности ' +
      rng(tr['savings']) + ' млрд (доля ' + rng(tr['share']) + '%). Это защищённая строка сметы: формула — ' +
      f1(tr['fixed_share'] * 100) + '% экономии, потолок ' + fmt(tr['per_capita'][1]) + ' долл./чел., '
      'автоматически, вне ежегодного голосования. Урок Аляски: фиксированная доля и потолок защищают от '
      'популистского аукциона и эрозии услуг; антинаталоговый электорат не получает права пересматривать '
      'формулу ежегодно. За ' + fmt(tr['years']) + ' лет — ' + rng(tr['cumulative']) + ' млрд, PV ' +
      rng(tr['pv']) + '.')
    rows = [['Параметр', 'Значение'],
            ['На человека', rng(tr['per_capita']) + ' долл./год'],
            ['Всего', rng(tr['total']) + ' млрд/год'],
            ['Экономия прозрачности', rng(tr['savings']) + ' млрд/год'],
            ['Доля экономии', rng(tr['share']) + '%'],
            ['Правило', f1(tr['fixed_share'] * 100) + '% экономии, потолок ' + fmt(tr['per_capita'][1]) + ' долл./чел.'],
            ['За 25 лет', rng(tr['cumulative']) + ' млрд; PV ' + rng(tr['pv']) + ' млрд']]
    table(rows, 'Таблица Е.8 (T-TRUST). «Транш доверия»: строка сметы, формула и защита от аукциона.')

    # ------------------------------------------------------------ Е.7
    h2('Е.7. Ветка: погашение именных долей, свидетельство чистой позиции, in-kind и «25 лет нуля»')
    p('Ветка без урегулирования: погашение именных долей — ' + str(br['tranches']) + ' равных траншей в годы ' +
      rng(br['redemption_years']) + '; годовой транш ' + rng(br['red_annual']) + ' млрд (' +
      rng(br['red_pc']) + ' долл./чел.). Свидетельство чистой позиции публикуется: фонд нетто ' +
      rng(br['fund_net']) + ' минус долг ' + rng(br['debt']) + ' = ' + rng(br['net_pc']) +
      ' долл./чел. (отрицательная у нижнего угла — гражданин должен больше, чем ему принадлежит). '
      'Обязательный in-kind дивиденд ветки — ' + rng(br['in_kind']) + ' млрд/год (' + rng(br['in_kind_pc']) +
      ' долл./чел.) с года 1. Строка «цена поколения перехода: ' + fmt(br['zero_years']) + ' лет нуля»: '
      'кэш-дивиденд равен нулю ' + fmt(br['zero_years']) + ' лет; недополучено ' + rng(br['foregone_pc']) +
      ' долл./чел. без дисконта (PV ' + rng(br['foregone_pv']) + '), всего ' + rng(br['foregone_total']) + ' млрд.')
    rows = [['Показатель', 'Значение'],
            ['Фонд нетто', rng(br['fund_net']) + ' млрд'],
            ['Долг', rng(br['debt']) + ' млрд'],
            ['Чистая позиция', rng(br['net_pc']) + ' долл./чел.'],
            ['Погашение именных долей', str(br['tranches']) + ' траншей в годы ' + rng(br['redemption_years']) + '; ' + rng(br['red_annual']) + ' млрд/год'],
            ['In-kind дивиденд', rng(br['in_kind']) + ' млрд/год (' + rng(br['in_kind_pc']) + ' долл./чел.)'],
            ['Цена поколения перехода', fmt(br['zero_years']) + ' лет нуля; ' + rng(br['foregone_pc']) + ' долл./чел.; PV ' + rng(br['foregone_pv'])]]
    table(rows, 'Таблица Е.9 (T-BRANCH). Ветка: погашение именных долей, чистая позиция и цена перехода.')

    # ------------------------------------------------------------ Е.8
    h2('Е.8. Один резервный адрес — три роли')
    p('Один резервный адрес получает три роли, и это больше не общая касса: вводится явный waterfall '
      'приоритетов. Первый приоритет — перекрёстный худший (' + fmt(wf['roles'][0]['target']) +
      ' млрд); второй — буфер триггера ' + fmt(g['old_multiple']) + '× блока 1 (' +
      rng([wf['roles'][1]['target_low'], wf['roles'][1]['target_high']]) + '); третий — операционный буфер '
      'лестницы (' + rng([wf['roles'][2]['target_low'], wf['roles'][2]['target_high']]) + '). Итого ' +
      rng(wf['total']) + ' млрд; пополнение ' + f1(wf['rent_share'] * 100) + '% ренты = ' +
      rng(wf['replenish']) + ' млрд/год, заполнение ' + rng(wf['years']) + ' года. Альтернатива — '
      'раздельные счета; при одном адресе расходование идёт только сверху вниз и публикуется.')
    rows = [['Приоритет', 'Роль', 'Цель, млрд']]
    rows.append(['1', wf['roles'][0]['name'], fmt(wf['roles'][0]['target'])])
    rows.append(['2', wf['roles'][1]['name'], rng([wf['roles'][1]['target_low'], wf['roles'][1]['target_high']])])
    rows.append(['3', wf['roles'][2]['name'], rng([wf['roles'][2]['target_low'], wf['roles'][2]['target_high']])])
    rows.append(['—', 'Итого', rng(wf['total'])])
    rows.append(['—', 'Пополнение ' + f1(wf['rent_share'] * 100) + '% ренты', rng(wf['replenish']) + '/год; ' + rng(wf['years']) + ' года'])
    table(rows, 'Таблица Е.10 (T-WATERFALL). Один резервный адрес — три роли: waterfall приоритетов.')

    # ------------------------------------------------------------ Е.9
    h2('Е.9. Compute-levy — преемник акциза')
    p('База compute-levy — выручка дата-центров ' + rng(cp['dc_revenue']) + ' млрд; квантовая доля ' +
      rng(cp['rate_pct']) + '% (энергопотребление ' + f1(cp['energy_share'] * 100) + '%, земля ' +
      f1(cp['land_share'] * 100) + '%). Выручка — ' + rng(cp['levy']) + ' млрд (энергия ' +
      rng(cp['energy_levy']) + ', земля ' + rng(cp['land_levy']) + '), покрытие детских счетов ' +
      rng(cp['children_cost']) + ' — ' + rng2(cp['coverage']) + '; худший угол даёт дефицит ' +
      fmt(cp['gap_max']) + ' млрд. Честно: sunset детских счетов после года 8 закрыт преемником только '
      'на бумаге — пока ставка не введена в закон и не закреплена earmark, счётчик идёт к нулю.')
    rows = [['Параметр', 'Значение'],
            ['База: выручка дата-центров', rng(cp['dc_revenue']) + ' млрд'],
            ['Квантовая доля', rng(cp['rate_pct']) + '%'],
            ['Выручка levy', rng(cp['levy']) + ' млрд (энергия ' + rng(cp['energy_levy']) + ', земля ' + rng(cp['land_levy']) + ')'],
            ['Детские счета', rng(cp['children_cost']) + ' млрд/год'],
            ['Покрытие', rng2(cp['coverage']) + '; худший дефицит ' + fmt(cp['gap_max']) + ' млрд']]
    table(rows, 'Таблица Е.11 (T-COMPUTE). Compute-levy как преемник акциза: база, доля и покрытие детских счетов.')

    T = {
        'fund7_note': ('Действующий график c_t — Е.2: ' + rng(sc['c16']) + ' долл./чел. в году ' +
                       fmt(sc['start_year']) + ' → ' + rng(sc['c25']) + ' к году 21; плоский поток ' +
                       rng(sc['cap']) + ' от терминала — историч.'),
    }
    out = {'build': f['build'], 'blocks': B, 'texts': T}
    with io.open(os.path.join(HERE, 'out', 'fund7.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print('fund7 blocks', len(B), 'tables', sum(1 for b in B if b['kind'] == 'table'), 'texts', len(T))


if __name__ == '__main__':
    main()
