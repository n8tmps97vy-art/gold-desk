"""Gold Desk AI prediction, computed and scored in GitHub Actions (writes data/prediction.json).

The rule is the one that held up in scripts/backtest.py (23 Dec 2026):
  - Only gold headlines count. Each headline from the last 24 hours gets +1 (bullish) or -1 (bearish)
    from update.auto_tilt, weight 1 if under 6 hours old, 0.5 if older.
  - strength = score / max(3, tagged headlines). A lean is called only when |strength| > 0.45
    and at least 3 headlines are tagged; otherwise "no clear lean".
  - The dollar index and the 10-year yield were dropped: in testing they did no better than a coin flip
    (the dollar did worse). US data surprises are listed but not scored: no free history to test them on.
Calls are logged at most hourly (or when the lean flips) and scored 4 hours later from gold bars.
"""
import json, os, re, sys, time, urllib.parse, urllib.request, datetime as dt
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.dirname(__file__))
from update import auto_tilt  # noqa: E402

UA = {'User-Agent': 'Mozilla/5.0 (gold-desk)'}
NOW = time.time()
H = 3600
TH, MIN_N, FLAT = 0.45, 3, 0.0005
# held-out test result of this rule (scripts/backtest.py, run 23 Dec 2026)
BACKTEST = {'right': 61.9, 'calls': 494, 'spaced': 158, 'coin': 48.9, 'from': '9 Apr', 'to': '23 Dec 2026',
            'note': 'Past gold headlines from Google News and COMEX gold prices, 4 hours after each call'}


def get(url, timeout=25):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def headlines():
    q = '(gold price OR XAU/USD OR "gold prices") when:1d'
    url = 'https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': q, 'hl': 'en-GB', 'gl': 'GB', 'ceid': 'GB:en'})
    out, seen = [], set()
    for it in ET.fromstring(get(url)).iter('item'):
        t = (it.findtext('title') or '').rsplit(' - ', 1)
        src = t[1].strip() if len(t) > 1 else ''
        t = t[0].strip()
        p = it.findtext('pubDate')
        if not t or not p or t.lower() in seen or not re.search(r'\b(gold|xau|bullion)\b', t, re.I):
            continue
        seen.add(t.lower())
        ts = parsedate_to_datetime(p).timestamp()
        if NOW - ts < 24 * H:
            out.append({'t': t, 's': src, 'at': int(ts), 'tl': auto_tilt(t)})
    return sorted(out, key=lambda x: -x['at'])


def num(v):
    m = re.search(r'-?\d+(\.\d+)?', str(v).replace(',', ''))
    if not m:
        return None
    x = float(m.group(0))
    return x * {'K': 1e3, 'M': 1e6, 'B': 1e9, 'T': 1e12}.get(str(v)[-1:].upper(), 1)


def gold_read(e):
    """Same as goldRead() in the app: 'B' if the surprise usually lifts gold, 'R' if it weighs, else ''."""
    if e.get('c') != 'USD' or not e.get('a') or not e.get('f') or e.get('i') == 'L':
        return ''
    a, f = num(e['a']), num(e['f'])
    if a is None or f is None or a == f:
        return ''
    name = e.get('e', '')
    if re.search(r'Unemployment|Claims|Jobless', name, re.I):
        lifts = True
    elif re.search(r'CPI|PPI|PCE|Payroll|Employment|GDP|Retail|ISM|PMI|Sentiment|Earnings|Productivity|Labor Costs', name, re.I):
        lifts = False
    else:
        return ''
    return 'B' if (a > f) == lifts else 'R'


def bar_at(bars, ts, tol=20 * 60):
    best = None
    for b in bars:
        d = abs(b[0] - ts)
        if d <= tol and (best is None or d < best[0]):
            best = (d, b[3])
    return best[1] if best else None


