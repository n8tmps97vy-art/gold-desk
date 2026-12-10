"""Refresh Gold Desk news and calendar. Runs in GitHub Actions every few minutes.

Reads the previous data.json (from the live site, else the repo copy), adds new
headlines from the RSS feeds, refreshes the calendar from the Forex Factory
weekly JSON at most every 30 minutes, applies tilt tags and actuals from
data/extra.json (written by Claude), and writes site/data/data.json.
"""
import json, os, re, sys, urllib.request, datetime as dt, email.utils
import xml.etree.ElementTree as ET

UA = {'User-Agent': 'Mozilla/5.0 (compatible; GoldDesk/1.0)'}
FEEDS = [
    ('FXStreet', 'https://xml.fxstreet.com/news/forex-news/index.xml'),
    ('Action Forex', 'https://www.actionforex.com/feed/'),
    ('investingLive', 'https://investinglive.com/feed'),
    ('Myfxbook', 'https://www.myfxbook.com/rss/latest-forex-news'),
]
FF = 'https://nfs.faireconomy.media/ff_calendar_thisweek.json'
REL = re.compile(r"\b(Gold|XAU|XAUUSD|XAU/USD|bullion|precious metals?)\b", re.I)  # gold news only (Zaff, 10 Dec)
KEEP = 150


def get(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def feed_summary(it):
    """Short summary the publisher puts in its own RSS item (FXStreet's summary field, else the description)."""
    import html
    txt = ''
    for ch in it:
        if ch.tag.endswith('summary') and (ch.text or '').strip():
            txt = ch.text
            break
    if not txt:
        txt = it.findtext('description') or ''
    txt = re.sub(r'<[^>]+>', ' ', html.unescape(txt))
    txt = re.sub(r'\s+', ' ', html.unescape(txt)).strip()
    if len(txt) < 40 or txt.lower().startswith('read more on'):
        return ''
    if len(txt) > 700:
        txt = txt[:700].rsplit(' ', 1)[0] + '…'
    return txt


def iso(d):
    return d.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def main(site, out):
    prev = None
    url = os.environ.get('PAGES_URL', '').rstrip('/')
    if url:
        try:
            prev = json.loads(get(url + '/data/data.json?t=' + str(int(dt.datetime.now().timestamp()))))
        except Exception as e:
            print('no live copy:', e)
    if prev is None:
        prev = json.load(open(os.path.join(site, 'data/data.json')))
    news, cal = prev.get('news', []), prev.get('cal', [])
    have = {n['u'] for n in news}
    added = 0
    sums = {}
    for src, feed in FEEDS:
        try:
            root = ET.fromstring(get(feed))
        except Exception as e:
            print('feed failed', src, e)
            continue
        for it in root.iter('item'):
            t = (it.findtext('title') or '').strip()
            u = (it.findtext('link') or '').strip()
            if u.startswith('/'):
                u = 'https://www.myfxbook.com' + u
            try:
                p = email.utils.parsedate_to_datetime(it.findtext('pubDate') or '')
            except Exception:
                continue
            if u.startswith('https://') and REL.search(t):
                sums[u] = feed_summary(it)
            if not t or not u.startswith('https://') or u in have or not REL.search(t) or p is None:
                continue
            if p.tzinfo is None:
                p = p.replace(tzinfo=dt.timezone.utc)
            news.append({'s': src, 't': t[:300], 'u': u, 'p': iso(p)})
            have.add(u)
            added += 1
    news = [n for n in news if REL.search(n['t'])]
    news.sort(key=lambda n: n['p'], reverse=True)
    news = news[:KEEP]
    filled = 0
    for n in news:
        if not n.get('d') and sums.get(n['u']):
            n['d'] = sums[n['u']]
            filled += 1
    print('summaries filled', filled)

    now = dt.datetime.now(dt.timezone.utc)
    last = prev.get('calAt')
    cal_at = last
    if not last or (now - dt.datetime.fromisoformat(last.replace('Z', '+00:00'))).total_seconds() > 1800:
        try:
            old = {(c['t'], c['c'], c['e']): c.get('a') for c in cal if c.get('a')}
            fresh = []
            for e in json.loads(get(FF)):
                if e.get('impact') not in ('High', 'Medium', 'Low'):
                    continue
                t = dt.datetime.fromisoformat(e['date']).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
                x = {'t': t, 'c': e['country'], 'e': e['title'], 'i': e['impact'][0], 'f': e.get('forecast', ''), 'p': e.get('previous', ''), 'src': 'ff'}
                a = e.get('actual') or old.get((t, x['c'], x['e']))
                if a:
                    x['a'] = a
                fresh.append(x)
            if fresh:
                cal = sorted(fresh, key=lambda x: x['t'])
                cal_at = iso(now)
        except Exception as e:
            print('calendar failed', e)

    extra_p = os.path.join(site, 'data/extra.json')
    if os.path.exists(extra_p):
        extra = json.load(open(extra_p))
        tl = extra.get('tilt', {})
        for n in news:
            if n['u'] in tl and tl[n['u']] in ('B', 'R'):
                n['tl'] = tl[n['u']]
        for a in extra.get('actuals', []):
            for c in cal:
                if c['t'][:10] == a['date'] and c['c'] == a['c'] and c['e'] == a['e']:
                    c['a'] = a['v']

    os.makedirs(os.path.join(out, 'data'), exist_ok=True)
    json.dump({'news': news, 'cal': cal, 'calAt': cal_at, 'at': iso(now)},
              open(os.path.join(out, 'data/data.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f'{added} new headlines, {len(news)} kept, {len(cal)} calendar events')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
