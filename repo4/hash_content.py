# -*- coding: utf-8 -*-
"""hash_content.py — детерминированный SHA-256 контента сборки и 12-hex отпечаток.

Конвенция (объявлена в А.6/Г.1):
  content_sha256 = SHA-256( canonical_json(registry.yaml с fingerprint_4_0="PENDING")
                            + b"\n" + defects.yaml (LF) + b"\n" + out/model.json (LF) )
  canonical_json = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8')
  LF-нормализация: все входные файлы читаются как bytes, CRLF -> LF.
Отпечаток: '4.0-' + h[0:4] + '-' + h[4:8] + '-' + h[8:12] (ровно 12 hex).
Пишет out/build.json.  --write обновляет registry.versions.fingerprint_4_0.
"""
import hashlib
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def lf_bytes(path):
    b = open(path, 'rb').read()
    return b.replace(b'\r\n', b'\n')


def compute():
    reg = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    reg['versions']['fingerprint_4_0'] = 'PENDING'
    canon = json.dumps(reg, sort_keys=True, ensure_ascii=False).encode('utf-8')
    defects = lf_bytes(os.path.join(HERE, 'defects.yaml'))
    model = lf_bytes(os.path.join(HERE, 'out', 'model.json'))
    h = hashlib.sha256(canon + b'\n' + defects + b'\n' + model).hexdigest()
    fp = '4.0-' + h[:4] + '-' + h[4:8] + '-' + h[8:12]
    return h, fp


def write_build(h, fp):
    b = {
        'content_sha256': h,
        'fingerprint_4_0': fp,
        'convention': 'sha256(canonical_json(registry.yaml with fingerprint_4_0=PENDING) + LF + defects.yaml(LF) + LF + out/model.json(LF))',
        'fingerprint_rule': "4.0-<h[0:4]>-<h[4:8]>-<h[8:12]> (12 hex = 48 bit)",
        'inputs': ['registry.yaml', 'defects.yaml', 'out/model.json'],
        'note': 'out/model.json должен быть перегенерирован model.py (LF) до запуска hash_content.py',
    }
    with io.open(os.path.join(HERE, 'out', 'build.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(b, f, ensure_ascii=False, indent=1)


if __name__ == '__main__':
    h, fp = compute()
    write_build(h, fp)
    print('content_sha256', h)
    print('fingerprint', fp)
    if '--write' in sys.argv:
        p = os.path.join(HERE, 'registry.yaml')
        reg = json.load(open(p, encoding='utf-8'))
        reg['versions']['fingerprint_4_0'] = fp
        with io.open(p, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(reg, f, ensure_ascii=False, indent=1)
        print('registry updated (LF)')
