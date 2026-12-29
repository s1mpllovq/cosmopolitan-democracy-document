# -*- coding: utf-8 -*-
"""restyle_figures.py — тёмная тема для рисунков 1–6, 8 и перерисовка рис. 7."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC = 'docx326/word/media'
OUT = 'figures_dark'
BG = (11, 13, 16)
SURF = (20, 24, 31)
SURF2 = (26, 32, 41)
TEXT = (232, 236, 242)
MUTED = (154, 166, 181)
ACCENT = (77, 163, 255)
ACCENT2 = (41, 110, 180)
WARN = (255, 170, 80)
CRIT = (255, 107, 107)
BORDER = (42, 52, 66)


def restyle(im):
    from PIL import ImageFilter
    a = np.asarray(im.convert('RGB')).astype(np.float32) / 255.0
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    L = 0.2126 * r + 0.7152 * g + 0.0722 * b
    mx = np.max(a, axis=2); mn = np.min(a, axis=2)
    sat = (mx - mn) / (mx + 1e-6)
    white = (L > 0.93)
    wim = Image.fromarray((white * 255).astype(np.uint8), 'L')
    core = wim.filter(ImageFilter.MinFilter(9))
    bgm = core.filter(ImageFilter.MaxFilter(9))
    bgmask = np.asarray(bgm) > 128
    warm = (r > b + 0.04) & (sat > 0.08) & (~bgmask)
    card = (L > 0.72) & (L <= 0.93) & (~warm) & (~bgmask)
    out = np.zeros_like(a)
    # текст: тёмные пиксели -> светлые
    txt_k = np.clip((0.62 - L) / 0.62, 0, 1) ** 0.75
    for c in range(3):
        out[..., c] = (MUTED[c] / 255.0) * (1 - txt_k) + (TEXT[c] / 255.0) * txt_k
    # поверхности
    for c in range(3):
        out[..., c] = np.where(card, SURF[c] / 255.0, out[..., c])
        out[..., c] = np.where(bgmask, BG[c] / 255.0, out[..., c])
    # тёплые акценты -> голубой
    for c, tgt in enumerate(ACCENT):
        out[..., c] = np.where(warm, (ACCENT2[c] + (tgt - ACCENT2[c]) * np.clip(L * 1.15, 0, 1)) / 255.0, out[..., c])
    # светлые тонкие штрихи (белый текст на плашках) -> белый
    for c in range(3):
        out[..., c] = np.where(white & (~bgmask), TEXT[c] / 255.0, out[..., c])
    return Image.fromarray(np.clip(out * 255, 0, 255).astype(np.uint8))


def font(size, bold=False):
    p = 'C:/Windows/Fonts/arialbd.ttf' if bold else 'C:/Windows/Fonts/arial.ttf'
    return ImageFont.truetype(p, size)


def rounded(draw, box, fill, outline=None, radius=18, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def fig7():
    W, H = 1800, 1500
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    # Левая панель: матрица
    px0, py0, px1, py1 = 70, 120, 1030, 1330
    rounded(d, (px0, py0, px1, py1), SURF, BORDER, 24, 2)
    # зоны
    midx = px0 + int((px1 - px0) * 0.36)
    midy = py0 + int((py1 - py0) * 0.52)
    d.rectangle((midx, py0 + 2, px1 - 2, midy), fill=(16, 22, 30))
    d.rectangle((midx, midy, px1 - 2, py1 - 2), fill=(24, 18, 22))
    d.line((midx, py0 + 2, midx, py1 - 2), fill=BORDER, width=2)
    d.line((px0 + 2, midy, px1 - 2, midy), fill=BORDER, width=2)
    d.text((px0 + 26, py0 + 22), 'Зона контроля', font=font(26, True), fill=ACCENT)
    d.text((midx + 24, py0 + 22), 'Внимание', font=font(26, True), fill=WARN)
    d.text((px0 + 26, py1 - 58), 'Мониторинг', font=font(26, True), fill=MUTED)
    d.text((midx + 24, py1 - 58), 'Критическая зона', font=font(26, True), fill=CRIT)
    # оси
    d.text((px0, py1 + 24), 'Низкое влияние', font=font(24), fill=MUTED)
    d.text((px1 - 210, py1 + 24), 'Влияние →', font=font(24), fill=TEXT)
    d.text((px0 + 12, py0 - 46), 'Вероятность: низкая → высокая', font=font(24), fill=TEXT)
    # 22 риска: (номер, x 0..1, y 0..1, зона)
    pts = [
        (1, .58, .88, 'w'), (2, .62, .78, 'c'), (3, .38, .88, 'w'), (4, .22, .85, 'g'),
        (5, .20, .62, 'g'), (6, .65, .45, 'w'), (7, .42, .32, 'c'), (8, .25, .22, 'g'),
        (9, .78, .48, 'c'), (10, .42, .18, 'c'), (11, .50, .42, 'w'), (12, .55, .72, 'c'),
        (13, .57, .52, 'c'), (14, .63, .85, 'c'), (15, .42, .65, 'w'), (16, .65, .38, 'c'),
        (17, .58, .28, 'c'), (18, .58, .62, 'c'), (19, .38, .75, 'w'), (20, .67, .68, 'c'),
        (21, .74, .80, 'c'), (22, .76, .62, 'c'),
    ]
    col = {'g': (44, 120, 190), 'w': (58, 140, 215), 'c': (200, 70, 80)}
    for num, x, y, z in pts:
        cx = px0 + 40 + int(x * (px1 - px0 - 90))
        cy = py1 - 40 - int(y * (py1 - py0 - 110))
        r = 30
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=col[z], outline=TEXT, width=2)
        t = str(num)
        bb = d.textbbox((0, 0), t, font=font(26, True))
        d.text((cx - (bb[2] - bb[0]) / 2, cy - (bb[3] - bb[1]) / 2 - 2), t, font=font(26, True), fill=(255, 255, 255))
    # Правая панель: реестр 22 строк
    rx0, ry0 = 1080, 120
    d.text((rx0, 60), 'РЕЕСТР РИСКОВ (22 СТРОКИ)', font=font(30, True), fill=TEXT)
    risks = [
        ('Реванш старых элит', 'политическая и силовая контрмобилизация'),
        ('Захват реформ новой бюрократией', 'перехват институтов «своими людьми»'),
        ('Кибератаки на цифровую инфраструктуру', 'саботаж открытых платформ извне'),
        ('Утечка мозгов на старте', 'отток специалистов до появления результатов'),
        ('Цифровое неравенство регионов', 'разрыв услуг между центром и территориями'),
        ('Региональный сепаратизм', 'использование федерализации для распада'),
        ('Популистский откат', 'выборы выигрывает противник реформ'),
        ('Перегрузка повестки', 'попытка провести всё сразу и провал всего'),
        ('Прямая военная конфронтация', 'эскалация у границ; разрыв треков'),
        ('Раскол реформенной коалиции', 'выход фракций; конкуренция за «своих» министров'),
        ('Мобилизация посредников земельной реформы', 'риелторы, застройщики, ипотечные банки'),
        ('Давление Китая и дестабилизация ЦА', 'блокировка транзита, прокси-давление'),
        ('Мятеж или саботаж силового аппарата', 'саботаж «technical issues» и реванш аппарата'),
        ('Структурное падение ренты', 'энергопереход сжимает базу фонда'),
        ('Отторжение соседей', 'страх неоимпериализма; лестница пустует'),
        ('Хаос Дня Ноль', 'борьба за инфраструктуру принуждения в первые недели'),
        ('Экономическая забастовка олигархов', 'конгломераты саботируют реформы и скупают медиа'),
        ('Ветеранский популистский реванш', 'братства с травмой войны как таран реванша'),
        ('Конфессиональная мобилизация', 'объявление реформ «сатанинским глобализмом»'),
        ('Крах легитимности амнистии', 'тяжкий состав, спрятанный в «экономическом» деле'),
        ('Блокада замороженных активов', '~300 млрд резервов ЦБ и долги старого режима — тест на сделку'),
        ('Когнитивная сингулярность', 'автономные ИИ-агенты вытесняют когнитивный труд'),
    ]
    y = ry0
    for i, (t1, t2) in enumerate(risks, 1):
        h = 56
        rounded(d, (rx0, y, W - 60, y + h), SURF, BORDER, 12, 1)
        d.ellipse((rx0 + 12, y + 14, rx0 + 40, y + 42), fill=(60, 70, 86), outline=BORDER, width=1)
        d.text((rx0 + 26, y + 27), str(i), font=font(18, True), fill=TEXT, anchor='mm')
        d.text((rx0 + 52, y + 8), t1, font=font(18, True), fill=TEXT)
        d.text((rx0 + 52, y + 30), t2, font=font(13), fill=MUTED)
        y += h + 5
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    for n in (1, 2, 3, 4, 5, 6, 8):
        im = Image.open(os.path.join(SRC, f'image{n}.png'))
        out = restyle(im)
        out.save(os.path.join(OUT, f'image{n}.png'), optimize=True)
        print('restyled', n, out.size)
    f7 = fig7()
    f7.save(os.path.join(OUT, 'image7.png'), optimize=True)
    print('fig7 redrawn', f7.size)


if __name__ == '__main__':
    main()
