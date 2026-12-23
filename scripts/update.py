"""Refresh Gold Desk news and calendar. Runs in GitHub Actions every few minutes.

Reads the previous data.json (from the live site, else the repo copy), adds new
headlines from the RSS feeds, refreshes the calendar from the Forex Factory
weekly JSON at most every 30 minutes, applies tilt tags and actuals from
data/extra.json (written by Claude), fills released US figures from Myfxbook's calendar
RSS, tags any untagged headline with a rule-based gold tilt, and writes site/data/data.json.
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
MFX_CAL = 'https://www.myfxbook.com/rss/forex-economic-calendar-events'

# Rule-based gold tilt for headlines Claude has not tagged (B = bullish gold, R = bearish).
UP = re.compile(r"\b(rise|rises|rising|rose|gain|gains|gained|climb|climbs|climbed|jump|jumps|jumped|surge|surges|surged|soar|soars|rall(y|ies|ied)|rebound(s|ed)?|recover(s|ed|y)?|bounce(s|d)?|advance(s|d)?|higher|up(beat|side)|record high|fresh high|bulls?|bullish|firm(s|er)?|strengthen(s|ed)?|extends? gains|edges? (up|higher)|trims? losses|holds? (above|steady|firm)|defends?|safe-haven demand)\b", re.I)
DOWN = re.compile(r"\b(fall|falls|falling|fell|drop|drops|dropped|slide|slides|slid|slump(s|ed)?|tumble(s|d)?|plunge(s|d)?|sink(s)?|sank|decline(s|d)?|retreat(s|ed)?|lower|loss(es)?|weak(er|ens|ened)?|bears?|bearish|vulnerable|under pressure|pressured|sell-?off|slips?|slipped|eases?|eased|dips?|dipped|(near|at|to|hits?|new|fresh) (a )?([\w-]+-(week|month|year)|monthly|weekly|yearly) low|edges? (down|lower)|struggles?|capped)\b", re.I)


def auto_tilt(t):
    if re.search(r"\bsilver\b", t, re.I) and not re.search(r"\bgold|xau\b", t, re.I):
        return None
    # judge the gold clause only: text before a second asset name, if any
    head = re.split(r"\b(as|amid|while|despite|after|ahead of|on)\b", t, maxsplit=1, flags=re.I)[0]
    for part in (head, t):
        u, d = len(UP.findall(part)), len(DOWN.findall(part))
        if u != d:
            return 'B' if u > d else 'R'
    return None


STOP = {'final', 'prel', 'preliminary', 'flash', 'adv', 'advance', 'revised', '2nd', '3rd', 'est', 'estimate',
        'annualized', 'growth', 'rate', 'the', 'sa', 'nsa', 'change', 'us', 'united', 'states'}


def norm_ev(s):
    s = s.lower().replace('m/m', 'mom').replace('q/q', 'qoq').replace('y/y', 'yoy')
    return set(re.findall(r'[a-z0-9]+', s)) - STOP


def match_score(ce, te):
    """Higher is better; None when the names do not match. Every word of the calendar name must appear."""
    if not ce or not ce <= te:
        return None
    return -len(te - ce)


def mfx_actuals():
    """US released figures from Myfxbook's calendar RSS: list of (utc datetime, title, actual)."""
    import html
    out = []
    root = ET.fromstring(get(MFX_CAL))
    for it in root.iter('item'):
        title = (it.findtext('title') or '').strip()
        if not title.lower().startswith('united states'):
            continue
        try:
            p = email.utils.parsedate_to_datetime(it.findtext('pubDate') or '')
        except Exception:
            continue
        if p is None:
            continue
        if p.tzinfo is None:
            p = p.replace(tzinfo=dt.timezone.utc)
        desc = html.unescape(it.findtext('description') or '')
        cells = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', c))).strip()
                 for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', desc, re.S | re.I)]
        if not cells:
            continue
        try:
            i = [c.lower() for c in cells].index('actual')
        except ValueError:
            continue
        n = sum(1 for c in cells[:i + 1] if c.lower() in ('time left', 'impact', 'previous', 'consensus', 'actual'))
        vals = cells[i + 1:]
        if len(vals) >= n:
            a = vals[n - 1].strip()
            if a and re.search(r'\d', a):
                out.append((p, title, a))
    return out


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

    # released figures for US events, matched to the calendar by time (within 90 min) and name
    try:
        acts = mfx_actuals()
        got = 0
        for c in cal:
            if c['c'] != 'USD':
                continue
            ct = dt.datetime.fromisoformat(c['t'].replace('Z', '+00:00'))
            if ct > now:
                continue
            ce, best = norm_ev(c['e']), None
            for p, title, a in acts:
                if abs((p - ct).total_seconds()) > 5400:
                    continue
                j = match_score(ce, norm_ev(title))
                if j is not None and (best is None or j > best[0]):
                    best = (j, a)
            if best:
                c['a'] = best[1]
                got += 1
                print('  actual', c['t'], c['e'], '=', best[1])
        print('actuals from Myfxbook', got, 'of', len(acts), 'US items with figures')
    except Exception as e:
        print('Myfxbook calendar failed', e)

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
    auto = 0
    for n in news:
        if n.get('tl') not in ('B', 'R'):
            g = auto_tilt(n['t'])
            if g:
                n['tl'] = g
                n['ta'] = 1
                auto += 1
    print('auto-tagged headlines', auto)

    os.makedirs(os.path.join(out, 'data'), exist_ok=True)
    json.dump({'news': news, 'cal': cal, 'calAt': cal_at, 'at': iso(now)},
              open(os.path.join(out, 'data/data.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f'{added} new headlines, {len(news)} kept, {len(cal)} calendar events')
    day = now.strftime('%Y-%m-%d')
    for c in cal:
        if c['c'] == 'USD' and c['i'] in ('H', 'M') and c['t'].startswith(day):
            print('  today', c['t'], c['e'], 'f', c.get('f'), 'a', c.get('a'))
    print('  tagged', sum(1 for n in news if n.get('tl')), 'of', len(news), 'auto', sum(1 for n in news if n.get('ta')))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
