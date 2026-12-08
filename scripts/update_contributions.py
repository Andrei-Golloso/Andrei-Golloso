#!/usr/bin/env python3
"""Build assets/terminal.svg (heatmap + avatar) and assets/github-stats.svg (stats + top languages).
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


# ---------------------------------------------------------------- GitHub stats + top languages card
STATS_OUTPUT = ROOT / 'assets/github-stats.svg'
STATS_DEFAULT = {  # shown until the first successful sync
    'name': 'Andrei B. Golloso', 'stars': 1, 'commits': 34, 'prs': 0, 'issues': 0, 'contributed': 0, 'reviews': 0, 'followers': 0,
    'langs': [('Java', 61.69, '#b07219'), ('C', 38.31, '#555555')]}
FONT = "'JetBrains Mono','Fira Code',Consolas,Menlo,'DejaVu Sans Mono',monospace"


def fetch_stats():
    token = os.environ.get('CONTRIBUTIONS_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if not token:
        raise RuntimeError('No GitHub API token supplied')
    query = ('query($login:String!){user(login:$login){name followers{totalCount} contributionsCollection{totalCommitContributions '
             'restrictedContributionsCount totalPullRequestContributions totalIssueContributions totalPullRequestReviewContributions '
             'totalRepositoryContributions} repositories(first:100, ownerAffiliations:OWNER, isFork:false){nodes{stargazerCount '
             'languages(first:10, orderBy:{field:SIZE, direction:DESC}){edges{size node{name color}}}}}}}')
    req = urllib.request.Request('https://api.github.com/graphql',
        data=json.dumps({'query': query, 'variables': {'login': LOGIN}}).encode(),
        headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json', 'User-Agent': 'andrei-golloso-stats'})
    with urllib.request.urlopen(req, timeout=45) as r:
        payload = json.load(r)
    if payload.get('errors'):
        raise RuntimeError('GitHub GraphQL: ' + str(payload['errors']))
    u = payload['data']['user']; c = u['contributionsCollection']
    langs = {}
    for repo in u['repositories']['nodes']:
        for e in repo['languages']['edges']:
            n = e['node']; cur = langs.setdefault(n['name'], [0, n['color'] or '#94a3b8']); cur[0] += e['size']
    total = sum(v[0] for v in langs.values()) or 1
    top = sorted(((k, v[0] * 100 / total, v[1]) for k, v in langs.items()), key=lambda x: -x[1])[:6]
    return {'name': u['name'] or LOGIN, 'stars': sum(r['stargazerCount'] for r in u['repositories']['nodes']),
            'commits': c['totalCommitContributions'] + c['restrictedContributionsCount'], 'prs': c['totalPullRequestContributions'],
            'issues': c['totalIssueContributions'], 'contributed': c['totalRepositoryContributions'],
            'reviews': c['totalPullRequestReviewContributions'], 'followers': u['followers']['totalCount'], 'langs': top}


def rank_of(d):
    """Same weighting idea as github-readme-stats: returns (grade, ring fraction)."""
    exp = lambda x: 1 - 2 ** -x
    logn = lambda x: x / (1 + x)
    tw = 2 + 3 + 1 + 1 + 4 + 1
    pct = 100 * (1 - (2 * exp(d['commits'] / 250) + 3 * exp(d['prs'] / 50) + exp(d['issues'] / 25) + exp(d['reviews'] / 2)
                      + 4 * logn(d['stars'] / 50) + logn(d['followers'] / 10)) / tw)
    for lim, g in ((1, 'S'), (12.5, 'A+'), (25, 'A'), (37.5, 'A-'), (50, 'B+'), (62.5, 'B'), (75, 'B-'), (87.5, 'C+'), (100, 'C')):
        if pct <= lim:
            return g, max(.04, 1 - pct / 100)
    return 'C', .04


def render_stats(d=None):
    import math
    d = d or STATS_DEFAULT
    W, H = 900, 196
    o = [f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}" font-size="13">']
    def text(x, y, s, fill='#f8fafc', size=13, bold=False, anchor='start'):
        o.append(f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(str(s))}</text>')
    o.append(f'<rect x=".5" y=".5" width="449" height="{H-1}" rx="10" fill="#0b1120" stroke="#1e293b"/>')
    text(28, 42, f"{d['name']}'s GitHub Stats", CY, 17, True)
    rows = [('Total Stars Earned:', d['stars']), ('Total Commits (last year):', d['commits']), ('Total PRs:', d['prs']),
            ('Total Issues:', d['issues']), ('Contributed to (last year):', d['contributed'])]
    for i, (k, v) in enumerate(rows):
        y = 78 + i * 26
        text(28, y, k, '#f8fafc', 13, True); text(258, y, v, '#f8fafc', 13, True)
    grade, frac = rank_of(d); r = 44; c = 2 * math.pi * r; cx, cy = 372, 112
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#164e63" stroke-opacity=".5" stroke-width="7"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{CY}" stroke-width="7" stroke-linecap="round" stroke-dasharray="{c*frac:.1f} {c:.1f}" transform="rotate(-90 {cx} {cy})"/>')
    text(cx, cy + 9, grade, '#f8fafc', 28, True, 'middle')
    # languages
    o.append(f'<rect x="462.5" y=".5" width="437" height="{H-1}" rx="10" fill="#0b1120" stroke="#1e293b"/>')
    text(490, 46, 'Most Used Languages', CY, 22, True)
    langs = d['langs'][:6]; rowsn = max(1, math.ceil(len(langs) / 2)); shift = (3 - rowsn) * 13
    x = 490.0; bw = 382.0
    o.append('<clipPath id="lb"><rect x="490" y="%d" width="382" height="12" rx="6"/></clipPath><g clip-path="url(#lb)">' % (84 + shift))
    tot = sum(l[1] for l in langs) or 1
    for n, p, col in langs:
        w = bw * p / tot; o.append(f'<rect x="{x:.1f}" y="{84+shift}" width="{w+.5:.1f}" height="12" fill="{col}"/>'); x += w
    o.append('</g>')
    for i, (n, p, col) in enumerate(langs):
        cx2 = 490 + (i % 2) * 200; cy2 = 128 + shift + (i // 2) * 28
        o.append(f'<circle cx="{cx2+5}" cy="{cy2-4}" r="5" fill="{col}"/>')
        text(cx2 + 18, cy2, f'{n} {p:.2f}%', '#f8fafc', 13)
    o.append('</svg>\n')
    return ''.join(o)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--empty', action='store_true'); ap.add_argument('--demo', action='store_true')
    ap.add_argument('--output', type=pathlib.Path, default=OUTPUT)
    a = ap.parse_args()
    # Never let --demo/--empty overwrite the real, tracked terminal.svg
    if (a.demo or a.empty) and a.output == OUTPUT:
        a.output = ROOT / 'assets/terminal.preview.svg'
    data = None if a.empty else sample() if a.demo else fetch()
    a.output.write_text(build(data, a.demo), encoding='utf-8')
    print('wrote', a.output)
    stats = None
    if not (a.demo or a.empty):
        try:
            stats = fetch_stats()
        except Exception as e:  # keep the last good / default card instead of failing the whole run
            print('stats sync skipped:', e)
    if stats or not STATS_OUTPUT.exists():
        STATS_OUTPUT.write_text(render_stats(stats), encoding='utf-8')
        print('wrote', STATS_OUTPUT)