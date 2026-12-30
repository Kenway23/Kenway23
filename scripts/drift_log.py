"""Draw the last year of GitHub contributions as an animated drift course.

Writes assets/contributions-dark.svg and assets/contributions-light.svg.
Needs GITHUB_TOKEN and GITHUB_USER. Uses only the Python standard library.
"""

import json
import math
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = (Path(__file__).parent / "labels.svg").read_text(encoding="utf-8")

WIDTH, HEIGHT = 1280, 372
COL, ROW, CELL = 20.6, 30, 16  # column pitch, row pitch, cell size
TOP = 106
LAP = 30.0  # seconds per loop
RUN = 0.93  # share of the loop spent driving
STEPS, TURN = 40, 11  # path samples per row and per hairpin
SLIDE = 28  # drift angle in degrees

CREAM, BLACK = "#F7EDD6", "#05070B"
THEMES = {
    "dark": {
        "red": "#E8402F", "accent": "#FFC933", "smoke": "#DDE2EA",
        "asphalt": "#151922", "skid": "#05070B",
        "levels": ["#262C38", "#7A3A1D", "#C65A1C", "#F58A1F", "#FFD24A"],
    },
    "light": {
        "red": "#D4321F", "accent": "#FFC02E", "smoke": "#FFFFFF",
        "asphalt": "#3A3D45", "skid": "#1E2026",
        "levels": ["#4B4F59", "#8A5A3C", "#D06A24", "#F79A2B", "#FFDC60"],
    },
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { weekday contributionLevel } }
      }
    }
  }
}
"""
LEVELS = {
    "NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4,
}


def fetch_weeks(login, token):
    """Return one {weekday: level} dict per week, oldest first."""
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "drift-log"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors") or not (payload.get("data") or {}).get("user"):
        raise SystemExit(f"GitHub API error: {payload.get('errors') or 'user not found'}")
    calendar = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [
        {d["weekday"]: LEVELS[d["contributionLevel"]] for d in week["contributionDays"]}
        for week in calendar["weeks"]
    ]


def build_course(left, right):
    """Sample the serpentine course as (x, y, heading) plus running distance."""
    points = []
    for row in range(7):
        side = 1 if row % 2 == 0 else -1  # 1 drives right, -1 drives left
        start, end = (left, right) if side > 0 else (right, left)
        heading = 0 if side > 0 else 180
        y = TOP + CELL / 2 + row * ROW
        for i in range(STEPS + 1):
            f = i / STEPS
            slide = 0
            if f > 0.9 and row < 6:
                slide = (f - 0.9) / 0.1 * SLIDE * side  # swing in
            elif f < 0.12 and row > 0:
                slide = (1 - f / 0.12) * SLIDE * -side  # straighten out
            points.append((start + (end - start) * f, y, heading + slide))
        if row < 6:
            for i in range(1, TURN + 1):
                a = math.pi * i / (TURN + 1)
                points.append((
                    end + side * ROW / 2 * math.sin(a),
                    y + ROW / 2 * (1 - math.cos(a)),
                    heading + side * (math.degrees(a) + SLIDE),
                ))
    distance = [0.0]
    for (x1, y1, _), (x2, y2, _) in zip(points, points[1:]):
        distance.append(distance[-1] + math.hypot(x2 - x1, y2 - y1))
    return points, distance


def draw_car(theme):
    red, lamp = theme["red"], theme["accent"]
    tyres = "".join(
        f'<rect x="{x}" y="{y}" width="14" height="6" rx="2" fill="{BLACK}"/>'
        for x in (-34, 14) for y in (-17, 11)
    )
    lamps = "".join(f'<rect x="29" y="{y}" width="6" height="5" fill="{lamp}"/>' for y in (-12, 7))
    return (
        f'<path d="M34 -7L108 -30V30L34 7Z" fill="{lamp}" opacity=".28"/>{tyres}'
        f'<path d="M-36 -14H26q12 3 12 14t-12 14H-36Z" fill="{red}"/>'
        f'<path d="M-36 -4H37v8H-36Z" fill="{CREAM}"/>'
        '<path d="M-18 -11H6L12 0 6 11H-18Z" fill="#1B2436"/>'
        f'<path d="M-12 -8H2V8H-12Z" fill="{red}"/><path d="M-12 -3H2V3H-12Z" fill="{CREAM}"/>'
        f'<rect x="-43" y="-16" width="6" height="32" rx="2" fill="{red}"/>{lamps}'
    )


def render(weeks, theme):
    left_edge = (WIDTH - len(weeks) * COL) / 2
    left, right = left_edge + 4, left_edge + len(weeks) * COL - 10
    points, distance = build_course(left, right)
    length = distance[-1]
    percent = lambda d: d / length * RUN * 100

    css, body = [], [f'<rect width="{WIDTH}" height="{HEIGHT}" rx="20" fill="{theme["asphalt"]}"/>']

    # Kerbs on both sides
    for x in (14, WIDTH - 28):
        for i in range(13):
            color = theme["red"] if i % 2 else CREAM
            body.append(f'<rect x="{x}" y="{82 + i * 18}" width="14" height="18" fill="{color}"/>')

    # Days: a dark base cell, plus a lit cell that goes out when the car arrives
    lit = {}
    for col, week in enumerate(weeks):
        for row, level in sorted(week.items()):
            x, y = left_edge + col * COL, TOP + row * ROW
            cell = f'<rect x="{x:.1f}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="%s"/>'
            body.append(cell % theme["levels"][0])
            if level:
                f = min(max((x + CELL / 2 - left) / (right - left), 0), 1)
                f = f if row % 2 == 0 else 1 - f
                row_start = distance[row * (STEPS + 1 + TURN)]
                hit = percent(row_start + (right - left) * f) + 0.25
                lit.setdefault(f"{hit:.1f}", []).append(cell % theme["levels"][level])

    # Skid marks follow the car
    line = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y, _ in points)
    body.append(
        f'<g class="skid" fill="none" stroke="{theme["skid"]}" stroke-width="3" opacity=".75" '
        f'stroke-dasharray="{length:.0f}"><path d="{line}" transform="translate(0 -7)"/>'
        f'<path d="{line}" transform="translate(0 7)"/></g>'
    )
    css.append(
        f".skid{{animation:skid {LAP}s linear infinite}}"
        f"@keyframes skid{{0%{{stroke-dashoffset:{length:.0f};opacity:.75}}"
        f"{RUN * 100:.0f}%{{stroke-dashoffset:0;opacity:.75}}98%,to{{stroke-dashoffset:0;opacity:0}}}}"
    )

    for i, (hit, cells) in enumerate(lit.items()):
        at = float(hit)
        body.append(f'<g class="c{i}">{"".join(cells)}</g>')
        css.append(
            f".c{i}{{animation:c{i} {LAP}s linear infinite}}"
            f"@keyframes c{i}{{0%,{at:.1f}%{{opacity:1}}{at + 0.35:.2f}%,97%{{opacity:0}}to{{opacity:1}}}}"
        )

    # Car position, with the heading unwrapped so it never spins the long way round
    frames, previous = [], 0
    for (x, y, angle), d in zip(points, distance):
        angle -= 360 * round((angle - previous) / 360)
        previous = angle
        frames.append(f"{percent(d):.2f}%{{transform:translate({x:.1f}px,{y:.1f}px) rotate({angle:.0f}deg)}}")
    end_x, end_y, _ = points[-1]
    css.append(
        f"@keyframes drive{{{''.join(frames)}to{{transform:translate({end_x + 260:.0f}px,{end_y:.0f}px)}}}}"
        f".car{{transform:translate({left:.0f}px,{TOP + CELL / 2:.0f}px);animation:drive {LAP}s linear infinite}}"
        ".smoke{transform-box:fill-box;transform-origin:center;animation:smoke .85s ease-out infinite}"
        "@keyframes smoke{0%{transform:scale(.3);opacity:.7}"
        "to{transform:translateX(-46px) scale(1.7);opacity:0}}"
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}.skid{display:none}}"
    )
    smoke = "".join(
        f'<circle class="smoke" style="animation-delay:{-i * 0.17:.2f}s" cx="-30" '
        f'cy="{9 if i % 2 == 0 else -9}" r="9" fill="{theme["smoke"]}"/>'
        for i in range(5)
    )
    body.append(f'<g class="car">{smoke}{draw_car(theme)}</g>')

    body.append(LABELS.replace("{accent}", theme["accent"]))
    for i, color in enumerate(theme["levels"]):
        body.append(f'<rect x="{128 + i * 22}" y="328" width="16" height="16" rx="3" fill="{color}"/>')

    title = "Contributions in the last year, collected by a drifting car"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" '
        f'height="{HEIGHT}" role="img" aria-label="{title}"><title>{title}</title>'
        f'<style>{"".join(css)}</style>{"".join(body)}</svg>\n'
    )


def write_all(weeks):
    for name, theme in THEMES.items():
        path = ROOT / "assets" / f"contributions-{name}.svg"
        path.write_text(render(weeks, theme), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    write_all(fetch_weeks(os.environ["GITHUB_USER"], os.environ["GITHUB_TOKEN"]))
