"""Phone alerts (via the free ntfy app) about 20 minutes before each big gold-moving US event.

Runs in GitHub Actions after update.py. Needs the NTFY_TOPIC secret; does nothing without it.

GitHub's 5-minute schedule really runs only every 1-2 hours, so this script does not wait for
the right minute. Each run it hands ntfy.sh every upcoming alert for the next ~3 days, with an
"At" time; ntfy delivers each one on time by itself. Events at the same minute share one alert.
Remembers what it handed over in site/data/sent.json (read back from the live site next run).
Only alerts between 07:00 and 22:00 UK time.
"""
import json, os, re, sys, urllib.request, datetime as dt
from zoneinfo import ZoneInfo

UK = ZoneInfo('Europe/London')
LEAD = dt.timedelta(minutes=20)      # alert this long before the event
HORIZON = dt.timedelta(hours=70)     # ntfy.sh holds scheduled messages for up to 3 days
MIN_AHEAD = dt.timedelta(minutes=2)  # too late to bother below this


def note(name):
    if re.search(r'Interest Rate|Federal Funds Rate|FOMC', name):
        return 'Hawkish usually weighs on gold; dovish usually lifts it.'
    if re.search(r'Unemployment|Claims|Jobless', name, re.I):
        return 'Higher than forecast usually lifts gold.'
    return 'Higher than forecast usually weighs on gold (stronger dollar).'


def post(topic, title, body, click, at=None):
    h = {'Title': title.encode('ascii', 'ignore').decode(), 'Priority': 'high',
         'Tags': 'bell,moneybag', 'Click': click}
    if at:
        h['At'] = str(int(at.timestamp()))
    req = urllib.request.Request('https://ntfy.sh/' + topic, data=body.encode(), method='POST', headers=h)
    urllib.request.urlopen(req, timeout=15).read()


def main(site, out):
    topic = os.environ.get('NTFY_TOPIC', '').strip()
    url = os.environ.get('PAGES_URL', '').rstrip('/')
    sent = []
    try:
        with urllib.request.urlopen(url + '/data/sent.json', timeout=15) as r:
            sent = json.loads(r.read())
    except Exception:
        pass
    if not topic:
        print('no NTFY_TOPIC, skipping alerts')
        json.dump(sent, open(os.path.join(out, 'data/sent.json'), 'w'))
        return
    now = dt.datetime.now(dt.timezone.utc)
    click = url + '/#calendar'

    tp = os.path.join(site, 'data/alert-test.json')
    if os.path.exists(tp):
        tid = 'test-' + str(json.load(open(tp)).get('id', ''))
        if tid not in sent:
            try:
                post(topic, 'Gold Desk test alert',
                     'Alerts are working. You will get one about 20 minutes before each big US event '
                     '(CPI, jobs, Fed and similar), 7 am to 10 pm UK.', click)
                sent.append(tid)
                print('sent test')
            except Exception as ex:
                print('test failed', ex)

    data = json.load(open(os.path.join(out, 'data/data.json')))
    groups = {}
    for e in data.get('cal', []):
        if e.get('c') == 'USD' and e.get('i') == 'H' and not e.get('a'):
            groups.setdefault(e['t'], []).append(e)
    for t_iso, evs in sorted(groups.items()):
        t = dt.datetime.fromisoformat(t_iso.replace('Z', '+00:00'))
        key = 'pre|' + t_iso
        if key in sent or t - now < MIN_AHEAD or t - now > HORIZON:
            continue
        at = t - LEAD
        if not (7 <= at.astimezone(UK).hour < 22):
            continue
        names = [e['e'] for e in evs]
        now_send = at - now <= dt.timedelta(minutes=1)
        mins = round((t - now).total_seconds() / 60) if now_send else 20
        lines = [f"{t.astimezone(UK):%H:%M} UK (in {mins} min)"]
        for e in evs[:5]:
            fp = ', '.join(x for x in [('forecast ' + e['f']) if e.get('f') else '',
                                       ('previous ' + e['p']) if e.get('p') else ''] if x)
            lines.append(f"{e['e']}" + (f": {fp}" if fp else ''))
        lines.append(note(' '.join(names)))
        title = 'USD ' + names[0] + (f' +{len(names) - 1} more' if len(names) > 1 else '') + ' soon'
        try:
            post(topic, title, '\n'.join(lines), click, None if now_send else at)
            sent.append(key)
            print('scheduled', title, at.isoformat())
        except Exception as ex:
            print('send failed', title, ex)
    json.dump(sent[-300:], open(os.path.join(out, 'data/sent.json'), 'w'))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
