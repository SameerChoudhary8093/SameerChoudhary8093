"""Build dated GitHub profile graphics using GitHub Actions' repository token."""
import calendar
import datetime as dt
import json
import subprocess
from collections import Counter
from html import escape
from pathlib import Path
from xml.etree import ElementTree

user = 'SameerChoudhary8093'
today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
out = Path('years')
out.mkdir(exist_ok=True)
years = list(range(2023, today.year + 1))
base = f'https://github.com/{user}'
query = """query($start:DateTime!, $end:DateTime!) {
 user(login:"SameerChoudhary8093") {
  contributionsCollection(from:$start,to:$end) {
   restrictedContributionsCount
   totalCommitContributions totalPullRequestContributions
   totalIssueContributions totalPullRequestReviewContributions
   contributionCalendar {totalContributions weeks {contributionDays {date contributionCount}}}
  }
 }
}"""


def api(*args):
    return json.loads(subprocess.check_output(['gh', 'api', *args]))


def graph(path, height, body):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}"><rect width="960" height="{height}" rx="18" fill="#0d1117"/><g font-family="Arial,sans-serif">{body}</g></svg>'
    ElementTree.fromstring(svg)
    (out / path).write_text(svg)


lime = '#c1fc59'
gray = '#b6c2ce'


def text(x, y, value, size=18, color=gray):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="middle">{escape(str(value))}</text>'


def streak(values):
    best = run = 0
    for count in values:
        run = run + 1 if count else 0
        best = max(run, best)
    return best, run


