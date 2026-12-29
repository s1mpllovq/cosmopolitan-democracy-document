# repo4 — репозиторий сборки 4.0-пр-ред.4 отчёта «Открытое правительство и космополитическая демократия»

Сборка: 22.11.2026 = 21.11.2026 + патчи 3.0–3.26 + 4.0-пр + 4.0-пр-ред.2 + 4.0-пр-ред.3 + 4.0-пр-ред.4 (23.12.2026).
Закрывает приоритеты 1–6 сборки 4.0, находки аудита кода 4.0-пр, Приоритет 5 (модуль первых 72 часов) и Приоритет 6 (методологические ворота модели, Приложение Д).

## Состав

| Файл | Назначение |
|---|---|
| `registry.yaml` | Единственный источник констант и действующих чисел (JSON-подмножество YAML 1.2; читается `json.loads`). Правило 1.80: число вне реестра — ошибка сборки. Секция `module72` — константы А.1.1–А.1.5. |
| `defects.yaml` | Реестр дефектов (D-xxx/P-xxx): статус, владелец, доказательство закрытия, приоритет. А.6 генерируется из него (`gen_a6.py`). |
| `model.py` | Модель: МД (3 винтажа), база C, каскад 3.16 с пенсионной дельтой, прогон 1.24b, пенсии, LVT. Пишет `out/model.json` (UTF-8, LF). |
| `gen_module72.py` | Генератор модуля первых 72 часов (А.1.1–А.1.5, таблицы 30.1–30.6) из `registry.module72` → `out/module72.json`. |
| `gen_gates.py` | Генератор Приложения Д «Методологические ворота модели» (Д.1–Д.9, таблицы Д.1–Д.11) из `out/model.json` → `out/gates.json`. |
| `hash_content.py` | `content_sha256` и 12-hex отпечаток; пишет `out/build.json`; `--write` обновляет `registry.versions.fingerprint_4_0`. |
| `validate.py` | CI-ворота: токен-гейт правила 1.80 (включая `out/module72.json`), тождества, футеры/отпечаток, Т11, А.6 из yaml, manifest/signature, отсутствие `privkey.pem` в files. Exit 0 — чисто. |
| `generate.py` | Генератор Приложения Г и сгенерированных текстов тела → `out/appendix_g.json`. |
| `gen_a6.py` | Генератор абзацев А.6 из `defects.yaml` → `out/a6.json`. |
| `make_manifest.py` | SHA-256 файлов + подпись ed25519; `--check` — проверка; `--key`/`OPEN_GOV_PRIVKEY` — путь к приватному ключу вне repo4. |
| `manifest.json` | Манифест сборки (files, content_sha256, signature, pubkey_fp, private_key_policy, url: pending). |
| `pubkey.pem` / `pubkey_fp.txt` | Публичный ключ ed25519 и его отпечаток. Приватный ключ в repo4 не хранится. |
| `adversarial.md` | Bug bounty на невоспроизводимые тождества (В.12) + три tabletop-сценария Дня Ноль. |
| `out/` | `model.json` (включая `gates`), `module72.json`, `gates.json`, `appendix_g.json`, `a6.json`, `build.json`, `report.json`. |

## Запуск (порядок)

```bash
zcode-python model.py                 # out/model.json (LF)
zcode-python gen_module72.py          # out/module72.json (LF)
zcode-python gen_gates.py             # out/gates.json (LF)
zcode-python hash_content.py --write  # out/build.json + registry fingerprint
zcode-python generate.py              # out/appendix_g.json
zcode-python gen_a6.py                # out/a6.json
zcode-python validate.py              # тождества (без doc)
# сборка документа: work/edit43.py out326/document_v6.xml out326/document_v7.xml + упаковка docx
zcode-python make_manifest.py --doc <финальный.docx> --key <вне-repo4-privkey.pem>
zcode-python validate.py --doc <финальный.docx> --json out/report.json
zcode-python make_manifest.py --check --doc <финальный.docx>
```

## Конвенции

