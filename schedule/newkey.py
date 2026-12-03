#!/usr/bin/env python3
"""予定表の鍵を作り直す（ふだんは使わない。鍵をなくしたときや、見られる人を総入れかえしたいときだけ）。

pubkey.json（公開鍵）を書きかえ、先生用ページで秘密鍵を登録するための「設定用リンク」を --link-file に書く。
リンクには秘密鍵が入るので、画面（ログ）には出さない。GitHub Actions では動かさないこと。

  python3 newkey.py --link-file /tmp/schedule-link.txt

このあと pubkey.json を公開し、リンクを先生用のGoogleアカウントで開いて「予定表の鍵を登録する」を押す。
次の自動更新から新しい鍵で暗号化される（それまでは学生の画面に「鍵が合いません」と出る）。
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

HERE = Path(__file__).resolve().parent
SITE = 'https://noppo-code.github.io/kokushi-drill/'

ap = argparse.ArgumentParser()
ap.add_argument('--link-file', required=True)
a = ap.parse_args()

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
spki = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
pkcs8 = key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
kid = hashlib.sha256(spki).hexdigest()[:16]
(HERE / 'pubkey.json').write_text(json.dumps({
    'kid': kid, 'alg': 'RSA-OAEP-256 + AES-256-GCM', 'created': dt.date.today().isoformat(),
    'spki': base64.b64encode(spki).decode()}, indent=1) + '\n', encoding='utf-8')
link = SITE + 'admin.html#sk=' + base64.urlsafe_b64encode(pkcs8).decode().rstrip('=')
p = Path(a.link_file)
p.write_text(link + '\n', encoding='utf-8')
p.chmod(0o600)
print('pubkey.json を書きかえました（鍵ID ' + kid + '）。設定用リンクは ' + str(p) + ' にあります。')
