# ランキングの控えを作る。Firebaseから1回だけ読み、ゲームはこの控えを読む (みんなが全員分を読むと無料枠が足りないため)
import json, os, sys, gzip, time, urllib.request, urllib.parse, datetime
KEY = 'AIzaSyDgxpDh8e6Xy2uqfIgCoL3d-2v3Yoih_kc'
BASE = 'https://gp-3d-2c44b-default-rtdb.firebaseio.com'
OUT = sys.argv[1]
PREV = sys.argv[2] if len(sys.argv) > 2 else ''   # 前に作った控えの場所
CARDS_EVERY = 3 * 3600 * 1000   # カード全員分は大きいので、3時間に1回だけ読む (Firebaseは圧縮して送ってくれない)
def call(url, body=None):
    for n in range(3):
        try:
            q = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                headers={'Content-Type': 'application/json', 'Accept-Encoding': 'gzip', 'Referer': 'https://bol.jirogames.com/'})
            with urllib.request.urlopen(q, timeout=40) as r:
                raw = r.read()
                size = len(raw)
                if r.headers.get('Content-Encoding') == 'gzip': raw = gzip.decompress(raw)
                return json.loads(raw), size
        except urllib.error.HTTPError as e:
            # 住所に鍵が入るので、番号だけを出す
            print('HTTP', e.code, flush=True)
            if e.code < 500: raise SystemExit(1)
        except Exception as e:
            print('error', type(e).__name__, flush=True)
        time.sleep(4)
    raise SystemExit(1)
ID = 'https://identitytoolkit.googleapis.com/v1/accounts:'
tok = call(ID + 'signUp?key=' + KEY, {'returnSecureToken': True})[0]['idToken']
try:
    jst = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)
    prev = jst.replace(day=1) - datetime.timedelta(days=1)
    names = ['ranking'] + ['rooms/' + x for x in ('t60-board', 't150-board', 'dan-board', 'iku-board', 'meet-rec', jst.strftime('season-%Y%m'), prev.strftime('season-%Y%m'))]
    at, data, total = int(time.time() * 1000), {}, 0
    for n in names:
        v, size = call(f'{BASE}/{n}.json?auth={urllib.parse.quote(tok)}')
        v = v if isinstance(v, dict) else {}
        data[n] = {k: {a: b for a, b in row.items() if a != 'ts'} for k, row in v.items() if isinstance(row, dict)}
        total += size
        print(n, len(data[n]), '人', size // 1024, 'KB', flush=True)
    if not data['ranking']: raise SystemExit('ranking is empty')
    def dig(o, by):
        for k in by.split('/'): o = o.get(k) if isinstance(o, dict) else None
        return o if isinstance(o, (int, float)) and not isinstance(o, bool) else None
    def top(n, by, low=True, lim=20, start=0.1):
        rows = [(k, v) for k, v in data[n].items() if dig(v, by) is not None and dig(v, by) >= start]
        return dict(sorted(rows, key=lambda x: dig(x[1], by), reverse=not low)[:lim])
    tops = {f'ranking|{k}': top('ranking', k, k != 'lj') for k in ('t100', 't200', 't110h', 'tR', 'lj')}
    for n in ('t60-board', 't150-board'): tops[f'rooms/{n}|t'] = top('rooms/' + n, 't')
    for lv in ('jhs', 'pref', 'area', 'ih', 'jc', 'world'):
        for ev in ('', '_200', '_110h'): tops[f'rooms/meet-rec|t/{lv}{ev}'] = top('rooms/meet-rec', f't/{lv}{ev}', True, 5, 9.45)
    os.makedirs(OUT, exist_ok=True)
    def save(name, v):
        with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f: json.dump({'at': at, 'rows': v}, f, ensure_ascii=False, separators=(',', ':'))
    for n, v in data.items(): save(n.replace('rooms/', '') + '.json', v)
    save('top.json', tops)
    # ランキングの画面で使う細かい情報。これがあると、1人ずつFirebaseに聞かなくてすむ。失敗しても、ほかの控えは出す
    try:
        au = '.json?auth=' + urllib.parse.quote(tok)
        try:
            with open(os.path.join(PREV, 'lite.json'), encoding='utf-8') as f: old = json.load(f)['rows']
        except Exception: old = {}
        ol, b = call(f'{BASE}/rooms/old-list/r7Pt6KNKe0Q5Dxl6L32JgRVJdiv2/hide{au}')
        total += b
        hide = list(ol) if isinstance(ol, dict) else []
        if old.get('cat') and at - old['cat'] < CARDS_EVERY and isinstance(old.get('old'), list):
            save('lite.json', {**old, 'hide': hide})
        else:
            cards, a = call(f'{BASE}/cards{au}')
            cards = cards if isinstance(cards, dict) else {}
            total += a
            print('cards', len(cards), '人', a // 1024, 'KB', flush=True)
            if cards:
                card = lambda k: cards[k] if isinstance(cards.get(k), dict) else {}
                save('lite.json', {'cat': at, 'old': [k for k in data['ranking'] if not card(k).get('d2')], 'hide': hide,
                    'bw': {k: card(k)['bw'] for k in data['ranking'] if isinstance(card(k).get('bw'), dict)}})
    except BaseException as e: print('lite', type(e).__name__)
    print('合計', total // 1024, 'KB')
finally:
    # 読むためだけに作ったログインは消しておく
    try: call(ID + 'delete?key=' + KEY, {'idToken': tok})
    except BaseException: pass