- **LF**: все JSON-выходы и реестры пишутся с `newline='\n'`; хеши считаются по LF-нормализованным байтам.
- **content_sha256** = `SHA-256( canonical_json(registry.yaml с fingerprint_4_0="PENDING") + b"\n" + defects.yaml(LF) + b"\n" + out/model.json(LF) )`, где `canonical_json = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8')`.
- **Отпечаток** = `4.0-<h[0:4]>-<h[4:8]>-<h[8:12]>` (ровно 12 hex); ставится на титул, в каждый колонтитул (порог ≥260 вхождений) и в А.6.
- **pubkey_fp** = `SHA-256(DER SubjectPublicKeyInfo)[:16]` (сейчас `e152dec0cf86addc`; прежний `698f95e6fa27b8f9` отозван).
- **Подпись** — ed25519 над `json.dumps(files, sort_keys=True, ensure_ascii=False).encode('utf-8')`; `files` — словарь SHA-256 файлов (включая `document.docx`), **без приватного ключа**.
- **Приватный ключ**: `privkey.pem` никогда не распространяется; он хранится вне `repo4` (по умолчанию `../keys/open-government-ed25519.pem`), отсутствует в `manifest.files`, `repo4.zip`, `repo4.bundle` и git-истории.
- **Токен-гейт 1.80**: все числовые токены `out/appendix_g.json`, `out/module72.json` и `out/gates.json` (блоки и `texts`) обязаны быть среди значений `model.json`/`registry.yaml` (форматы 0–3 знака, запятая/точка); ссылки (3.15/1.144, Г.4.3), даты, SHA-256/ed25519/UTF-8 и 4-значные годы пропускаются. Гейт покрывает сгенерированный слой 4.0-пр-ред.4; полный охват тела — D-4.0-реестр (partial, диагностика `body_token_coverage_diag`).

## Проверка подписи (в том числе без URL)

Пока URL репозитория pending (D-4.0-URL), третья сторона проверяет подпись пересылкой файлов: `manifest.json`, `pubkey.pem`, `document.docx` и файлов репозитория (или `repo4.zip`). Порядок:

1. Проверить SHA-256 каждого файла из `manifest.files` (LF-нормализация) и `document.docx`.
2. Проверить подпись:

```python
from cryptography.hazmat.primitives import serialization
import json, base64
m = json.load(open('manifest.json', encoding='utf-8'))
pub = serialization.load_pem_public_key(open('pubkey.pem', 'rb').read())
payload = json.dumps(m['files'], sort_keys=True, ensure_ascii=False).encode('utf-8')
pub.verify(base64.b64decode(m['signature']), payload)
print('OK', m['fingerprint'], m['content_sha256'], m['pubkey_fp'])
```

3. Убедиться, что `pubkey_fp` совпадает с `SHA-256(DER SubjectPublicKeyInfo)[:16]` и что `privkey.pem` отсутствует в `manifest.files` и в архиве.

## Открытые позиции

Приоритеты 7–9 (фонд и лестница, реестр рисков 2.0, двухпродуктовый релиз), D-4.0-реестр (partial:
полный охват тела 1.80), D-4.0-бюджет124b (open: полная пересборка бюджета ветки 1.24b), D-4.0-URL
(open: внешний хостинг) — см. `defects.yaml` и Приложение Г.5 документа. Приоритет 5 (модуль первых
72 часов) закрыт в 4.0-пр-ред.3 (А.1.1–А.1.5); Приоритет 6 (методологические ворота модели) закрыт
в 4.0-пр-ред.4 (Приложение Д, Д.1–Д.9).

## 4.0-пр-ред.5 (25.12.2026) — Приоритет 7 «Фонд и лестница»

