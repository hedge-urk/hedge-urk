"""Builds terminal-style stats.svg and langs.svg from the GitHub GraphQL API.

Runs inside GitHub Actions with GITHUB_TOKEN; writes into ./dist.
"""
import json
import os
import urllib.request
from html import escape

USER = os.environ["GH_USER"]
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = os.environ.get("OUT_DIR", "dist")

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar { totalContributions }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""


def gql():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]["user"]


BG, BORDER, GREEN, TEXT, DIM = "#0b0f0b", "#1f3d1f", "#39ff14", "#e6ffe6", "#7a8a7a"
FONT = "font-family:'JetBrains Mono','Fira Code',Consolas,'Liberation Mono',monospace"


def frame(w, h, title, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
<style>text{{{FONT};font-size:13px;white-space:pre}} .t{{font-size:14px;font-weight:700}}
.row{{opacity:0;animation:in .4s ease forwards}} @keyframes in{{to{{opacity:1}}}}
.bar{{transform-origin:left;transform:scaleX(0);animation:grow .9s ease forwards}} @keyframes grow{{to{{transform:scaleX(1)}}}}</style>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="10" fill="{BG}" stroke="{BORDER}"/>
<text x="20" y="30" class="t" fill="{GREEN}">$ {escape(title)}</text>
{body}
</svg>"""


def stats_svg(u):
    repos = u["repositories"]["nodes"]
    cc = u["contributionsCollection"]
    rows = [
        ("contributions (1y)", cc["contributionCalendar"]["totalContributions"]),
        ("commits (1y)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
        ("pull requests", u["pullRequests"]["totalCount"]),
        ("issues", u["issues"]["totalCount"]),
        ("public repos", u["repositories"]["totalCount"]),
        ("stars earned", sum(r["stargazerCount"] for r in repos)),
        ("followers", u["followers"]["totalCount"]),
    ]
    body = ""
    for i, (k, v) in enumerate(rows):
        y = 62 + i * 24
        body += (f'<g class="row" style="animation-delay:{0.15 * i:.2f}s">'
                 f'<text x="20" y="{y}" fill="{DIM}">{k}</text>'
                 f'<text x="230" y="{y}" fill="{GREEN}">::</text>'
                 f'<text x="260" y="{y}" fill="{TEXT}">{v:,}</text></g>')
    return frame(400, 62 + len(rows) * 24 + 6, "gh stats --me", body)


def langs_svg(u):
    totals, colors = {}, {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            totals[n] = totals.get(n, 0) + e["size"]
            colors[n] = e["node"]["color"] or GREEN
    top = sorted(totals.items(), key=lambda x: -x[1])[:6]
    s = sum(v for _, v in top) or 1
    body = ""
    for i, (n, v) in enumerate(top):
        y = 62 + i * 24
        pct = v / s * 100
        w = max(pct / 100 * 160, 2)
        body += (f'<g class="row" style="animation-delay:{0.15 * i:.2f}s">'
                 f'<text x="20" y="{y}" fill="{TEXT}">{escape(n)}</text>'
                 f'<rect x="150" y="{y - 10}" width="160" height="10" rx="2" fill="#132013"/>'
                 f'<rect class="bar" style="animation-delay:{0.15 * i:.2f}s" x="150" y="{y - 10}" width="{w:.1f}" height="10" rx="2" fill="{colors[n]}"/>'
                 f'<text x="322" y="{y}" fill="{DIM}">{pct:4.1f}%</text></g>')
    return frame(400, 62 + 7 * 24 + 6, "gh langs --top", body)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    u = gql()
    with open(f"{OUT}/stats.svg", "w") as f:
        f.write(stats_svg(u))
    with open(f"{OUT}/langs.svg", "w") as f:
        f.write(langs_svg(u))
    print("stats + langs written")