def main():
    site = sys.argv[1] if len(sys.argv) > 1 else '_site'
    pages = os.environ.get('PAGES_URL', '').rstrip('/')
    data = json.load(open(os.path.join(site, 'data', 'data.json')))
    try:
        market = json.load(open(os.path.join(site, 'data', 'market.json')))
    except Exception:
        market = {}
    bars = (market.get('gold') or {}).get('bars') or []

    # previous log from the live site
    log = []
    for k in range(3):
        try:
            log = json.loads(get(pages + '/data/prediction.json?t=%d' % NOW)).get('log', [])
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                print('no earlier prediction.json')
                break
            time.sleep(5)
        except Exception as e:
            print('old prediction.json:', e)
            time.sleep(5)
    else:
        sys.exit('could not read the earlier log; leaving prediction.json out of this run')

    try:
        news = headlines()
    except Exception as e:
        print('google news:', e)
        news = []
    if len(news) < 5:  # fall back to the app's own headline list
        news = [{'t': n['t'], 's': n.get('s', ''), 'at': int(dt.datetime.fromisoformat(n['p'].replace('Z', '+00:00')).timestamp()),
                 'tl': n.get('tl')} for n in data.get('news', []) if n.get('p')]
        news = [n for n in news if NOW - n['at'] < 24 * H]
        print('using the app headlines', len(news))
    tagged = [n for n in news if n['tl'] in ('B', 'R')]
    score = sum((1 if n['tl'] == 'B' else -1) * (1 if NOW - n['at'] < 6 * H else .5) for n in tagged)
    strength = score / max(3, len(tagged)) if tagged else 0
    if len(tagged) >= MIN_N and strength > TH:
        d = 'up'
    elif len(tagged) >= MIN_N and strength < -TH:
        d = 'down'
    else:
        d = 'mixed'
    bull = sum(1 for n in tagged if n['tl'] == 'B')

    surprises = []
    for e in data.get('cal', []):
        try:
            age = NOW - dt.datetime.fromisoformat(e['t'].replace('Z', '+00:00')).timestamp()
        except Exception:
            continue
        g = gold_read(e) if 0 <= age <= 8 * H else ''
        if g:
            surprises.append({'e': e['e'], 'a': e['a'], 'f': e['f'], 'g': g, 't': e['t']})

    price = bars[-1][3] if bars and NOW - bars[-1][0] < 40 * 60 else None
    last = log[-1] if log else None
    if price and (not last or NOW - last['t'] >= H or last['dir'] != d):
        log.append({'t': int(NOW), 'dir': d, 'p': price, 's': round(strength, 2)})
    for c in log:
        if c.get('res') or NOW - c['t'] < 4 * H + 15 * 60:
            continue
        a, b = bar_at(bars, c['t']), bar_at(bars, c['t'] + 4 * H)
        if a is None or b is None:
            if NOW - c['t'] > 3 * 86400:
                c['res'] = 'x'
            continue
        mv = (b - a) / a
        c['mv'] = round(mv * 100, 3)
        c['res'] = 'n' if c['dir'] == 'mixed' else 'flat' if abs(mv) < FLAT else 'hit' if (mv > 0) == (c['dir'] == 'up') else 'miss'
    log = log[-800:]
    done = [c for c in log if c.get('res') in ('hit', 'miss')]
    rec = {'hits': sum(1 for c in done if c['res'] == 'hit'), 'calls': len(done),
           'flat': sum(1 for c in log if c.get('res') == 'flat'),
           'open': sum(1 for c in log if not c.get('res') and c['dir'] != 'mixed'),
           'since': log[0]['t'] if log else None}

    out = {'at': int(NOW), 'dir': d, 'conf': 'Medium' if d != 'mixed' else 'Low', 'strength': round(strength, 2),
           'n': len(tagged), 'bull': bull, 'bear': len(tagged) - bull, 'total': len(news),
           'top': [{'t': n['t'], 's': n['s'], 'tl': n['tl'], 'at': n['at']} for n in tagged[:4]],
           'surprises': surprises, 'rec': rec, 'backtest': BACKTEST, 'log': log}
    with open(os.path.join(site, 'data', 'prediction.json'), 'w') as f:
        json.dump(out, f, separators=(',', ':'))
    print(f'prediction {d} strength {strength:.2f} from {len(tagged)} tagged of {len(news)} headlines; record {rec}')


if __name__ == '__main__':
    main()