- Новый слой: `registry.fund7` → `model.py:fund7()` → `out/model.json.fund7` → `gen_fund.py` → `out/fund7.json` → **Приложение Е (Е.1–Е.9, таблицы Е.1–Е.11)**.
- Приоритет 7: капитализированный гейт лестницы (стоимость/0,03, 5 лет верифицированного потока + постоянный источник; пенсии/кэш — 100% + стресс-буфер; автоматическая приостановка), график c_t от фактического капитала года t (41,3–55,8 → 58,8–71,1), когортная таблица и единые знаменатели, инвестмандат/кастодиан/sequence-of-returns/совместный стресс/внутренние ≥ трети против потолка 15% на юрисдикцию/база 1–2%, референдумный замок/реестр именных долей/sunset-конверсия, «транш доверия» как защищённая строка сметы, ветка (погашение именных долей, чистая позиция, in-kind, «25 лет нуля»), waterfall трёх ролей резервного адреса, compute-levy.
- Исправления поставки ред.4: `update_registry_red4.py` дополнен ключами `inherited_nom`, `ladder_denom_final`, `decline_factor`, `growth_factor` (копия — `migrations/`); Д.1 квалифицирован (год 8 — не пробит при d=4%, при d=2% верхний угол S2 25,5% — пробой +0,5 п.п.); формула S2 согласована с кодом.
- Полный комплект: `manifest.json`, `validate.py` (67 проверок), `out/model.json`, `out/gates.json`, `out/fund7.json`, `out/report.json` — в `repo4.zip`; `gen_gates.py` и `gen_fund.py` читают `registry.yaml` из корня repo4.
- `conventions.md` — служебная память автора, в репозиторий и архив не входит.

## Проверка

```
cd repo4
zcode-python model.py > /dev/null
zcode-python gen_gates.py
zcode-python gen_fund.py
zcode-python hash_content.py --write
zcode-python generate.py
zcode-python gen_a6.py
zcode-python validate.py --doc <docx> --json out/report.json
zcode-python make_manifest.py --check --doc <docx>
```

## 4.0-пр-ред.6 (25.12.2026) — Приоритеты 8–9, три правки Е, URL

- `registry.fund7` исправлен: Е.5 — убыль 0,40 на обоих углах, приток 0,25–0,40, нетто −0,15/0; Е.6 — центры 50/25/20/5 объявлены целевыми весами; `fund7_note` вставлена в §8.11 у T-FUND25.
- URL репозитория: `registry.versions.repo_url` = https://drive.google.com/file/d/1DUUHs0YpC6JpZI99hbn0mbH88_oxmAfI/view (Google Drive mirror repo4.zip); D-4.0-URL закрыт.
- Приоритет 8: `registry.risk2` → `model.py:risk2()` → `out/risk2.json` → `gen_risk2.py` → **Приложение Ж (Ж.1–Ж.7, таблицы Ж.1–Ж.10)**: 16 строк с источником/методикой/порогом/замерщиком, владельцы и interim, мобилизация без опросов, конституционные kill-criteria, R-17/R-18, матрица 64, базовые частоты, растяжение, симметрия, эскроу.
- Приоритет 9: `registry.release` → `model.py:release()` → `out/release.json` → `gen_release.py` → **Приложение З (З.1–З.4)**; отдельные продукты: `out326/Документ_решения_v9_4.0пр-ред6.docx`, `out326/Техприложение_v9_4.0пр-ред6.docx`, `out/vintages.json` (`make_products.py`).
- Ворота: `validate.py` 77 проверок, включая `risk2_gate`, `risk2_sections`, `release_gate`, `release_sections`, `url_recorded`, `e5_e6_fixed`, `decision_token_gate`.


## 4.0-пр-ред.9 (28.12.2026) — кворум, темы, токен-гейт тела, полная 1.24b, легаси partial, релиз

