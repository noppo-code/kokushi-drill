#!/usr/bin/env python3
"""松井の予定表（ゼミ生用）のデータ data.json を作る。

カレンダー（iCal）を読み、今週の月曜から rules.json の weeks 週ぶんの予定を取り出して、
  - 題名に rules.json の work_words（授業・会議・学会など）が入っている予定は題名を出す。
    ただし（ ）の中と「〜さん」「〜様」「〜先生」などの名前は消す
  - それ以外の予定・非公開（PRIVATE）の予定・HIDE_WORDS の言葉が入った予定は「予定あり」と時間だけ
  - 予定の説明・場所・参加者は使わない
にしてから、公開鍵で暗号化して data.json に書く。鍵は先生用ページ（admin.html）の「予定表の鍵を作る」で、
先生のブラウザの中で作られ、Firestore に入る。公開鍵（schedule/pub）はだれでも読め、ここで暗号化に使う。
開けるための秘密鍵（schedule/key）は、先生が「予定表を見られる」にした学生と先生だけが読める（firestore.rules）。

GitHub Actions（.github/workflows/schedule.yml）から毎朝動かす。ログは公開されるので、予定の中身は出さない。

環境変数
  CAL_ICS_URL  カレンダーの「iCal 形式の非公開URL」（GitHub のシークレット）
  HIDE_WORDS   （なくてよい）この言葉が入った予定は、仕事の言葉があっても必ず伏せる。カンマ区切り（GitHub のシークレット）

手元で試すとき（書き込まずに、学生に見える形を表示する）
  python3 build.py --ics 予定.ics --today 2026-12-03 --preview
公開鍵をファイルで渡して試すとき（{"kid": …, "spki": …} の JSON）
  python3 build.py --ics 予定.ics --pubkey pub.json --out /tmp/data.json
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events
import x_wr_timezone
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

HERE = Path(__file__).resolve().parent
JST = ZoneInfo('Asia/Tokyo')
DAY = dt.timedelta(days=1)

# 題名から消す名前（「山田さん」「田中先生」「鈴木課長」など）。直前の区切りまでをまとめて消す
PERSON = re.compile(r'[^\s、，,・/()\[\]【】「」『』:]{1,10}?(?:さん|さま|様|くん|君|ちゃん|氏|先生|部長|課長|次長|事務長|主任|技師長|社長)')
PAREN = re.compile(r'\([^()]*\)')
EDGE = re.compile(r'^[\sとのにへ・、，,:\-－―]+|[\sとのにへ・、，,:\-－―]+$')


def norm(s):
    """全角英数や全角かっこを半角に、空白を1つにそろえる"""
    return ' '.join(unicodedata.normalize('NFKC', s or '').split())


def load_rules():
    r = json.loads((HERE / 'rules.json').read_text(encoding='utf-8'))
    words = sorted({norm(w) for w in r['work_words'] if norm(w)}, key=len, reverse=True)
    return {'weeks': int(r.get('weeks', 5)), 'busy': r.get('busy_label', '予定あり'), 'work': words}


def public_title(raw, rules, hide):
    """学生に見せる題名。伏せる予定は None"""
    t = norm(raw)
    if not t or any(h in t for h in hide):
        return None
    hit = next((w for w in rules['work'] if w in t), None)
    if not hit:
        return None
    s = t
    for _ in range(4):                      # （ ）の中を消す（入れ子にも対応）
        s2 = PAREN.sub(' ', s)
        if s2 == s:
            break
        s = s2
    s = ' '.join(PERSON.sub(' ', s).split())
    if s != t:                              # 何か消したときは、残った「と」「の」などを端から落とす
        s = EDGE.sub('', s)
    if hit not in s:                        # 名前を消したら仕事の言葉が残らなかったときは、その言葉だけ
        s = hit
    return s[:40]


def local(v):
    """date はそのまま、datetime は日本時間に（タイムゾーンのないものは日本時間とみなす）"""
    if isinstance(v, dt.datetime):
        return v.replace(tzinfo=JST) if v.tzinfo is None else v.astimezone(JST)
    return v


def is_dt(v):
    return isinstance(v, dt.datetime)


def hm(v):
    return v.strftime('%H:%M')


def items_of(ev, start_d, end_d, rules, hide):
    """1つの予定を、日ごとの表示用の行にする"""
    if str(ev.get('STATUS', '')).upper() == 'CANCELLED':
        return []
    p = ev.get('DTSTART')
    if p is None:
        return []
    s = local(p.dt)
    e = ev.get('DTEND')
    if e is not None:
        e = local(e.dt)
    elif ev.get('DURATION') is not None:
        e = s + ev.get('DURATION').dt
    else:
        e = s if is_dt(s) else s + DAY
    private = str(ev.get('CLASS', 'PUBLIC')).upper() in ('PRIVATE', 'CONFIDENTIAL')
    title = None if private else public_title(str(ev.get('SUMMARY', '')), rules, hide)
    base = {'t': title or rules['busy'], 'k': 'w' if title else 'b'}
    if str(ev.get('TRANSP', 'OPAQUE')).upper() == 'TRANSPARENT':
        base['f'] = 1                       # 「空き時間」として入っている予定（電話当番など）
    out = []

    if not is_dt(s):                        # 終日の予定（何日も続くものは日ごとに）
        last = (e.date() if is_dt(e) else e) - DAY
        d = s
        while d <= max(last, s):
            out.append(dict(base, d=d.isoformat(), a=1))
            d += DAY
    else:
        if not is_dt(e):
            e = dt.datetime.combine(e, dt.time(0), JST)
        if e < s:
            e = s
        sd = s.date()
        if e.time() == dt.time(0) and e.date() > sd:   # 夜中の0時ちょうどに終わる
            ld, end_label = e.date() - DAY, '24:00'
        else:
            ld, end_label = e.date(), hm(e)
        if ld == sd:
            out.append(dict(base, d=sd.isoformat(), s=hm(s), e=end_label))
        else:                               # 日をまたぐ予定
            out.append(dict(base, d=sd.isoformat(), s=hm(s)))
            d = sd + DAY
            while d < ld:
                out.append(dict(base, d=d.isoformat(), a=1))
                d += DAY
            out.append(dict(base, d=ld.isoformat(), a=1) if end_label == '24:00' else dict(base, d=ld.isoformat(), e=end_label))
    return [x for x in out if start_d.isoformat() <= x['d'] < end_d.isoformat()]


def build(ics_bytes, today, rules, hide):
    cal = x_wr_timezone.to_standard(icalendar.Calendar.from_ical(ics_bytes))
    start_d = today - dt.timedelta(days=today.weekday())          # 今週の月曜
    end_d = start_d + dt.timedelta(weeks=rules['weeks'])
    lo = dt.datetime.combine(start_d, dt.time(0), JST)
    hi = dt.datetime.combine(end_d, dt.time(0), JST)
    seen, items = set(), []
    for ev in recurring_ical_events.of(cal).between(lo, hi):
        for it in items_of(ev, start_d, end_d, rules, hide):
            key = json.dumps(it, sort_keys=True, ensure_ascii=False)
            if key not in seen:                                   # 取り込みで重なった同じ予定は1つに
                seen.add(key)
                items.append(it)
    items.sort(key=lambda x: (x['d'], 0 if x.get('a') else 1, x.get('s', '00:00'), x.get('e', ''), x['k'], x['t']))
    return {'from': start_d.isoformat(), 'to': end_d.isoformat(), 'items': items}


def fetch(url):
    last = ''
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'zemi-schedule/1.0'})
            with urllib.request.urlopen(req, timeout=40) as r:
                body = r.read()
            if b'BEGIN:VCALENDAR' in body[:4000]:
                return body
            last = 'iCal ではない内容が返りました'
        except urllib.error.HTTPError as e:   # アドレスはログに出さない
            last = 'HTTP ' + str(e.code)
        except Exception as e:
            last = type(e).__name__
        time.sleep(5 * (i + 1))
    sys.exit('カレンダーを読めませんでした（' + last + '）。GitHub のシークレット CAL_ICS_URL のアドレスを確かめてください。')


def fetch_pubkey():
    """先生用ページで作った公開鍵を、Firestore の schedule/pub（だれでも読める）から読む"""
    t = (HERE.parent / 'js' / 'config.js').read_text(encoding='utf-8')
    pid, key = re.search(r'projectId:\s*"([^"]+)"', t), re.search(r'apiKey:\s*"([^"]+)"', t)
    if not pid:
        sys.exit('js/config.js に Firebase の projectId がありません')
    url = 'https://firestore.googleapis.com/v1/projects/' + pid.group(1) + '/databases/(default)/documents/schedule/pub'
    tries = [url, url + '?key=' + key.group(1)] if key else [url]
    last = ''
    for i in range(4):
        u = tries[min(i, len(tries) - 1)]
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'zemi-schedule/1.0'}), timeout=30) as r:
                f = json.load(r)['fields']
            return {'kid': f['kid']['stringValue'], 'spki': f['spki']['stringValue']}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                sys.exit('公開鍵がまだありません。先生用ページ（admin.html）の「予定表（ゼミ生用）」で「予定表の鍵を作る」を押してください。')
            last = 'HTTP ' + str(e.code)
        except Exception as e:
            last = type(e).__name__
        time.sleep(3 * (i + 1))
    sys.exit('Firestore から公開鍵を読めませんでした（' + last + '）。データベースのルールが新しくなっているか確かめてください。')


def encrypt(payload, updated, pk):
    der = base64.b64decode(pk['spki'])
    kid = hashlib.sha256(der).hexdigest()[:16]
    if kid != pk['kid']:
        sys.exit('公開鍵と鍵IDが合いません。先生用ページで鍵を作り直してください。')
    pub = serialization.load_der_public_key(der)
    key, iv = AESGCM.generate_key(bit_length=256), os.urandom(12)
    ct = AESGCM(key).encrypt(iv, json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), updated.encode())
    ek = pub.encrypt(key, padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    b = lambda x: base64.b64encode(x).decode()
    return {'v': 1, 'kid': kid, 'updated': updated, 'ek': b(ek), 'iv': b(iv), 'ct': b(ct)}


def main():
    ap = argparse.ArgumentParser(description='予定表のデータを作る')
    ap.add_argument('--ics', help='カレンダーのファイル（なければ CAL_ICS_URL から読む）')
    ap.add_argument('--today', help='今日の日付（試すとき。例 2026-12-03）')
    ap.add_argument('--out', default=str(HERE / 'data.json'))
    ap.add_argument('--pubkey', help='公開鍵のファイル（試すとき。なければ Firestore の schedule/pub から読む）')
    ap.add_argument('--preview', action='store_true', help='学生に見える形を表示するだけで、書き込まない')
    a = ap.parse_args()

    rules = load_rules()
    hide = [norm(w) for w in re.split(r'[,、，\n]', os.environ.get('HIDE_WORDS', '')) if norm(w)]
    if a.ics:
        ics = Path(a.ics).read_bytes()
    else:
        url = os.environ.get('CAL_ICS_URL', '').strip()
        if not url:
            sys.exit('CAL_ICS_URL が設定されていません（GitHub の Settings → Secrets and variables → Actions に登録してください）')
        ics = fetch(url)
    now = dt.datetime.now(JST).replace(microsecond=0)
    today = dt.date.fromisoformat(a.today) if a.today else now.date()
    data = build(ics, today, rules, hide)
    data['generated'] = now.isoformat()

    if a.preview:
        for it in data['items']:
            when = '終日' if it.get('a') else (it.get('s', '') + '〜' + it.get('e', ''))
            print(it['d'], when.ljust(13), ('　' if it['k'] == 'w' else '■ ') + it['t'] + ('（空き扱い）' if it.get('f') else ''))
        return

    pk = json.loads(Path(a.pubkey).read_text(encoding='utf-8')) if a.pubkey else fetch_pubkey()
    out = encrypt(data, now.isoformat(), pk)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    n = len(data['items'])
    w = sum(1 for x in data['items'] if x['k'] == 'w')
    print(f"{data['from']}〜{data['to']}：{n}件（題名を出す {w}件・予定あり {n - w}件）を鍵ID {out['kid']} で暗号化して書きました")


if __name__ == '__main__':
    main()