def draw(year, days, mix):
    first = dt.date(year, 1, 1)
    last = min(today, dt.date(year, 12, 31))
    vals = [days[first + dt.timedelta(days=i)] for i in range((last-first).days+1)]
    months = [sum(v for d, v in days.items() if d.month == m) for m in range(1, 13)]
    best, run = streak(vals)
    print(year, len(vals), sum(vals), best, mix)
    body = text(163, 45, f'{year}   /   {sum(vals):,} contributions', 22, lime)
    body += text(480, 45, f'{sum(v>0 for v in vals)} active days', 20)
    body += text(793, 45, f'{best} days · longest streak', 20)
    for i, n in enumerate(months):
        x = 62+i*76
        h = round(n*128/max(1,max(months)),2)
        if i < last.month:
            body += f'<rect x="{x-22}" y="{218-h}" width="44" height="{h}" rx="5" fill="{lime}"/>'
            body += text(x, 207-h, n, 16)
        body += text(x, 244, calendar.month_abbr[i+1], 16)
    start = first-dt.timedelta(days=(first.weekday()+1)%7)
    route = []
    for w in range(54):
        for row in (range(7) if w%2 == 0 else reversed(range(7))):
            d = start+dt.timedelta(days=7*w+row)
            if d not in days:
                continue
            n = days[d]
            x, y = 27+17*w, 281+17*row
            color = ['#222b35','#0e4429','#006d32','#26a641','#39d353'][sum(n>=a for a in (1,3,6,10))]
            body += f'<rect x="{x}" y="{y}" width="13" height="13" rx="3" fill="{color}"><title>{d} · {n}</title></rect>'
            route.append(f'{x},{y}')
    if len(route)>1:
        for j, color in enumerate(['#8029a8','#af42da','#c65ff0','#e295ff','#f3d6ff']):
            body += f'<rect width="13" height="13" rx="4" fill="{color}"><animateMotion dur="{max(3,len(route)*.08):.2f}s" begin="-{1+j*.08:.2f}s" repeatCount="indefinite" path="M{" L".join(route)}"/></rect>'
    body += text(480, 440, f'GitHub activity through {last:%d %b %Y}', 16)
    graph(f'{year}.svg', 467, body)
    # Axes are proportional to the four GitHub contribution categories.
    a,b,c,d = [round(n*100/max(1,sum(mix))) for n in mix]
    body = '<path stroke="#546272" d="M615 25V230 M660 128H906 M782 55V201"/>'
    body += f'<polygon points="{782-a},128 782,{128+b*.7} {782+c},128 782,{128-d*.7}" fill="#1c633a" stroke="#42dd82" stroke-width="3"/>'
    for x,y,label in [(684,112,f'Commits {a}%'),(782,223,f'PRs {b}%'),(894,112,f'Issues {c}%'),(782,40,f'Reviews {d}%')]:
        body += text(x,y,label,15)
    for i, label in enumerate(['Commits','Pull requests','Issues','Code reviews']):
        x,y = 155+300*(i%2), 73+108*(i//2)
        body += text(x,y,mix[i],36,lime)+text(x,y+30,label)
    graph(f'{year}-mix.svg',255,body)


all_days = {}
private_counts = {}
for year in years:
    result = api('graphql','-f','query='+query,'-f',f'start={year}-01-01T00:00:00Z','-f',f'end={year}-12-31T23:59:59Z')
    obj = result['data']['user']['contributionsCollection']
    private_counts[year] = obj["restrictedContributionsCount"]
    days = {dt.date.fromisoformat(d['date']):d['contributionCount'] for w in obj['contributionCalendar']['weeks'] for d in w['contributionDays'] if d['date'].startswith(str(year)) and d['date']<=str(today)}
    if sum(days.values()) != obj['contributionCalendar']['totalContributions']:
        raise ValueError(f"Incomplete daily contribution data for {year}")
    mix = [obj['total'+kind+'Contributions'] for kind in ['Commit','PullRequest','Issue','PullRequestReview']]
    draw(year,days,mix)
    all_days.update(days)

repos = api(f'users/{user}/repos?type=owner&per_page=100','--paginate','--slurp')
langs = Counter(r['language'] for page in repos for r in page if r['language'] and not r['fork'] and not r['private'])
best, run = streak([all_days[k] for k in sorted(all_days)])
year_total = sum(v for date,v in all_days.items() if date.year == today.year)
scope = 'Public + anonymized private contributions' if any(private_counts.values()) else 'Public contributions'
body = text(480,40,scope,22)
for x,n,label in [(120,year_total,str(today.year)+' to date'),(360,sum(all_days.values()),'Since Sep 2023'),(600,run,'Current streak · days'),(840,best,'Best streak · days')]:
    body += text(x,108,n,44,lime)+text(x,146,label)
body += text(480,192, 'Through '+today.strftime('%d %b %Y'), 15)
graph('summary.svg',215,body)
body = text(480,42,'Primary languages · public repositories excluding forks',20)
for i,(lang,n) in enumerate(sorted(langs.items(),key=lambda a:(-a[1],a[0]))):
    y=86+i*36
    body += text(140,y,lang,16)+text(877,y,n,17)
    body += f'<rect x="266" y="{y-13}" width="{550*n/max(langs.values()):.1f}" height="13" rx="5" fill="{lime}"/>'
graph('languages.svg',110+36*len(langs),body)

nav = '   ·   '.join(f'[{y}]({base}/{user}/blob/main/years/{y}.md)' for y in reversed(years))
for y in years:
    (out/f'{y}.md').write_text(f"""# Sameer Choudhary · {y}

{nav}

![Monthly activity and animated contribution calendar]({y}.svg?v={sum(v for d,v in all_days.items() if d.year == y)})

The breakdown below excludes contributions whose type GitHub keeps private.

![Contribution types]({y}-mix.svg)

[Explore {y} on GitHub]({base}?tab=overview&from={y}-12-01&to={y}-12-31) · [Back to profile]({base})
""")
section = f"""## GitHub statistics

**Explore by year**   {nav}

![Year-to-date and lifetime contributions, current and best streaks](years/summary.svg?v={year_total}-{sum(all_days.values())})

[![Monthly contributions and animated snake](years/{today.year}.svg?v={year_total})]({base}/{user}/blob/main/years/{today.year}.md)

The breakdown below excludes contributions whose type GitHub keeps private.

![Contribution types for {today.year}](years/{today.year}-mix.svg?v={year_total})

![Primary languages](years/languages.svg)

Scheduled to refresh every six hours from GitHub’s contribution calendar. [Latest refresh]({base}/{user}/actions/workflows/activity.yml)
"""
path = Path('README.md')
a,b = '<!-- activity:start -->','<!-- activity:end -->'
s = path.read_text()
assert s.count(a)==s.count(b)==1
path.write_text(s.split(a)[0]+a+'\n'+section+b+s.split(b)[1])