- Кворум ядра: `registry.population.core_quorum = 28,1` (0,25×112,3), `fund7.lock.quorum` 28,1/25% с пометкой «строже конституционного» (участие 40%), `risk2.mobilization.core_quorum_mln = 28,1`; 37,1 — историч.
- `validate.py --theme print|dark`: `theme_black_bg`/`toc_blue` только для dark; для print — `theme_white_bg`, `theme_dark_text`, `toc_blue_print`, `theme_consistency`; манифест подписывает `document.docx` + `document_print.docx` + `decision/tech` в обеих темах (`manifest_both_themes`).
- D-4.0-реестр закрыт: `body_token_gate` — все числовые токены тела (21 129, без строк оглавления) сверяются с реестром/моделью; исторические литералы глав 1–17 — `registry.body_legacy` (1868, миграция `migrations/add_body_legacy.py`); добавлены `core_quorum_body_registry`, `fund_lock_quorum`, `quorum_identity`, `theme_consistency`, `table_contrast`, `release_no_not_release`, `status_not_bigger_than_summary`.
- D-4.0-бюджет124b закрыт: `model.py:run_124b` — полная годовая рекурсия долга `D_t = D_{t-1}·(1+r_eff) + primary_t` (оборона 7,98% ВВП, ставка 7–8%, рента 0,6–0,7R с корреляцией курс/ставка, pariah-рефинансирование, консолидированный базовый бюджет под санкциями); год 8 44,3–54,9%, год 25 134,9–205,3%; вердикт и MVP — от прогона; метод и пределы — Г.2; `branch_124b_full`, `branch_124b_breach`.
- Легаси partial закрыты: D-1.7 (одна цена пенсий 55,4 из микросимуляции; 77 снят как цена; смета IV −66,6…−84,6), D-1.13 (полная нетто-модель населения: приток − убыль − эмиграция, Е.3), D-1.26 (10-летний график репараций по годам, in-kind с года 1 в кассе), D-1.62 (compute-levy с квантовой долей в смете с года 1).
- Визуальный проход: рисунки 1–8 в обеих темах (`make_figures.py dark|light` → `figures_dark/`, `figures_print/`), исправлены перекрытия (рис. 2, 5, 6), контраст шапок таблиц (белое на белом снято в print), `table_contrast`.
- Ворота З.3 пройдены: validate.py `--theme dark` exit 0 (103 проверки), `--theme print` exit 0 (104), подпись ed25519 валидна, статус-блок 1413 симв. < резюме А+Б 2737; продукты v12 (`Документ_решения_v12_4.0пр-ред9`, `Техприложение_v12_4.0пр-ред9` + print) и архив винтажей (10); статус: release.
- Отпечаток 4.0-74e8-9642-145f; content_sha256 74e89642145f40b8c32127a5d471a8c654c20fdad83d9322ee680327dbeff589.


## 4.0-пр-ред.10 (28.12.2026) — граница верификации, кворум в «Документе решения», стиль Think Tank

- **Граница верификации** раскрыта в теле: Г.5 (абзац «Граница верификации») и З.3 (абзац + строка таблицы З.3): токен-гейт 1.80 на всё тело подтверждает происхождение каждого числового токена от реестра/модели (неизвестных 0), но 1868 исторических литералов глав 1–17 (`registry.body_legacy`) приняты как исторический слой сборок 3.x без пономеральной смысловой сверки; они не действующие числа. `validate.py:verification_boundary_body`.
- **«Документ решения»**: раздел 4 Kill-criteria дополнен строкой и абзацем «Кворум ядра» — 25% = 28,1 млн (0,25×112,3; 33% = 37,1 млн — историч.); изменение норм ядра и урезание защищённых контуров — только конституционным кворумом. `validate.py:decision_quorum`.
- **Стиль Think Tank**: «Документ решения» — один файл `decision.docx` (и `out326/Документ_решения_v12_4.0пр-ред10_Think_Tank.docx`), белый фон, тёмный текст, основной цвет `#4bc8dc` (шапки таблиц, линии, акценты; шрифт Arial); `decision_print.docx` и прежние цветные версии удалены. `validate.py:decision_think_tank`, `decision_single_version`, `manifest_both_themes` (без `decision_print.docx`).
- Техприложение — по-прежнему в двух темах (`tech_appendix.docx`, `tech_appendix_print.docx`); основной документ — `document.docx` + `document_print.docx`.
- Закрыты D-4.0-граница, D-4.0-кворум-решение, D-4.0-ThinkTank; defects.yaml: 65 closed / 0 partial / 0 open.
- Отпечаток 4.0-2e68-191a-b858; content_sha256 2e68191ab8587a1d56c62104ae1d263e9cb46571757b0b74664a7f108b38d93b; validate: dark 107/0, print 108/0.
