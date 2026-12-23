"""Backtest of the Gold Desk AI prediction rules (run in GitHub Actions; prints a report).

Question: does each input of the rule-based lean call the direction of gold over the next 4 hours
better than simple baselines? Data:
  - Gold: COMEX gold futures (GC=F) hourly bars from Yahoo, up to 2 years.
  - Dollar index (DX-Y.NYB) and US 10-year yield (^TNX) hourly bars from Yahoo.
  - Gold headlines: Google News RSS searches, a few days per query, tagged with the same
    keyword rule the app uses (update.auto_tilt).
US data surprises are not tested: there is no free archive of past forecasts and actuals.

The first 70% of the period is the "tuning" part, the last 30% is held out.
"""
import json, math, os, re, sys, time, urllib.parse, urllib.request, datetime as dt
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.dirname(__file__))
from update import auto_tilt  # noqa: E402

UA = {'User-Agent': 'Mozilla/5.0 (gold-desk backtest)'}
H = 3600
HORIZON = 4 * H
FLAT = 0.0005  # moves under 0.05% (about $2) count as flat and are left out of direction scoring


def get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def yahoo(sym, interval='1h', rng='730d'):
    for host in ('query1', 'query2'):
        try:
            j = json.loads(get(f'https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?interval={interval}&range={rng}'))
            res = j['chart']['result'][0]
            c = res['indicators']['quote'][0]['close']
            rows = {t - t % H: v for t, v in zip(res['timestamp'], c) if v is not None}
            if rows:
                return rows
        except Exception as e:
            print('yahoo', sym, host, e)
    return {}


def headlines(start, end, step_days=3):
    out, seen = [], set()
    d = start
    while d < end:
        e = min(end, d + dt.timedelta(days=step_days))
        q = f'(gold price OR XAU/USD OR "gold prices") after:{d:%Y-%m-%d} before:{e:%Y-%m-%d}'
        url = 'https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': q, 'hl': 'en-GB', 'gl': 'GB', 'ceid': 'GB:en'})
        try:
            for k in range(4):
                try:
                    root = ET.fromstring(get(url)); break
                except Exception as ex:
                    if '429' not in str(ex) or k == 3:
                        raise
                    time.sleep(20 * (k + 1))
            for it in root.iter('item'):
                t = (it.findtext('title') or '').rsplit(' - ', 1)[0].strip()
                p = it.findtext('pubDate')
                if not t or not p or t.lower() in seen:
                    continue
                if not re.search(r'\b(gold|xau|bullion)\b', t, re.I):
                    continue
                seen.add(t.lower())
                out.append((int(parsedate_to_datetime(p).timestamp()), t, auto_tilt(t)))
        except Exception as ex:
            print('news', d.date(), ex)
        d = e
        time.sleep(1.0)
    return sorted(out)


def nearest(rows, t, tol=2 * H):
    for k in range(0, tol + 1, H):
        for s in (t - k, t + k) if k else (t,):
            if s in rows:
                return rows[s]
    return None


def ci(h, n):
    if not n:
        return '-'
    p = h / n
    w = 1.96 * math.sqrt(p * (1 - p) / n)
    return f'{p*100:.1f}% (95% range {max(0,p-w)*100:.0f}-{min(1,p+w)*100:.0f}%)'


