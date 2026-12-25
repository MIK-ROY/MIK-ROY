"""Builds assets/stats.svg from your real GitHub data. Run by the workflow."""
import datetime, json, os, random, urllib.request
from html import escape

Q = """query($u:String!){user(login:$u){
 contributionsCollection{contributionCalendar{totalContributions
  weeks{contributionDays{date contributionCount contributionLevel}}}}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
  totalCount nodes{stargazerCount languages(first:10){edges{size node{name color}}}}}}}"""

def fetch():
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": Q, "variables": {"u": os.environ["GH_USER"]}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GH_TOKEN"]})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    if res.get("errors"):
        raise SystemExit(res["errors"])
    return res["data"]["user"]

def streaks(counts):
    best = run = 0
    for c in counts:
        run = run + 1 if c else 0
        best = max(best, run)
    # an empty today does not break the current streak
    days = counts[:-1] if counts and not counts[-1] else counts
    cur = 0
    for c in reversed(days):
        if not c:
            break
        cur += 1
    return cur, best

def render(u):
    random.seed(1)
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    cur, best = streaks([d["contributionCount"] for d in days])
    repos = u["repositories"]
    colors = {"NONE": "#222222", "FIRST_QUARTILE": "#4d4d4d", "SECOND_QUARTILE": "#7d7d7d",
              "THIRD_QUARTILE": "#b5b5b5", "FOURTH_QUARTILE": "#ffffff"}
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 400" width="1000" height="400" '
           'font-family="Segoe UI,Helvetica,Arial,sans-serif">',
           '<style>.d{animation:in 1.6s cubic-bezier(.2,.8,.2,1) both}'
           '@keyframes in{from{transform:translate(var(--x),var(--y));opacity:0}}'
           '.h{animation:in 1.6s cubic-bezier(.2,.8,.2,1) both,tw 3s ease-in-out 2s infinite}'
           '@keyframes tw{50%{opacity:.55}}'
           '@media(prefers-reduced-motion:reduce){.d,.h{animation:none}}</style>',
           '<rect width="1000" height="400" rx="14" fill="#0a0a0a"/>']

    def text(x, y, s, size=14, fill="#f2f2f2", weight=400):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}">{escape(str(s))}</text>')

    text(40, 44, f'{cal["totalContributions"]:,} contributions in the last year', 20, weight=700)
    for i, w in enumerate(cal["weeks"][-53:]):
        for d in w["contributionDays"]:
            row = (datetime.date.fromisoformat(d["date"]).weekday() + 1) % 7
            lvl = d["contributionLevel"]
            cls = "h" if lvl in ("THIRD_QUARTILE", "FOURTH_QUARTILE") else "d"
            out.append(f'<circle class="{cls}" cx="{46 + i * 17.2:.1f}" cy="{74 + row * 17}" r="6" fill="{colors[lvl]}" '
                       f'style="--x:{random.randint(-180,180)}px;--y:{random.randint(-120,120)}px"/>')
    stats = [(cur, "day current streak"), (best, "day longest streak"),
             (sum(d["contributionCount"] > 0 for d in days), "active days"),
             (repos["totalCount"], "public repos"),
             (sum(r["stargazerCount"] for r in repos["nodes"]), "stars earned")]
    for i, (n, label) in enumerate(stats):
        text(40 + i * 190, 237, n, 36, "#b5b5b5", 700)
        text(40 + i * 190, 260, label, 13)

    langs = {}
    for r in repos["nodes"]:
        for e in r["languages"]["edges"]:
            name = e["node"]["name"]
            size, color = langs.get(name, (0, e["node"]["color"] or "#888888"))
            langs[name] = (size + e["size"], color)
    top = sorted(langs.items(), key=lambda kv: -kv[1][0])[:6]
    greys = ["#ffffff", "#cccccc", "#a0a0a0", "#787878", "#555555", "#3a3a3a"]
    top = [(n, (v[0], greys[i])) for i, (n, v) in enumerate(top)]
    total = sum(v[0] for _, v in top)
    text(40, 308, "Most used languages in public repos", 15, weight=700)
    x = 40.0
    for i, (name, (size, color)) in enumerate(top):
        w = 920 * size / total
        out.append(f'<rect x="{x:.1f}" y="324" width="{w:.1f}" height="12" fill="{color}"/>')
        x += w
        lx = 40 + i * 155
        out.append(f'<circle cx="{lx+5}" cy="362" r="5" fill="{color}"/>')
        text(lx + 16, 367, f"{name} {100*size/total:.0f}%", 13)
    if not top:
        text(40, 342, "Push some code and your languages will appear here.", 13)
    out.append("</svg>")
    return "".join(out)

if __name__ == "__main__":
    open("assets/stats.svg", "w").write(render(fetch()))
