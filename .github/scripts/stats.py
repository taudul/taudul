"""Renders a CRT/VHS-style contribution stats card (total + streaks) as SVG.

Reads the public contribution calendar via the GitHub GraphQL API, so private
contributions are counted when "Include private contributions" is enabled.
Usage: GITHUB_TOKEN=... python stats.py <login> <out.svg>   (or --demo)
"""
import base64, datetime as dt, json, os, pathlib, sys, urllib.request

HERE = pathlib.Path(__file__).parent
GREY, WHITE, TEAL, RED = "#a0a0a0", "#ffffff", "#02b7b6", "#b70202"


def gql(query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        out = json.load(r)
    if "errors" in out:
        raise SystemExit(f"GraphQL error: {out['errors']}")
    return out["data"]


def fetch_days(login):
    created = gql("query($l:String!){user(login:$l){createdAt}}", {"l": login})["user"]["createdAt"]
    start = dt.datetime.fromisoformat(created.replace("Z", "+00:00")).date()
    today = dt.datetime.now(dt.timezone.utc).date()
    q = """query($l:String!,$f:DateTime!,$t:DateTime!){user(login:$l){
      contributionsCollection(from:$f,to:$t){contributionCalendar{
        weeks{contributionDays{date contributionCount}}}}}}"""
    days = {}
    for year in range(start.year, today.year + 1):
        f = max(start, dt.date(year, 1, 1))
        t = min(today, dt.date(year, 12, 31))
        data = gql(q, {"l": login, "f": f"{f}T00:00:00Z", "t": f"{t}T23:59:59Z"})
        for w in data["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                days[d["date"]] = d["contributionCount"]
    return dict(sorted(days.items())), start, today


def stats(days, today):
    total = sum(days.values())
    longest, run, run_start, best = 0, 0, None, (None, None)
    for date, n in days.items():
        if n > 0:
            run_start = date if run == 0 else run_start
            run += 1
            if run > longest:
                longest, best = run, (run_start, date)
        else:
            run = 0
    # current streak: today may still be empty without breaking the streak
    cur, d = 0, today
    if days.get(str(d), 0) == 0:
        d -= dt.timedelta(days=1)
    end = d
    while days.get(str(d), 0) > 0:
        cur += 1
        d -= dt.timedelta(days=1)
    cur_range = (str(d + dt.timedelta(days=1)), str(end)) if cur else (None, None)
    return total, (cur, cur_range), (longest, best)


def fmt(r):
    a, b = r
    if not a:
        return "NO SIGNAL"
    f = lambda s: dt.date.fromisoformat(s).strftime("%b %d").upper()
    return f(a) if a == b else f"{f(a)} - {f(b)}"


def aberrated(text, x, y, size, anchor="middle"):
    jr = '<animateTransform attributeName="transform" type="translate" values="-2 0;-3 1;-2 0;-5 0;-2 0" keyTimes="0;0.3;0.5;0.52;1" dur="2.7s" repeatCount="indefinite"/>'
    jt = jr.replace("-2 0;-3 1;-2 0;-5 0;-2 0", "2 0;3 -1;2 0;5 0;2 0")
    return f"""
    <g opacity="0.5"><g>{jr}<text x="{x}" y="{y}" font-size="{size}" fill="{RED}" text-anchor="{anchor}">{text}</text></g></g>
    <g opacity="0.5"><g>{jt}<text x="{x}" y="{y}" font-size="{size}" fill="{TEAL}" text-anchor="{anchor}">{text}</text></g></g>
    <text x="{x}" y="{y}" font-size="{size}" fill="{WHITE}" text-anchor="{anchor}">{text}</text>"""


def render(total, first, cur, longest, today):
    font = base64.b64encode((HERE / "VCROSDMono.woff2").read_bytes()).decode()
    W, H = 1200, 300
    cols = [
        (200, f"{total}", "TOTAL CONTRIBUTIONS", f"{first.strftime('%b %d %Y').upper()} - PRESENT"),
        (600, f"{cur[0]}", "CURRENT STREAK", fmt(cur[1])),
        (1000, f"{longest[0]}", "LONGEST STREAK", fmt(longest[1])),
    ]
    body = ""
    for x, num, label, sub in cols:
        body += aberrated(num, x, 150, 84)
        body += f'<text x="{x}" y="200" font-size="24" fill="{TEAL if label == "CURRENT STREAK" else GREY}" text-anchor="middle">{label}</text>'
        body += f'<text x="{x}" y="234" font-size="18" fill="#5a5a5a" text-anchor="middle">{sub}</text>'
    # live meter under current streak
    body += f'<rect x="520" y="170" width="160" height="4" fill="{TEAL}" opacity="0.35"><animate attributeName="width" values="20;160;90;140;20" dur="2.2s" repeatCount="indefinite"/></rect>'
    divs = "".join(f'<rect x="{x}" y="70" width="2" height="180" fill="#2a2a2a"/>' for x in (400, 800))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <defs>
    <style>
      @font-face {{ font-family: 'VCR'; src: url(data:font/woff2;base64,{font}) format('woff2'); }}
      text {{ font-family: 'VCR', 'Courier New', monospace; text-transform: uppercase; }}
    </style>
    <filter id="noise" x="0" y="0" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="1" seed="1">
        <animate attributeName="seed" values="1;7;3;9;5;2;8;4" dur="0.4s" calcMode="discrete" repeatCount="indefinite"/>
      </feTurbulence>
      <feColorMatrix type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 0.6 -0.22"/>
    </filter>
    <pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="2" fill="#000" opacity="0.45"/></pattern>
    <radialGradient id="vig" cx="50%" cy="50%" r="75%"><stop offset="55%" stop-color="#000" stop-opacity="0"/><stop offset="100%" stop-color="#000" stop-opacity="0.85"/></radialGradient>
    <linearGradient id="band" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="0.5" stop-color="#fff" stop-opacity="0.1"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <clipPath id="screen"><rect width="{W}" height="{H}" rx="18"/></clipPath>
  </defs>
  <g clip-path="url(#screen)">
    <rect width="{W}" height="{H}" fill="#050505"/>
    <text x="40" y="46" font-size="20" fill="{GREY}">SIGNAL METER</text>
    <circle cx="{W - 100}" cy="39" r="7" fill="{RED}"><animate attributeName="opacity" values="1;0" dur="1.4s" calcMode="discrete" repeatCount="indefinite"/></circle>
    <text x="{W - 40}" y="46" font-size="20" fill="{GREY}" text-anchor="end">LIVE</text>
    {divs}{body}
    <text x="40" y="{H - 24}" font-size="16" fill="#3f3f3f">LAST SYNC {today.strftime('%b %d %Y').upper()} UTC</text>
    <rect width="{W}" height="{H}" filter="url(#noise)"/>
    <rect width="{W}" height="{H}" fill="url(#scan)"/>
    <rect x="0" y="-60" width="{W}" height="46" fill="url(#band)"><animate attributeName="y" values="-60;{H + 20}" dur="7s" repeatCount="indefinite"/></rect>
    <rect width="{W}" height="{H}" fill="url(#vig)"/>
  </g>
</svg>"""


if __name__ == "__main__":
    if sys.argv[1] == "--demo":
        today = dt.date(2026, 12, 7)
        days = {str(today - dt.timedelta(days=i)): (i % 7 != 3) * (i % 5) for i in range(200)}
        days = dict(sorted(days.items()))
        first, out = dt.date(2026, 4, 14), sys.argv[2]
    else:
        days, first, today = fetch_days(sys.argv[1])
        out = sys.argv[2]
    total, cur, longest = stats(days, today)
    pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(out).write_text(render(total, first, cur, longest, today))
    print(f"total={total} current={cur} longest={longest}")
