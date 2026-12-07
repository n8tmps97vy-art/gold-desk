"""Push a phone alert (via ntfy) about 20 minutes before each big gold-moving US event.

Runs in GitHub Actions after update.py. Needs the NTFY_TOPIC secret; does nothing without it.
Remembers what it sent in site/data/sent.json (read back from the live site next run).
Only alerts between 07:00 and 22:00 UK time.
"""
import json, os, sys, urllib.request, datetime as dt
from zoneinfo import ZoneInfo

UK = ZoneInfo('Europe/London')
LEAD_MIN, LEAD_MAX = 5, 25  # alert when the event is 5-25 minutes away


def rx(e):
    import re
    t = e['e']
    if re.search(r'Interest Rate Decision|Federal Funds Rate|FOMC Statement|FOMC Economic Projections|FOMC Press', t):
        return 'Hawkish usually weighs on gold; dovish usually lifts it.'
    if re.search(r'Unemployment|Claims|Jobless', t, re.I):
        return 'Higher than forecast usually lifts gold.'
    return 'Higher than forecast usually weighs on gold (stronger dollar).'


def main(site, out):
    topic = os.environ.get('NTFY_TOPIC', '').strip()
    if not topic:
        print('no NTFY_TOPIC, skipping alerts')
        return
    sent = []
    url = os.environ.get('PAGES_URL', '').rstrip('/')
    try:
        with urllib.request.urlopen(url + '/data/sent.json', timeout=15) as r:
            sent = json.loads(r.read())
    except Exception:
        pass
    data = json.load(open(os.path.join(out, 'data/data.json')))
    gold = json.load(open(os.path.join(site, 'data/gold.json')))
    now = dt.datetime.now(dt.timezone.utc)
    uk_now = now.astimezone(UK)
    msgs = []
    tp = os.path.join(site, 'data/alert-test.json')
    if os.path.exists(tp):
        tid = 'test-' + str(json.load(open(tp)).get('id', ''))
        if tid not in sent:
            msgs.append(('Gold Desk test alert', 'Push alerts are working. You will get one about 20 minutes before each big US event, 7 am to 10 pm UK.', tid))
    for e in data.get('cal', []):
        if e.get('c') != 'USD' or e.get('i') != 'H':
            continue
        t = dt.datetime.fromisoformat(e['t'].replace('Z', '+00:00'))
        mins = (t - now).total_seconds() / 60
        key = e['t'] + '|' + e['e']
        if not (LEAD_MIN <= mins <= LEAD_MAX) or key in sent or not (7 <= uk_now.hour < 22):
            continue
        fp = ' · '.join(x for x in [('Forecast ' + e['f']) if e.get('f') else '', ('Previous ' + e['p']) if e.get('p') else ''] if x)
        body = f"{t.astimezone(UK):%H:%M} UK (in {round(mins)} min)\n{fp}\n{rx(e)}\nAI bias: {gold.get('bias', '')}"
        msgs.append((f"USD {e['e']}", body, key))
    for title, body, key in msgs:
        req = urllib.request.Request('https://ntfy.sh/' + topic, data=body.encode(), method='POST',
                                     headers={'Title': title.encode('ascii','ignore').decode(), 'Priority': 'high', 'Tags': 'bell,moneybag',
                                              'Click': url + '/#calendar'})
        try:
            urllib.request.urlopen(req, timeout=15).read()
            sent.append(key)
            print('sent', title)
        except Exception as ex:
            print('send failed', title, ex)
    json.dump(sent[-200:], open(os.path.join(out, 'data/sent.json'), 'w'))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
