"""Write _data/github.json for the /hi2/ GitHub page.

Counts commits authored by USER on the default branch of every public,
non-fork repo the account owns (bot commits, like the Strava/Duolingo
data updates, aren't authored by USER, so they're left out):
- days: commits per day over the last year (the contribution-style graph)
- total_this_year: commits so far this calendar year (shown on the page)
- total_all_time: every such commit, ever
- member_since: the year the GitHub account was created
(GitHub's own contribution calendar reports 0 for this account, so it
isn't used.)

Needs GH_TOKEN in the environment (the workflow's GITHUB_TOKEN is enough:
everything read here is public). On any API failure it keeps the existing
file rather than writing partial data.
"""
import datetime, json, os, sys, urllib.error, urllib.request
from zoneinfo import ZoneInfo

USER = 'justinpocta'
TZ = ZoneInfo('America/New_York')
OUT = '_data/github.json'
TOKEN = os.environ.get('GH_TOKEN', '')


def get(url):
    req = urllib.request.Request(url, headers={
        'Accept': 'application/vnd.github+json',
        'Authorization': 'Bearer ' + TOKEN,
        'User-Agent': 'github-activity-script',
    })
    with urllib.request.urlopen(req) as r:
        link = r.headers.get('Link', '')
        data = json.load(r)
    nxt = None
    for part in link.split(','):
        if 'rel="next"' in part:
            nxt = part[part.index('<') + 1:part.index('>')]
    return data, nxt


def get_all(url):
    out = []
    while url:
        page, url = get(url)
        out.extend(page)
    return out


today = datetime.datetime.now(TZ).date()
# 53 calendar columns ending this week, starting on a Sunday (like GitHub).
start = today - datetime.timedelta(days=(today.weekday() + 1) % 7 + 52 * 7)
since = datetime.datetime.combine(start, datetime.time(), TZ).astimezone(datetime.timezone.utc)

try:
    user, _ = get(f'https://api.github.com/users/{USER}')
    member_since = int(user['created_at'][:4])
    repos = get_all(f'https://api.github.com/users/{USER}/repos?type=owner&per_page=100')
    days = {}
    total_all_time = 0
    for repo in repos:
        if repo.get('fork') or repo.get('private'):
            continue
        try:
            commits = get_all(
                f"https://api.github.com/repos/{repo['full_name']}/commits?author={USER}&per_page=100")
        except urllib.error.HTTPError as e:
            if e.code == 409:  # empty repo
                continue
            raise
        total_all_time += len(commits)
        for c in commits:
            when = datetime.datetime.fromisoformat(c['commit']['author']['date'].replace('Z', '+00:00'))
            d = when.astimezone(TZ).date()
            if start <= d <= today:
                days[d.isoformat()] = days.get(d.isoformat(), 0) + 1
except Exception as e:  # keep the last good data
    print(f'GitHub API failed, keeping existing {OUT}: {e}')
    sys.exit(0)

out = {
    'user': USER,
    'start': start.isoformat(),
    'end': today.isoformat(),
    'total': sum(days.values()),
    'total_this_year': sum(v for k, v in days.items() if k.startswith(str(today.year))),
    'total_all_time': total_all_time,
    'member_since': member_since,
    'days': dict(sorted(days.items())),
}
with open(OUT, 'w') as f:
    json.dump(out, f, indent=2)
    f.write('\n')
print(f"{out['total']} commits on {len(days)} days, {out['start']} to {out['end']}; "
      f"{total_all_time} all time; member since {member_since}")
