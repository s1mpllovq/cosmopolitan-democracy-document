# -*- coding: utf-8 -*-
"""gen_risk2.py — Приложение Ж «Реестр рисков 2.0» (приоритет 8) из model.risk2."""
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
    return f'{x:.1f}'.replace('.', ',').replace('-', '−')


def main():
    reg = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    m = json.load(open(os.path.join(HERE, 'out', 'model.json'), encoding='utf-8'))
    r = m['risk2']
    B = []

    def h2(t): B.append({'kind': 'h2', 'text': t})
    def h3(t): B.append({'kind': 'h3', 'text': t})
    def p(t): B.append({'kind': 'p', 'text': t})
    def table(rows, caption): B.append({'kind': 'table', 'rows': rows, 'caption': caption})

    h1 = 'Приложение Ж. Сборка ' + r.get('build', reg['versions']['patch']) + ': реестр рисков 2.0 (приоритет 8) (Ж.1–Ж.7)'
    B.append({'kind': 'h1', 'text': h1})

    h2('Ж.1. Шестнадцать строк: источник, методика, порог, замерщик')
    p('Таблица 21 была реестром владельцев и триггеров, но не говорила, откуда берётся число, как оно считается и '
      'кто отвечает за замер. Реестр 2.0 добавляет к каждой из 16 строк четыре колонки: источник данных, методика '
      'замера, порог и ответственный замерщик. Порог — не декларация, а правило остановки/пересмотра; замерщик — '
      'институт, существующий в момент замера (см. Ж.2).')
    rows = [['Риск', 'Источник', 'Методика', 'Порог', 'Замерщик']]
    for x in r['risks']:
        rows.append([x['id'] + '. ' + x['title'], x['source'], x['method'], x['threshold'], x['measurer']])
    table(rows, 'Таблица Ж.1 (T-RISK2). Реестр рисков 2.0: источник, методика, порог, замерщик (16 строк).')

    h2('Ж.2. Владельцы, существующие в момент срабатывания')
    p('Риск фазы I не может иметь владельцем институт, который появляется в фазе II. Для каждого института, '
      'создаваемого позже, назначен interim-владелец и дата создания; до этой даты действует interim. Ассамблея '
      'появляется в фазе II, поэтому риск захвата реформ в фазе I держит Антикоррупционная служба, а не ассамблея.')
    rows = [['Институт', 'Дата создания', 'Interim-владелец до создания']]
    for x in r['owners']['created']:
        rows.append([x['institution'], x['date'], x['interim']])
    table(rows, 'Таблица Ж.2 (T-OWNERS). Институты, создаваемые после Д0, и их interim-владельцы.')
    rows = [['Риск', 'Владелец сейчас', 'Создаётся позже', 'Interim']]
    for x in r['risks']:
        rows.append([x['id'], x['owner_now'], x['owner_created'], x['owner_interim']])
    table(rows, 'Таблица Ж.3 (T-OWNERMAP). Владелец риска сейчас, создаваемый институт и interim.')

    h2('Ж.3. «Устойчивая мобилизация два квартала» без опросов')
    mob = r['mobilization']
    p('Опросы исключены как триггер: они медленны, дороги и сами становятся объектом манипуляции. Вместо них — '
      'композитный индекс по открытым и административным данным: ' + '; '.join(mob['components']) + '. Индекс '
      'стандартизуется (z-score), порог — ' + fmt(mob['sigma']) + 'σ два квартала подряд; для R-08 он действует '
      'только вместе с верифицированным дефицитом ёмкости (conjunction). Порог — не опрос, а наблюдаемое поведение.')
    rows = [['Компонент', 'Тип данных']]
    for c in mob['components']:
        rows.append([c, 'открытые/административные'])
    rows.append(['Порог', fmt(mob['sigma']) + 'σ; ' + fmt(mob['quarters']) + ' кв.; опросы исключены'])
    rows.append(['Ядро кворума', fmt(mob['core_quorum_mln']) + ' млн'])
    table(rows, 'Таблица Ж.4 (T-MOBIL). Композитный индекс мобилизации без опросов.')

    h2('Ж.4. Kill-criteria ядра — конституционные нормы с судебным принуждением')
    con = r['constitution']
    p('Декларация не связывает суверенный парламент. Kill-criteria ядра оформляются как конституционные нормы '
      'прямого действия с судебным принуждением: ' + con['court'] + '. Норма не может быть изменена обычным '
      'законом; иск любого гражданина останавливает акт до решения суда.')
    rows = [['№', 'Норма ядра', 'Статья пакета']]
    for n in con['norms']:
        rows.append([str(n['n']), n['name'], n['article']])
    table(rows, 'Таблица Ж.5 (T-CONSTKILL). Конституционные kill-criteria ядра и судебное принуждение.')

    h2('Ж.5. Ветка «жёсткая реставрация»: триггеры, владелец, место в таблице 21')
    hr = r['hard_restoration']
    p('Ветка «жёсткая реставрация» вводится в таблицу 21 как R-17 и R-18. Триггеры: преследование кадров реформ '
      '(' + '–'.join(fmt(x) for x in hr['triggers'][0]['threshold_cases']) + ' уголовных дел) и демонтаж институтов '
      'ядра (≥' + fmt(hr['triggers'][1]['threshold_institutions']) + ' институтов). Владелец — ' + hr['owner'] + '.')
    rows = [['Код', 'Событие', 'Порог', 'Владелец', 'Действие']]
    rows.append(['R-17', 'Преследование кадров реформ',
                 '–'.join(fmt(x) for x in hr['triggers'][0]['threshold_cases']) + ' дел',
                 hr['owner'], 'активация эскроу и убежищного трека'])
    rows.append(['R-18', 'Демонтаж институтов ядра',
                 '≥' + fmt(hr['triggers'][1]['threshold_institutions']), hr['owner'],
                 'включение ветки реставрации; заморозка реформ'])
    table(rows, 'Таблица Ж.6 (T-HARDREST). Жёсткая реставрация: R-17 и R-18 в таблице 21.')

    h2('Ж.6. Полная матрица «6 предпосылок → пакеты» (64 строки)')
    p('Одна произвольная комбинация «3 из 6» заменена полной матрицей: 6 предпосылок → ' + str(len(r['matrix'])) +
      ' состояний, для каждого — пакет. Правило машинно-проверяемо: 6 из 6 → C; ≥4 при внешнем гаранте и лояльности '
      'силовиков → B; ≥3 → A; ≤1 или без гаранта и силовиков → D0; иначе A. Предпосылки: ' +
      '; '.join(r['preconditions']) + '.')
    rows = [['Маска', 'Число', 'Пакет']]
    for x in r['matrix']:
        rows.append(['·'.join(str(b) for b in x['bits']), str(x['count']), x['package']])
    table(rows, 'Таблица Ж.7 (T-MATRIX). Полная матрица 64 состояний: маска предпосылок → пакет.')

    h2('Ж.7. Базовые частоты, растяжение календаря, симметрия триггеров, эскроу')
    p('Ранжирование веток по историческим базовым частотам (выборка транзитов, оценка сборки): ' +
      '; '.join(f"{x['rank']}. {x['branch']} — {fmt(x['rate'])}" for x in r['base_rates']) + '. '
      'Растяжение календаря не константа «на треть», а функция числа недостающих предпосылок: каждая добавляет ' +
      fmt(reg['risk2']['stretch']['missing_cost_years']) + ' года; при 4 недостающих — ' +
      fmt(r['stretch'][4]['years']) + ' лет (' + fmt(r['stretch'][4]['pct']) + '%), то есть искомое «на треть».')
    rows = [['Ранг', 'Ветка', 'Базовая частота']]
    for x in r['base_rates']:
        rows.append([str(x['rank']), x['branch'], fmt(x['rate'])])
    table(rows, 'Таблица Ж.8 (T-BASERATE). Ранжирование веток по базовым частотам.')
    rows = [['Недостающих предпосылок', 'Лет', '% горизонта']]
    for x in r['stretch']:
        rows.append([str(x['missing']), fmt(x['years']), fmt(x['pct'])])
    table(rows, 'Таблица Ж.9 (T-STRETCH). Растяжение календаря из модели: 2 года на недостающую предпосылку.')
    sym = r['symmetry']
    p('Симметрия триггеров календаря: пересмотр фазы возможен только при одновременном падении поддержки ниже ' +
      fmt(sym['support_threshold'] * 100) + '% ' + fmt(sym['quarters']) + ' квартала И утрате парламентского '
      'большинства. Защита от heckler veto применяется и к квотам, и к фазам: меньшинство не блокирует фазу. '
      'Порог поддержки калиброван на ' + fmt(sym['support_threshold'] * 100) + '%.')
    esc = r['escrow']
    p('Эскроу удержания кадров — конструкция, а не строка риска: зарплата семьи ' +
      '–'.join(fmt(x) for x in esc['family']) + ' человека по ' + '–'.join(fmt(x) for x in esc['monthly_usd']) +
      ' долл./мес ' + fmt(esc['months']) + ' месяцев для ' + '–'.join(fmt(x) for x in esc['cadres']) +
      ' кадров; стоимость ' + '–'.join(fmt(x) for x in esc['cost_mln']) + ' млн; убежищный трек для ' +
      '–'.join(fmt(x) for x in esc['asylum_persons']) + ' человек по триггеру реставрации.')
    rows = [['Параметр', 'Значение'],
            ['Кадры', '–'.join(fmt(x) for x in esc['cadres'])],
            ['Семья', '–'.join(fmt(x) for x in esc['family']) + ' чел.'],
            ['Выплата', '–'.join(fmt(x) for x in esc['monthly_usd']) + ' долл./мес × ' + fmt(esc['months']) + ' мес'],
            ['Стоимость', '–'.join(fmt(x) for x in esc['cost_mln']) + ' млн'],
            ['Убежищный трек', '–'.join(fmt(x) for x in esc['asylum_persons']) + ' чел.']]
    table(rows, 'Таблица Ж.10 (T-ESCROW). Эскроу удержания кадров: параметры и стоимость.')

    T = {
        'risk2_note': ('Реестр рисков 2.0 — Приложение Ж: 16 строк с источником/методикой/порогом/замерщиком; '
                       'владельцы и interim; мобилизация без опросов; конституционные kill-criteria; '
                       'жёсткая реставрация R-17/R-18; матрица 64; базовые частоты; растяжение; эскроу.'),
    }
    out = {'build': r.get('build', reg['versions']['patch']), 'blocks': B, 'texts': T}
    with io.open(os.path.join(HERE, 'out', 'risk2.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('risk2 blocks', len(B), 'tables', sum(1 for b in B if b['kind'] == 'table'), 'texts', len(T))


if __name__ == '__main__':
    main()
