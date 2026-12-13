"""Market context for Gold Desk: gold intraday bars (for session and prior-day
highs/lows), the dollar index, US 10-year yield and 10-year real yield.

Writes site/data/market.json. Every source is optional: whatever fails is left
out, and the app hides that part. Nothing here is estimated or invented.
"""
import csv, io, json, os, sys, time, urllib.request, datetime as dt

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'}
NOW = dt.datetime.now(dt.timezone.utc)


def get(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def yahoo(sym, interval, rng):
    for host in ('query1', 'query2'):
        try:
            j = json.loads(get(f'https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?interval={interval}&range={rng}'))
            res = j['chart']['result'][0]
            q = res['indicators']['quote'][0]
            rows = [(t, h, l, c) for t, h, l, c in zip(res['timestamp'], q['high'], q['low'], q['close']) if None not in (h, l, c)]
            if rows:
                return res.get('meta', {}), rows
        except Exception as e:
            print(f'yahoo {sym} {host}: {e}')
    return None, []


def fred(series):
    try:
        rows = list(csv.reader(io.StringIO(get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={(NOW - dt.timedelta(days=20)).date()}', timeout=45).decode())))
        vals = [(d, float(v)) for d, v in rows[1:] if v not in ('.', '')]
        return vals[-2:] if len(vals) >= 2 else []
    except Exception as e:
        print(f'fred {series}: {e}')
        return []


def quote(sym, name, src_note):
    meta, rows = yahoo(sym, '1d', '5d')
    if not rows:
        return None
    last = rows[-1][3]
    prev = meta.get('chartPreviousClose') if len(rows) < 2 else rows[-2][3]
    # live value if the market is open, else the last close
    v = meta.get('regularMarketPrice') or last
    if not prev:
        return None
    return {'name': name, 'v': round(v, 3), 'chg': round(v - prev, 3), 'pct': round((v - prev) / prev * 100, 2),
            'at': dt.datetime.fromtimestamp(meta.get('regularMarketTime') or rows[-1][0], dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'),
            'src': src_note}


def main():
    site = sys.argv[1] if len(sys.argv) > 1 else '_site'
    out = {'at': NOW.strftime('%Y-%m-%dT%H:%MZ')}

    # Gold 15-minute bars for the last few days. Spot first; COMEX futures only as a fallback,
    # and then the app shifts levels by the futures-spot gap it measures live.
    for sym, note in (('XAUUSD=X', 'spot'), ('XAU=X', 'spot'), ('GC=F', 'futures')):
        meta, rows = yahoo(sym, '15m', '5d')
        if len(rows) > 20:
            out['gold'] = {'src': 'Yahoo Finance ' + sym, 'kind': note, 'bars': [[t, round(h, 2), round(l, 2), round(c, 2)] for t, h, l, c in rows]}
            print(f'gold bars {sym}: {len(rows)}')
            break
    g = out.get('gold')
    if g and g['kind'] == 'futures':
        # futures trade a few dollars above spot: measure the gap against the spot price now,
        # only while the last bar is fresh; otherwise keep the gap measured on an earlier run
        try:
            j = json.loads(get('https://xaus.com/api/v1/spot?compact=1'))
            spot = float(j.get('spot_usd_oz') or j['xau']['price'])
            wd, hr = NOW.weekday(), NOW.hour
            closed = wd == 5 or (wd == 6 and hr < 22) or (wd == 4 and hr >= 22)  # weekend: both are Friday closes
            if time.time() - g['bars'][-1][0] < 30 * 60 or closed:
                g['basis'] = round(g['bars'][-1][3] - spot, 2)
                g['basisAt'] = out['at']
            print('spot', spot, 'basis', g.get('basis'))
        except Exception as e:
            print('spot:', e)
        if 'basis' not in g:
            try:
                old = json.loads(get(os.environ.get('PAGES_URL', '').rstrip('/') + '/data/market.json'))
                if old.get('gold', {}).get('basis') is not None:
                    g['basis'], g['basisAt'] = old['gold']['basis'], old['gold'].get('basisAt')
                    print('basis kept', g['basis'])
            except Exception as e:
                print('old market.json:', e)

    for key, sym, name in (('dxy', 'DX-Y.NYB', 'US Dollar Index'), ('us10', '%5ETNX', 'US 10-year yield')):
        q = quote(sym, name, 'Yahoo Finance')
        if q:
            out[key] = q
            print(key, q['v'], q['chg'])

    if 'us10' not in out:
        v = fred('DGS10')
        if v:
            out['us10'] = {'name': 'US 10-year yield', 'v': v[1][1], 'chg': round(v[1][1] - v[0][1], 3), 'at': v[1][0], 'src': 'FRED DGS10 (daily close)'}
    v = fred('DFII10')
    if v:
        out['real10'] = {'name': 'US 10-year real yield (TIPS)', 'v': v[1][1], 'chg': round(v[1][1] - v[0][1], 3), 'at': v[1][0], 'src': 'FRED DFII10 (daily close)'}
        print('real10', v)
    else:
        # fallback: US Treasury daily real yield curve, 10-year column
        try:
            y = NOW.year
            rows = list(csv.DictReader(io.StringIO(get(f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_real_yield_curve&field_tdr_date_value={y}&page&_format=csv', timeout=30).decode())))
            v = [(r['Date'], float(r['10 YR'])) for r in rows[:2] if r.get('10 YR')]
            if len(v) == 2:  # newest first
                out['real10'] = {'name': 'US 10-year real yield (TIPS)', 'v': v[0][1], 'chg': round(v[0][1] - v[1][1], 3), 'at': v[0][0], 'src': 'US Treasury (daily close)'}
                print('real10 treasury', v)
        except Exception as e:
            print('treasury real:', e)

    os.makedirs(os.path.join(site, 'data'), exist_ok=True)
    with open(os.path.join(site, 'data', 'market.json'), 'w') as f:
        json.dump(out, f, separators=(',', ':'))
    print('market.json keys', list(out))


if __name__ == '__main__':
    main()
