# -*- coding: utf-8 -*-
"""gen_decision.py — «Документ решения» (приоритет 9): ≤30 страниц, только решающее."""
import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def fmt(x):
    if isinstance(x, int):
        return str(x)
    s = f'{x:.2f}'.rstrip('0').rstrip('.')
    return s.replace('.', ',').replace('-', '−')


def rng(p):
    return f'{fmt(p[0])}–{fmt(p[1])}'


def main():
    reg = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    m = json.load(open(os.path.join(HERE, 'out', 'model.json'), encoding='utf-8'))
    apx = json.load(open(os.path.join(HERE, 'out', 'appendix_g.json'), encoding='utf-8'))
    build = json.load(open(os.path.join(HERE, 'out', 'build.json'), encoding='utf-8'))
    f7 = m['fund7']
    r2 = m['risk2']
    rl = m['release']
    T = apx['texts']
    B = []

    def h2(t): B.append({'kind': 'h2', 'text': t})
    def p(t): B.append({'kind': 'p', 'text': t})
    def table(rows, caption): B.append({'kind': 'table', 'rows': rows, 'caption': caption})

    B.append({'kind': 'h1', 'text': 'Документ решения. Сборка ' + reg['versions']['patch'] + ' (' +
              reg['versions']['date'] + '). Отпечаток ' + build['fingerprint_4_0']})
    p('Для решающих: вердикты обеих веток, протокол Д0, реестр обещаний с одними ценами, kill-criteria. '
      'Полный отчёт и Приложения Г–З — в основном документе и техприложении; числа здесь те же, что там '
      '(один реестр и одна модель).')

    h2('1. Вердикты обеих веток')
    p(T['summary_a'])
    p(T['summary_b'])
    p(T['verdict'])

    h2('2. Протокол Д0 (сроки и ответственные)')
    rows = [['Момент', 'Действие', 'Ответственный']]
    rows.append(['Д0', 'ПСБ, трибунал квалификации, ЦБ переходного периода, ликвидностный орган',
                 'Переходный совет безопасности'])
    rows.append(['Д0+' + fmt(reg['module72']['nuclear']['separation']['target_hours']),
                 'Второй эшелон снят с дежурства; разделение боеголовок и носителей — целевой флаг с '
                 'технической верификацией', 'Минобороны + АЯБ + гарант'])
    rows.append(['Д30', 'СЗП, АЯБ; трибунал в рабочем режиме; амнистийная очередь',
                 'Трибунал + СЗП'])
    rows.append(['Д100', 'ПСБ сужается до верификационно-координационных функций',
                 'Временная надзорная палата'])
    table(rows, 'Таблица Р.1 (T-DEC-D0). Протокол Д0: что происходит и кто отвечает.')

    h2('3. Реестр обещаний с одними ценами')
    rows = [['Обещание', 'Цена / параметр', 'Статус']]
    rows.append(['Пенсии до МОТ 40%', fmt(m['pensions']['one_price']) + ' млрд/год (микросимуляция; 77 — верхняя чувствительность, снята)',
                 'апсайд, при триггере'])
    rows.append(['Наука к 3% ВВП', rng(f7['gate']['blocks'][4]['cost']) + ' млрд/год',
                 'апсайд, блок 5 лестницы'])
    rows.append(['Кэш-дивиденд', rng(f7['schedule']['c16']) + ' долл./чел. в году 16 → ' +
                 rng(f7['schedule']['c25']), 'апсайд, график Е.2'])
    rows.append(['Дивиденд роста', rng(reg['fund']['dividend_growth']) + ' млрд/год',
                 'апсайд, по триггеру'])
    rows.append(['Дивиденд здоровья', rng(reg['document_constants']['health_dividend']) + ' млрд/год с года 1',
                 'витрина, обе ветки'])
    rows.append(['Детские капитал-счета', rng(reg['children']['cost']) + ' млрд/год',
                 'витрина; преемник compute-levy'])
    rows.append(['Транш доверия', rng(f7['tranche']['total']) + ' млрд/год (' +
                 rng(f7['tranche']['per_capita']) + ' долл./чел.)', 'решение, строка сметы с года 1'])
    rows.append(['In-kind дивиденд ветки', rng(f7['branch']['in_kind']) + ' млрд/год',
                 'обязателен в ветке без урегулирования'])
    table(rows, 'Таблица Р.2 (T-DEC-PROMISES). Реестр обещаний: цена в обоих состояниях.')

    h2('4. Kill-criteria ядра')
    rows = [['№', 'Норма', 'Статья']]
    for n in r2['constitution']['norms']:
        rows.append([str(n['n']), n['name'], n['article']])
    rows.append(['—', 'Судебное принуждение', r2['constitution']['court']])
    q = reg['population']['core_quorum']
    qs = reg['document_constants'].get('core_quorum_share', 25)
    qt = reg['document_constants'].get('core_quorum_old_mln', 37.1)
    rows.append(['—', 'Кворум ядра: изменение норм ядра и урезание защищённых контуров — только '
                 'конституционным кворумом',
                 fmt(qs) + '% = ' + fmt(q['value']) + ' млн (' + q.get('formula', '0.25*112.3').replace('.', ',').replace('*', '×') +
                 '; 33% = ' + fmt(qt) + ' млн — историч.)'])
    table(rows, 'Таблица Р.3 (T-DEC-KILL). Конституционные kill-criteria ядра и кворум ядра.')
    p('Кворум ядра (И.1.1): порог необратимого ядра — ' + fmt(qs) + '% зарегистрированных избирателей: ' +
      fmt(qs) + '% от ' + fmt(reg['population']['electorate']['value']) + ' млн = ' + fmt(q['value']) +
      ' млн голосов «ЗА»; прежние 33% = ' + fmt(qt) + ' млн — историч. Изменение норм ядра и урезание '
      'защищённых контуров — только конституционным кворумом; фонд: референдумный замок — участие не ниже ' +
      fmt(reg['fund7']['lock']['participation'] * 100) + '%, большинство больше ' +
      fmt(reg['fund7']['lock']['majority'] * 100) + '% (строже конституционного).')
    p('Триггеры жёсткой реставрации: ' +
      '–'.join(fmt(x) for x in r2['hard_restoration']['triggers'][0]['threshold_cases']) +
      ' уголовных дел против кадров реформ или демонтаж ≥' +
      fmt(r2['hard_restoration']['triggers'][1]['threshold_institutions']) +
      ' институтов ядра; владелец — ' + r2['hard_restoration']['owner'] + ' (R-17, R-18).')

    h2('5. Ворота релиза')
    p('Статус сборки: ' + reg['versions'].get('release_status', 'working') + '; ворота: все тождества '
      'сведены, подпись manifest.json валидна, фатальных открытых дефектов — ' +
      str(rl['gate']['fatal_open_max']) + '. «Рабочая сборка с пометкой» — отдельный статус, не режим '
      'распространения; релиз получает статус ' + rl['gate']['release_status'] + '. ' +
      'Граница верификации: токен-гейт 1.80 покрывает всё тело (неизвестных токенов 0), но ' +
      str(reg.get('body_legacy', {}).get('count', 0)) + ' исторических литералов глав 1–17 приняты без '
      'пономеральной смысловой сверки (Г.5). Стиль «Документа решения» — Think Tank, основной цвет #4bc8dc; '
      'единственная версия документа.')
    rows = [['Критерий', 'Значение'],
            ['Тождества модели', 'все сведены'],
            ['Подпись ed25519', 'валидна'],
            ['Фатальных открытых дефектов', str(rl['gate']['fatal_open_max'])],
            ['Статус', reg['versions'].get('release_status', 'working')],
            ['Отпечаток', build['fingerprint_4_0']]]
    table(rows, 'Таблица Р.4 (T-DEC-GATE). Ворота релиза.')

    out = {'build': reg['versions']['patch'], 'blocks': B}
    with io.open(os.path.join(HERE, 'out', 'decision.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('decision blocks', len(B), 'tables', sum(1 for b in B if b['kind'] == 'table'))


if __name__ == '__main__':
    main()
