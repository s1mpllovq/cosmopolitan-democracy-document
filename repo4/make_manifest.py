# -*- coding: utf-8 -*-
"""make_manifest.py — пересборка и проверка manifest.json (SHA-256 файлов + подпись ed25519).

Режимы:
  zcode-python make_manifest.py [--key path]   # пересобрать manifest.json и подписать
  zcode-python make_manifest.py --check        # проверить: файлы существуют, хеши совпадают,
                                               # content_sha256 пересчитан, подпись валидна,
                                               # privkey.pem отсутствует в files
--doc path.docx — включить финальный документ как document.docx (иначе берётся копия по умолчанию).
Приватный ключ НЕ входит в repo4, manifest.files, repo4.zip и repo4.bundle; путь задаётся
--key или переменной OPEN_GOV_PRIVKEY (по умолчанию ../keys/open-government-ed25519.pem).
"""
import argparse
import base64
import hashlib
import json
import os
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DOC = os.path.join(HERE, '..', 'out326',
                           'Открытое_правительство_сборка_22.11.2026_патч_3.26_исправлено_v11_4.0пр-ред8.docx')
DEFAULT_KEY = os.path.join(HERE, '..', 'keys', 'open-government-ed25519.pem')
FILES = ['registry.yaml', 'defects.yaml', 'out/model.json', 'out/appendix_g.json', 'out/a6.json',
         'out/module72.json', 'out/gates.json', 'out/fund7.json', 'out/risk2.json', 'out/release.json', 'out/review.json', 'out/impl.json', 'out/decision.json', 'out/build.json', 'out/vintages.json', 'model.py', 'validate.py', 'generate.py',
         'gen_a6.py', 'gen_module72.py', 'gen_gates.py', 'gen_fund.py', 'gen_risk2.py', 'gen_release.py', 'gen_review.py', 'gen_impl.py', 'gen_decision.py', 'make_products.py', 'make_figures.py', 'restyle_docx.py', 'map_toc.py', 'map_products.py', 'hash_content.py', 'make_manifest.py',
         'adversarial.md', 'README.md', 'pubkey.pem', 'pubkey_fp.txt']


def sha(path):
    b = open(path, 'rb').read().replace(b'\r\n', b'\n')
    return hashlib.sha256(b).hexdigest()


def pubkey_fp(pem_bytes):
    pub = serialization.load_pem_public_key(pem_bytes)
    der = pub.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return hashlib.sha256(der).hexdigest()[:16]


def build_manifest(doc_path, key_path):
    files = {}
    for f in FILES:
        p = os.path.join(HERE, f)
        if not os.path.exists(p):
            raise SystemExit('missing file: ' + f)
        files[f] = sha(p)
    files['document.docx'] = sha(doc_path)
    # 4.0-пр-ред.10: документ — dark+print; техприложение — dark+print; «Документ решения» — один файл Think Tank
    for extra, rel in (('document_print.docx', 'document_print.docx'),
                       ('decision.docx', 'decision.docx'), ('tech_appendix.docx', 'tech_appendix.docx'),
                       ('tech_appendix_print.docx', 'tech_appendix_print.docx')):
        ep = os.path.join(HERE, rel)
        if not os.path.exists(ep):
            raise SystemExit('missing product: ' + rel)
        files[extra] = sha(ep)
    build = json.load(open(os.path.join(HERE, 'out', 'build.json'), encoding='utf-8'))
    reg = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    priv = serialization.load_pem_private_key(open(key_path, 'rb').read(), password=None)
    payload = json.dumps(files, sort_keys=True, ensure_ascii=False).encode('utf-8')
    sig = base64.b64encode(priv.sign(payload)).decode('ascii')
    pub_bytes = open(os.path.join(HERE, 'pubkey.pem'), 'rb').read()
    m = {
        'build': reg['versions']['patch'],
        'date': reg['versions']['date'],
        'fingerprint': build['fingerprint_4_0'],
        'content_sha256': build['content_sha256'],
        'content_sha256_convention': build['convention'],
        'files': files,
        'private_key_policy': ('privkey.pem не распространяется: отсутствует в files, repo4.zip, '
                               'repo4.bundle и git-истории; хранится вне repo4'),
        'signature_alg': 'ed25519',
        'signature': sig,
        'pubkey_fp': pubkey_fp(pub_bytes),
        'pubkey_fp_convention': 'sha256(DER SubjectPublicKeyInfo)[:16]',
        'url': reg['_meta'].get('url', ''),
        'note': ('files — SHA-256 каждого файла (LF-нормализация); подпись — над каноническим '
                 'JSON(files, sort_keys=True, ensure_ascii=False) в UTF-8; проверка — README.md. '
                 'content_sha256 — конвенция hash_content.py; отпечаток сборки — 12 hex '
                 '4.0-<h0:4>-<h4:8>-<h8:12>. URL репозитория pending; проверка подписи без URL — '
                 'пересылкой manifest.json, pubkey.pem, document.docx и файлов (README).'),
    }
    return m