def main():
    gold = yahoo('GC=F')
    dxy = yahoo('DX-Y.NYB')
    tnx = yahoo('%5ETNX')
    print(f'bars: gold {len(gold)}, dxy {len(dxy)}, us10 {len(tnx)}')
    if len(gold) < 500:
        print('not enough gold bars')
        return
    ts = sorted(gold)
    t0, t1 = ts[0], ts[-1]
    news_from = max(dt.datetime.fromtimestamp(t0, dt.timezone.utc), dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=int(os.environ.get('NEWS_DAYS', '365'))))
    news = headlines(news_from, dt.datetime.now(dt.timezone.utc))
    tagged = [x for x in news if x[2]]
    print(f'headlines {len(news)}, tagged {len(tagged)} ({sum(1 for x in tagged if x[2]=="B")} bullish), from {news_from.date()}')
    news_t0 = news[0][0] if news else t1

    rows = []
    j = 0
    win = []
    for t in ts:
        p, f = gold[t], gold.get(t + HORIZON)
        if f is None:
            continue
        mv = (f - p) / p
        # headlines in the last 24 h, weighted as in the app
        while j < len(tagged) and tagged[j][0] <= t:
            win.append(tagged[j]); j += 1
        win = [x for x in win if t - x[0] < 24 * H]
        hs = sum((1 if x[2] == 'B' else -1) * (1 if t - x[0] < 6 * H else .5) for x in win)
        hn = len(win)
        # dollar and yields over the last 24 h (the app uses the change on the day)
        d0, d1 = nearest(dxy, t - 24 * H), nearest(dxy, t, H)
        y0, y1 = nearest(tnx, t - 24 * H), nearest(tnx, t, H)
        ds = 0 if d0 is None or d1 is None or abs((d1 - d0) / d0 * 100) < .1 else (-1 if d1 > d0 else 1)
        ys = 0 if y0 is None or y1 is None or abs(y1 - y0) < .02 else (-1 if y1 > y0 else 1)
        p4, p24 = gold.get(t - 4 * H), nearest(gold, t - 24 * H)
        m4 = 0 if p4 is None else (1 if p > p4 else -1 if p < p4 else 0)
        p20 = nearest(gold, t - 20 * 24 * H, 48 * H)
        m20 = 0 if p20 is None else (1 if p > p20 else -1)
        m24 = 0 if p24 is None else (1 if p > p24 else -1 if p < p24 else 0)
        sc, n = hs + ds + ys, (1 if hn else 0) * hn + abs(ds) + abs(ys)
        norm = sc / max(3, n) if n else 0
        rule = 1 if norm > .25 else -1 if norm < -.25 else 0
        rows.append(dict(t=t, mv=mv, hs=hs, hn=hn, ds=ds, ys=ys, m4=m4, m24=m24, rule=rule, norm=norm, m20=m20, hy=(hs + ys) / max(3, hn + abs(ys)) if hn + abs(ys) else 0, ho=hs / max(3, hn) if hn else 0, news=t >= news_t0))

    cut = rows[int(len(rows) * .7)]['t']
    print(f'hourly calls {len(rows)}, {dt.datetime.fromtimestamp(rows[0]["t"]):%Y-%m-%d} to {dt.datetime.fromtimestamp(rows[-1]["t"]):%Y-%m-%d}, held out from {dt.datetime.fromtimestamp(cut):%Y-%m-%d}')

    def score(name, sig, sub):
        out = []
        for part, rr in (('tune', [r for r in sub if r['t'] < cut]), ('held-out', [r for r in sub if r['t'] >= cut])):
            moves = [r['mv'] for r in rr if abs(r['mv']) >= FLAT]
            up_base = sum(1 for m in moves if m > 0) / max(1, len(moves))
            calls = [(sig(r), r['mv']) for r in rr]
            calls = [(s, m) for s, m in calls if s and abs(m) >= FLAT]
            h = sum(1 for s, m in calls if (m > 0) == (s > 0))
            ups = [m for s, m in calls if s > 0]; dns = [m for s, m in calls if s < 0]
            hu = sum(1 for m in ups if m > 0); hd = sum(1 for m in dns if m < 0)
            # expected hit rate if the calls had no skill: same mix of up/down calls, base rates of the period
            exp = (len(ups) * up_base + len(dns) * (1 - up_base)) / max(1, len(calls))
            avg = sum((1 if s > 0 else -1) * m for s, m in calls) / max(1, len(calls)) * 1e4
            calls4 = [(sig(r), r['mv']) for r in rr if (r['t'] // H) % 4 == 0]
            calls4 = [(s, m) for s, m in calls4 if s and abs(m) >= FLAT]
            h4 = sum(1 for s, m in calls4 if (m > 0) == (s > 0))
            out.append(f'{part}: {ci(h, len(calls))} n={len(calls)} (no-skill {exp*100:.1f}%, up {hu}/{len(ups)}, down {hd}/{len(dns)}, avg {avg:+.1f}bp); 4h-spaced {h4}/{len(calls4)}')
        print(f'  {name:34s} ' + ' | '.join(out))

    for label, sub in (('ALL HOURS (price inputs, 2 years)', rows), ('HOURS WITH HEADLINE DATA', [r for r in rows if r['news']])):
        print(label)
        score('baseline: always up', lambda r: 1, sub)
        score('baseline: last 4h direction', lambda r: r['m4'], sub)
        score('baseline: last 24h direction', lambda r: r['m24'], sub)
        score('baseline: last 4h reversed', lambda r: -r['m4'], sub)
        score('dollar index (24h, >=0.1%)', lambda r: r['ds'], sub)
        score('10y yield (24h, >=2bp)', lambda r: r['ys'], sub)
        score('dollar + yield agree', lambda r: r['ds'] if r['ds'] == r['ys'] else 0, sub)
        if label.startswith('HOURS'):
            score('headline tilt (24h)', lambda r: (r['hs'] > 0) - (r['hs'] < 0), sub)
            score('headline tilt reversed', lambda r: (r['hs'] < 0) - (r['hs'] > 0), sub)
            score('headline tilt, strong (|s|>=3)', lambda r: (r['hs'] >= 3) - (r['hs'] <= -3), sub)
            score('current app rule', lambda r: r['rule'], sub)
            score('baseline: 20-day trend', lambda r: r['m20'], sub)
            for th in (.25, .45, .6):
                score(f'headlines only, strength>{th}', lambda r, th=th: (r['ho'] > th) - (r['ho'] < -th), sub)
                score(f'headlines+yield, strength>{th}', lambda r, th=th: (r['hy'] > th) - (r['hy'] < -th), sub)
            for mn in (3, 6, 10):
                score(f'headlines only >.45, >={mn} tagged', lambda r, mn=mn: ((r['ho'] > .45) - (r['ho'] < -.45)) if r['hn'] >= mn else 0, sub)
            for lo, hi in ((.25, .45), (.45, .7), (.7, 9)):
                score(f'current rule, strength {lo}-{hi}', lambda r, lo=lo, hi=hi: r['rule'] if lo < abs(r['norm']) <= hi else 0, sub)
    # how often "no clear lean" was followed by a quiet 4 hours (app scores |move| < $5 as right)
    q = [r for r in rows if r['news'] and r['rule'] == 0]
    if q:
        print(f'  no-lean calls: {len(q)}, quiet (<0.14%) after {sum(1 for r in q if abs(r["mv"]) < .0014)*100//len(q)}%; all hours quiet {sum(1 for r in rows if abs(r["mv"]) < .0014)*100//len(rows)}%')
    print('sample tagged headlines:')
    for x in tagged[-8:]:
        print('  ', x[2], x[1][:90])


if __name__ == '__main__':
    main()
