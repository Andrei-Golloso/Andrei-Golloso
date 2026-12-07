#!/usr/bin/env python3
"""Build assets/terminal.svg from assets/terminal.template.svg.
 - injects the GitHub-style "git activity" panel (last 26 weeks, live data from GitHub GraphQL)
 - injects assets/sonic-devil-small.gif as Base64 where the template has PASTE_SONIC_GIF_BASE64_HERE
No third-party dependencies.  Usage: python3 scripts/update_contributions.py [--demo|--empty]
"""
import argparse, base64, datetime as dt, json, os, pathlib, urllib.request
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

LOGIN = 'Andrei-Golloso'
ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / 'assets/terminal.template.svg'
OUTPUT = ROOT / 'assets/terminal.svg'
GIF = ROOT / 'assets/sonic-devil-small.gif'
PH_GIF = 'PASTE_SONIC_GIF_BASE64_HERE'
PH_PANEL = '<!--CONTRIBUTION_PANEL-->'
COLORS = ['#0f172a', '#164e63', '#0e7490', '#22d3ee', '#a5f3fc']
LEVELS = {k: i for i, k in enumerate(('NONE', 'FIRST_QUARTILE', 'SECOND_QUARTILE', 'THIRD_QUARTILE', 'FOURTH_QUARTILE'))}
CY, MU = '#22d3ee', '#94a3b8'


def fetch():
    token = os.environ.get('CONTRIBUTIONS_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if not token:
        raise RuntimeError('No GitHub API token supplied')
    query = ('query($login:String!){user(login:$login){contributionsCollection{contributionCalendar'
             '{totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}}}}')
    req = urllib.request.Request('https://api.github.com/graphql',
        data=json.dumps({'query': query, 'variables': {'login': LOGIN}}).encode(),
        headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json',
                 'User-Agent': 'andrei-golloso-terminal-calendar'})
    with urllib.request.urlopen(req, timeout=45) as r:
        payload = json.load(r)
    if payload.get('errors'):
        raise RuntimeError('GitHub GraphQL: ' + str(payload['errors']))
    return payload['data']['user']['contributionsCollection']['contributionCalendar']


def render_panel(calendar=None, demo=False):
    out = ['<g id="contribution-panel">', '<rect x="704" y="99" width="174" height="419" rx="9" fill="#0b1120" stroke="#1e293b"/>']
    def text(x, y, s, color='#f8fafc', size=11, bold=False, anchor='start'):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(str(s))}</text>')
    text(716, 120, '$ git activity', CY, 13, True)
    text(716, 146, calendar['totalContributions'] if calendar else '--', CY, 25, True)
    text(716, 161, 'contributions / year', MU, 10)
    text(716, 179, 'LAST 26 WEEKS', MU, 10, True)
    weeks = calendar['weeks'][-26:] if calendar else []
    weeks = [None] * (26 - len(weeks)) + weeks
    for i, c in enumerate('SMTWTFS'):
        text(771 + i * 13, 195, c, MU, 9, anchor='middle')
    for row, week in enumerate(weeks):
        y = 202 + row * 10
        days = {d['weekday']: d for d in week['contributionDays']} if week else {}
        if week and row % 4 == 0 and days:
            date = dt.date.fromisoformat(min(d['date'] for d in days.values()))
            text(716, y + 8, date.strftime('%b %d'), MU, 9)
        for col in range(7):
            d = days.get(col)
            fill = COLORS[LEVELS[d['contributionLevel']]] if d else '#0b1120'
            stroke = '#1e293b' if not d else fill
            title = f"{d['date']}: {d['contributionCount']} contributions" if d else 'No data'
            out.append(f'<rect x="{767 + col * 13}" y="{y}" width="9" height="8" rx="1.5" fill="{fill}" stroke="{stroke}" stroke-width=".6"><title>{escape(title)}</title></rect>')
    text(716, 479, 'Less', MU, 10)
    for i, c in enumerate(COLORS):
        out.append(f'<rect x="{752 + i * 13}" y="470" width="10" height="10" rx="2" fill="{c}"/>')
    text(865, 479, 'More', MU, 10, anchor='end')
    status = 'DEMO / SAMPLE DATA' if demo else ('AUTO-SYNC / 6H' if calendar else 'AWAITING FIRST SYNC')
    out.append(f'<circle cx="720" cy="500" r="3" fill="{CY}"><animate attributeName="opacity" values="1;.4;1" dur="2.8s" repeatCount="indefinite"/></circle>')
    text(730, 504, status, MU, 9)
    out.append('</g>')
    return ''.join(out)


def build(calendar=None, demo=False):
    svg = TEMPLATE.read_text(encoding='utf-8').replace(PH_PANEL, render_panel(calendar, demo))
    if GIF.exists():
        svg = svg.replace(PH_GIF, base64.b64encode(GIF.read_bytes()).decode())
    ET.fromstring(svg)
    return svg


def sample():
    import random
    r = random.Random(42)
    today = dt.date.today()
    start = today - dt.timedelta(days=(today.weekday() + 1) % 7 + 25 * 7)
    weeks = []
    for i in range(26):
        days = []
        for j in range(7):
            day = start + dt.timedelta(days=i * 7 + j)
            if day > today:
                continue
            lvl = r.choices(range(5), [50, 25, 15, 7, 3])[0]
            days.append({'date': day.isoformat(), 'weekday': j, 'contributionCount': [0, 1, 3, 6, 10][lvl], 'contributionLevel': list(LEVELS)[lvl]})
        weeks.append({'contributionDays': days})
    return {'totalContributions': sum(d['contributionCount'] for w in weeks for d in w['contributionDays']), 'weeks': weeks}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--empty', action='store_true'); ap.add_argument('--demo', action='store_true')
    ap.add_argument('--output', type=pathlib.Path, default=OUTPUT)
    a = ap.parse_args()
    data = None if a.empty else sample() if a.demo else fetch()
    a.output.write_text(build(data, a.demo), encoding='utf-8')
    print('wrote', a.output)