def check(doc_path=None):
    errs = []
    mp = os.path.join(HERE, 'manifest.json')
    m = json.load(open(mp, encoding='utf-8'))
    # content hash
    import hash_content
    h, fp = hash_content.compute()
    if h != m.get('content_sha256'):
        errs.append(f"content_sha256 mismatch: manifest {m.get('content_sha256')} vs computed {h}")
    if fp != m.get('fingerprint'):
        errs.append(f"fingerprint mismatch: manifest {m.get('fingerprint')} vs computed {fp}")
    reg = json.load(open(os.path.join(HERE, 'registry.yaml'), encoding='utf-8'))
    if reg['versions'].get('fingerprint_4_0') != fp:
        errs.append(f"registry fingerprint_4_0 {reg['versions'].get('fingerprint_4_0')} vs computed {fp}")
    if reg['versions'].get('pubkey_fp') != m.get('pubkey_fp'):
        errs.append(f"registry pubkey_fp {reg['versions'].get('pubkey_fp')} vs manifest {m.get('pubkey_fp')}")
    if m.get('build') != reg['versions'].get('patch') or m.get('date') != reg['versions'].get('date'):
        errs.append('build/date mismatch registry')
    if 'privkey.pem' in m.get('files', {}):
        errs.append('privkey.pem must not be in manifest.files')
    build = json.load(open(os.path.join(HERE, 'out', 'build.json'), encoding='utf-8'))
    if build.get('content_sha256') != h:
        errs.append('out/build.json content_sha256 mismatch')
    # files
    for f, want in m['files'].items():
        p = doc_path if (f == 'document.docx' and doc_path) else os.path.join(HERE, f)
        if not os.path.exists(p):
            errs.append('missing ' + f)
            continue
        got = sha(p)
        if got != want:
            errs.append(f'hash mismatch {f}: {got[:16]} vs {want[:16]}')
    # signature
    try:
        pub = serialization.load_pem_public_key(open(os.path.join(HERE, 'pubkey.pem'), 'rb').read())
        payload = json.dumps(m['files'], sort_keys=True, ensure_ascii=False).encode('utf-8')
        pub.verify(base64.b64decode(m['signature']), payload)
    except Exception as e:  # noqa
        errs.append('signature invalid: ' + str(e))
    # pubkey fp
    if pubkey_fp(open(os.path.join(HERE, 'pubkey.pem'), 'rb').read()) != m.get('pubkey_fp'):
        errs.append('pubkey_fp mismatch')
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--doc', default=None)
    ap.add_argument('--key', default=None)
    args = ap.parse_args()
    doc = args.doc or DEFAULT_DOC
    if args.check:
        errs = check(args.doc)
        if errs:
            print('MANIFEST CHECK FAILED:')
            for e in errs:
                print('  ' + e)
            sys.exit(1)
        m = json.load(open(os.path.join(HERE, 'manifest.json'), encoding='utf-8'))
        print('MANIFEST CHECK OK')
        print('  fingerprint', m['fingerprint'])
        print('  content_sha256', m['content_sha256'])
        print('  pubkey_fp', m['pubkey_fp'], 'files', len(m['files']))
        sys.exit(0)
    key_path = args.key or os.environ.get('OPEN_GOV_PRIVKEY') or DEFAULT_KEY
    m = build_manifest(doc, key_path)
    with open(os.path.join(HERE, 'manifest.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    print('manifest written:', m['fingerprint'], 'files', len(m['files']), 'pubkey_fp', m['pubkey_fp'])


if __name__ == '__main__':
    main()
