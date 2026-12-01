"""Generate self-hosted, animated GitHub stats SVGs for the profile README.

Runs in GitHub Actions with the built-in GITHUB_TOKEN, so the cards never
depend on third-party stat services that go down or hit rate limits.
Writes: assets/stats.svg, assets/activity.svg
"""
import json
import os
import sys
import urllib.request
from datetime import date
from html import escape

USER = os.environ.get("GH_USER", "Kugashanth")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")

LANG_COLORS = {
    "Python": "#3572A5", "Jupyter Notebook": "#DA5B0B", "PHP": "#4F5D95",
    "HTML": "#e34c26", "JavaScript": "#f1e05a", "Java": "#b07219", "CSS": "#663399",
    "Kotlin": "#A97BFF", "R": "#198CE7", "C": "#555555", "TypeScript": "#3178c6",
    "Shell": "#89e051", "Dockerfile": "#384d54",
}

QUERY = """
query($login:String!){
  user(login:$login){
    followers{totalCount}
    repositories(ownerAffiliations:OWNER, isFork:false, first:100, privacy:PUBLIC){
      totalCount
      nodes{ stargazerCount
        languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name color } } } }
    }
    contributionsCollection{
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } }
    }
  }
}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        sys.exit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


STYLE = """
  <style>
    .mono{font-family:'JetBrains Mono','Fira Code',Consolas,'Courier New',monospace}
    .sans{font-family:'Segoe UI',Inter,'Helvetica Neue',Arial,sans-serif}
    .h{fill:#e6edf3;font-size:15px;font-weight:600}
    .sub{fill:#6e7b91;font-size:11px}
    .num{fill:#ffffff;font-size:24px;font-weight:700}
    .lbl{fill:#8b949e;font-size:12px}
    .ln{fill:#c9d1d9;font-size:12px}
    .pct{fill:#8b949e;font-size:12px}
    .in{opacity:0;animation:in .6s ease forwards}
    @keyframes in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
    .bar{transform-box:fill-box;transform-origin:left center;transform:scaleX(0);animation:grow 1s cubic-bezier(.2,.8,.2,1) forwards}
    @keyframes grow{to{transform:scaleX(1)}}
    .draw{stroke-dasharray:2000;stroke-dashoffset:2000;animation:draw 2.2s ease forwards}
    @keyframes draw{to{stroke-dashoffset:0}}
    .dot{animation:pulse 1.6s ease-in-out infinite}
    @keyframes pulse{50%{opacity:.25}}
  </style>"""

DEFS = """
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1220"/><stop offset="1" stop-color="#0d1a2b"/></linearGradient>
    <linearGradient id="acc" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#4f8cff"/><stop offset="1" stop-color="#22c3a6"/></linearGradient>
    <linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4f8cff" stop-opacity=".35"/><stop offset="1" stop-color="#4f8cff" stop-opacity="0"/></linearGradient>
    <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><path d="M24 0H0V24" fill="none" stroke="#1c2a40"/></pattern>
  </defs>"""


def frame(w, h, title, sub, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{DEFS}{STYLE}
  <rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="url(#bg)" stroke="#1f2d44"/>
  <rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="14" fill="url(#grid)" opacity=".4"/>
  <circle class="dot" cx="28" cy="30" r="4" fill="#22c3a6"/>
  <text x="42" y="35" class="sans h">{escape(title)}</text>
  <text x="{w-24}" y="35" text-anchor="end" class="mono sub">{escape(sub)}</text>
  <rect x="24" y="52" width="{w-48}" height="1" fill="url(#acc)" opacity=".5"/>
{body}
</svg>"""


def stats_card(u):
    repos = u["repositories"]
    cc = u["contributionsCollection"]
    stars = sum(n["stargazerCount"] for n in repos["nodes"])
    metrics = [
        ("Contributions (1y)", cc["contributionCalendar"]["totalContributions"]),
        ("Commits (1y)", cc["totalCommitContributions"]),
        ("Public repos", repos["totalCount"]),
        ("Pull requests", cc["totalPullRequestContributions"]),
        ("Stars earned", stars),
        ("Followers", u["followers"]["totalCount"]),
    ]
    body = []
    for i, (lbl, val) in enumerate(metrics):
        col, row = i % 2, i // 2
        x, y = 32 + col * 190, 96 + row * 58
        body.append(
            f'<g class="in" style="animation-delay:{.1 + i * .1:.1f}s">'
            f'<text x="{x}" y="{y}" class="sans num">{val:,}</text>'
            f'<text x="{x}" y="{y + 18}" class="sans lbl">{escape(lbl)}</text></g>'
        )

    # languages by bytes across owned, non-fork public repos
    sizes = {}
    for n in repos["nodes"]:
        for e in n["languages"]["edges"]:
            nm = e["node"]["name"]
            sizes[nm] = sizes.get(nm, 0) + e["size"]
    total = sum(sizes.values()) or 1
    top = sorted(sizes.items(), key=lambda kv: -kv[1])[:6]
    lx = 460
    body.append(f'<text x="{lx}" y="82" class="mono sub">TOP LANGUAGES</text>')
    for i, (nm, sz) in enumerate(top):
        pct = sz / total * 100
        y = 104 + i * 24
        color = LANG_COLORS.get(nm, "#8b949e")
        width = max(4, 300 * pct / 100)
        body.append(
            f'<g class="in" style="animation-delay:{.3 + i * .1:.1f}s">'
            f'<text x="{lx}" y="{y}" class="sans ln">{escape(nm)}</text>'
            f'<text x="{lx + 410}" y="{y}" text-anchor="end" class="mono pct">{pct:.1f}%</text>'
            f'<rect x="{lx + 120}" y="{y - 9}" width="230" height="8" rx="4" fill="#1a2538"/>'
            f'<rect class="bar" style="animation-delay:{.4 + i * .1:.1f}s" x="{lx + 120}" y="{y - 9}" width="{width * 230 / 300:.1f}" height="8" rx="4" fill="{color}"/></g>'
        )
    return frame(900, 260, "GitHub Stats", f"updated {date.today():%d %b %Y}", "\n".join(body))


def activity_card(u):
    days = [d for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    days = days[-60:]
    counts = [d["contributionCount"] for d in days]
    mx = max(counts) or 1
    W, H, L, T, B = 900, 220, 40, 72, 186
    step = (W - L - 30) / max(1, len(counts) - 1)
    pts = [(L + i * step, B - (c / mx) * (B - T)) for i, c in enumerate(counts)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"M{L},{B} L" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f" L{pts[-1][0]:.1f},{B} Z"
    grid = "".join(
        f'<line x1="{L}" x2="{W - 30}" y1="{T + k * (B - T) / 3:.1f}" y2="{T + k * (B - T) / 3:.1f}" stroke="#1c2a40" stroke-dasharray="3 5"/>'
        for k in range(4)
    )
    total = sum(counts)
    first = date.fromisoformat(days[0]["date"])
    last = date.fromisoformat(days[-1]["date"])
    lx, ly = pts[-1]
    body = f"""{grid}
  <path d="{area}" fill="url(#area)" class="in" style="animation-delay:.8s"/>
  <polyline points="{line}" fill="none" stroke="url(#acc)" stroke-width="2.5" stroke-linejoin="round" class="draw"/>
  <circle cx="{lx:.1f}" cy="{ly:.1f}" r="5" fill="#22c3a6" class="dot"/>
  <text x="{L}" y="206" class="mono sub">{first:%d %b}</text>
  <text x="{W - 30}" y="206" text-anchor="end" class="mono sub">{last:%d %b}</text>
  <text x="{W // 2}" y="206" text-anchor="middle" class="mono sub">peak {mx}/day · {total} contributions</text>"""
    return frame(W, H, "Contribution Activity · last 60 days", "self-hosted · GitHub Actions", body)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--sample":
        u = json.load(open(sys.argv[2]))
    else:
        u = fetch()
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "stats.svg"), "w", encoding="utf-8").write(stats_card(u))
    open(os.path.join(OUT, "activity.svg"), "w", encoding="utf-8").write(activity_card(u))
    print("wrote stats.svg and activity.svg")
