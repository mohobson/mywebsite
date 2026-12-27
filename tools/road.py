#!/usr/bin/env python3
"""Draws the two road plans on the home page and writes them into index.html.

    python3 tools/road.py

The road is built from an alignment: tangents and circular curves, with every
edge and lane line offset from it. Widths are to scale (a 12 ft lane sets the
scale). Curve radii and taper lengths are not: they are squeezed to fit a page.

Widths are from the NCDOT Roadway Design Manual, May 2026:
https://connect.ncdot.gov/projects/Roadway/RDM/2026%20May%20RDM.pdf
"""
import re
from math import atan2, copysign, cos, degrees, dist, pi, radians, sin, tan
from pathlib import Path

# Cross section, in feet
LANE = 12
LEFT_SHOULDER, RIGHT_SHOULDER = 4, 10  # Table 4-4: freeway, 4 lanes (paved)
RAMP = 16                              # Section 1.6.2: standard ramp pavement
RAMP_SHOULDER = 4                      # Table 4-4: ramps, both sides (paved)
# The added lane keeps the 10 ft mainline shoulder: Table 4-4, note 6.
TAPER = 100                            # ramp narrows from 16 to 12 (fitted)
DASH, GAP = 10, 30                     # broken lane line

PAVEMENT, SHOULDER = "#3f0018", "#6d0a35"
WHITE = "#ffffff"
LEFT_EDGE = "#ffb1c2"                  # stands in for yellow


def num(v):
    return ("%.1f" % v).rstrip("0").rstrip(".")


def stroke(d, color, width):
    return f'<path d="{d}" stroke="{color}" stroke-width="{num(width)}"/>'


class Alignment:
    """Tangents and curves through points of intersection. Offsets are positive
    to the right of travel."""

    def __init__(self, points, radii):
        self.segments, self.curves, here, heading = [], [], points[0], 0
        for i, r in enumerate(radii):
            a, b, c = points[i:i + 3]
            t1 = atan2(b[1] - a[1], b[0] - a[0])
            t2 = atan2(c[1] - b[1], c[0] - b[0])
            delta = (t2 - t1 + pi) % (2 * pi) - pi
            t = r * tan(abs(delta) / 2)
            pc = b[0] - t * cos(t1), b[1] - t * sin(t1)
            self.segments.append(("line", here, t1, dist(here, pc)))
            self.curves.append((self.length, r * abs(delta)))
            self.segments.append(("arc", pc, t1, r * abs(delta), r, copysign(1, delta)))
            here, heading = (b[0] + t * cos(t2), b[1] + t * sin(t2)), t2
        self.segments.append(("line", here, heading, dist(here, points[-1])))

    @property
    def length(self):
        return sum(s[3] for s in self.segments)

    def at(self, station, offset=0):
        """x, y and heading at a distance along the road."""
        for s in self.segments:
            if station <= s[3] or s is self.segments[-1]:
                (x, y), th = s[1], s[2]
                if s[0] == "line":
                    x, y = x + station * cos(th), y + station * sin(th)
                else:
                    r, side = s[4], s[5]
                    cx, cy = x - r * sin(th) * side, y + r * cos(th) * side
                    th += side * station / r
                    x, y = cx + r * sin(th) * side, cy - r * cos(th) * side
                return x - sin(th) * offset, y + cos(th) * offset, th
            station -= s[3]

    def path(self, offset, start=0, end=None):
        end = self.length if end is None else end
        x, y, _ = self.at(start, offset)
        d, done = f"M{num(x)} {num(y)}", 0
        for s in self.segments:
            stop = done + s[3]
            if stop > start and done < end:
                x, y, _ = self.at(min(end, stop) - 1e-6, offset)
                if s[0] == "line":
                    d += f"L{num(x)} {num(y)}"
                else:
                    r = num(s[4] - offset * s[5])
                    d += f"A{r} {r} 0 0 {int(s[5] > 0)} {num(x)} {num(y)}"
            done = stop
        return d


class Road:
    """Two through lanes, plus a ramp that joins on the right as a third lane."""

    def __init__(self, points, radii, lane, join, ramp_radius, ramp_heading, ramp_run):
        self.lane, self.ft = lane, lane / LANE
        self.left, self.right = LEFT_SHOULDER * self.ft, RIGHT_SHOULDER * self.ft
        self.main = main = Alignment(points, radii)
        x, y, th = main.at(join, 1.5 * lane)
        h = radians(ramp_heading)
        t = ramp_radius * tan((th - h) / 2)
        corner = x - t * cos(th), y - t * sin(th)
        start = corner[0] - (t + ramp_run) * cos(h), corner[1] - (t + ramp_run) * sin(h)
        self.ramp = Alignment([start, corner, (x + .01 * cos(th), y + .01 * sin(th))], [ramp_radius])
        self.shapes = self.draw(join)

    def draw(self, join):
        main, ramp, w, ft = self.main, self.ramp, self.lane, self.ft
        before, after = .35 * TAPER * ft, .65 * TAPER * ft

        # The ramp and the added lane are one shape, measured from the join:
        # negative on the ramp, positive on the lane.
        def point(q, offset):
            p = ramp.at(ramp.length + q, offset - w / 2) if q < 0 else main.at(join + q, w + offset)
            return f"{num(p[0])} {num(p[1])}"

        def blend(q):  # 0 on the ramp, 1 on the added lane
            u = min(1, max(0, (q + before) / (before + after)))
            return u * u * (3 - 2 * u)

        def edge(q):
            return w + (RAMP - LANE) * ft * (1 - blend(q))

        def shoulder(q):
            return (RAMP_SHOULDER + (RIGHT_SHOULDER - RAMP_SHOULDER) * blend(q)) * ft

        run = ramp.curves[0][0]  # straight part of the ramp needs only its ends
        steps = [-ramp.length] + [run - ramp.length + 6 * i for i in range(int((ramp.length - run) / 6) + 1)]
        steps += [6 * i for i in range(int(after / 6) + 2)]
        end = join + steps[-1]

        out = []
        for color, on in ((SHOULDER, 1), (PAVEMENT, 0)):
            def band(a, b, start=0):
                out.append(stroke(main.path((a + b) / 2, start), color, b - a))
            band(-w - on * self.left, w + on * self.right)
            outline = [point(q, -on * RAMP_SHOULDER * ft if q < 0 else -1) for q in steps]
            outline += [point(q, edge(q) + on * shoulder(q)) for q in reversed(steps)]
            out.append(f'<path d="M{"L".join(outline)}Z" fill="{color}"/>')
            band(w - 1, 2 * w + on * self.right, end - 1)

        def dashes(offset, start):
            step, length = (DASH + GAP) * ft, DASH * ft
            at = [i * step for i in range(int(main.length / step) + 1)]
            return "".join(main.path(offset, q, q + length) for q in at if q >= start and q + length < main.length)

        line, solid_until = 1.1 * ft, join + 30 * ft
        # The ramp's left edge changes color where the two paved shoulders meet.
        outer = [main.at(q, w)[:2] for q in range(int(join) + 1)]
        nose = next(q for q in range(int(ramp.length))
                    if min(dist(ramp.at(q, -w / 2)[:2], p) for p in outer) < (RIGHT_SHOULDER + RAMP_SHOULDER) * ft)
        out += [
            stroke(main.path(-w), LEFT_EDGE, line),
            stroke(ramp.path(-w / 2, 0, nose), LEFT_EDGE, line),
            stroke(ramp.path(-w / 2, nose), WHITE, line),
            stroke(dashes(0, 0), WHITE, line),
            stroke(main.path(w, 0, solid_until), WHITE, line),
            stroke(dashes(w, solid_until), WHITE, line),
            stroke("M" + "L".join(point(q, edge(q)) for q in steps), WHITE, line),
            stroke(main.path(2 * w, end), WHITE, line),
        ]
        return out

    def car(self, on, station, offset, color):
        """Top view of a car about 19 ft long, headlights on."""
        x, y, th = on.at(station, offset)

        def scaled(d):
            return re.sub(r"-?\d+\.?\d*", lambda m: num(float(m[0]) * self.ft / 1.5), d)
        beams = "".join(
            f'<path d="{scaled("M13 -3.2L%g %gV%gL13 3.2Z" % (n, -3.2 - (n - 13) * .15, 3.2 + (n - 13) * .15))}"/>'
            for n in range(15, 45, 2))
        body = ('<rect x="{}" y="{}" width="{}" height="{}" rx="{}" fill="%s"/>' % color).format(
            *(num(v * self.ft / 1.5) for v in (-14, -5, 28, 10, 3.4)))
        glass = scaled("M2.5 -3.9L6.4 -3.2Q7.4 0 6.4 3.2L2.5 3.9Q3.4 0 2.5 -3.9Z"
                       "M-7 -3.6L-9.6 -3Q-10.2 0 -9.6 3L-7 3.6Q-7.6 0 -7 -3.6Z")
        lights = stroke(scaled("M-13.4 -4.2V-1.9M-13.4 4.2V1.9"), "#dc306d", 1.6 * self.ft / 1.5)
        return (f'<g transform="translate({num(x)} {num(y)}) rotate({num(degrees(th))})">'
                f'<g fill="#ffecee" fill-opacity=".045">{beams}</g>{body}<path d="{glass}" fill="{PAVEMENT}"/>{lights}</g>')

    def ticks(self, stations, offset, length, width):
        d = ""
        for s in stations:
            a, b = self.main.at(s, offset), self.main.at(s, offset - length)
            d += f"M{num(a[0])} {num(a[1])}L{num(b[0])} {num(b[1])}"
        return stroke(d, WHITE, width)


LABEL = ("A road plan. The main road starts with roadway design in 2019. An entrance ramp of side projects "
         "joins it and becomes an added lane by 2025, when I moved to software full time.")


def text(x, y, words, size, extra=""):
    return f'<text x="{num(x)}" y="{num(y)}" font-size="{size}"{extra}>{words}</text>'


def svg(name, box, shapes, labels, anchor=""):
    return "\n".join([f'<svg class="{name}" viewBox="0 0 {box}" role="img" aria-label="{LABEL}">', '<g fill="none">',
                      *shapes, "</g>", f'<g fill="{WHITE}"{anchor}>', *labels, "</g>", "</svg>"])


BOLD = ' font-weight="800"'


def wide():
    w = 24
    r = Road([(-60, 372), (330, 168), (880, 262), (1360, 96)], [560, 760], w, 700, 250, -54, 260)
    start, length = r.main.curves[0]
    year = [start + length * .36 + 102 * i for i in range(7)]  # 2019 to 2025
    above, below = -w - r.left, 2 * w + r.right
    shapes = r.shapes + [
        r.car(r.main, 150, w / 2, "#ffd9df"),
        r.car(r.main, 1130, -w / 2, WHITE),
        r.car(r.ramp, r.ramp.length - 310, 0, "#ffb1c2"),
        r.ticks(year[1:6], above - 3, 9, 1.6),
        r.ticks(year[:1], above - 3, 30, 2.4),
        r.ticks(year[6:], below + 33, 30, 2.4),
    ]
    labels = []
    for i in range(1, 6):
        x, y, th = r.main.at(year[i], above - 24)
        turn = f' class="minor-year" transform="rotate({num(degrees(th))} {num(x)} {num(y)})"'
        labels.append(text(x, y + 4, 2019 + i, 15, turn))
    x, y, _ = r.main.at(year[0], above - 40)
    labels += [text(x, y - 28, 2019, 28, BOLD), text(x, y - 3, "Roadway design", 20)]
    x, y, _ = r.main.at(year[6], below + 40)
    labels += [text(x, y + 22, 2025, 28, BOLD), text(x, y + 47, "Software, full time", 20)]
    beside = next(q for q in range(900) if r.ramp.at(q)[1] < 372)
    x, y, _ = r.ramp.at(beside, w / 2 + 4 * r.ft + r.right + 18)
    labels.append(text(x, y + 8, "Side projects", 20, BOLD + ' text-anchor="start"'))
    return svg("road-wide", "1280 440", shapes, labels, ' text-anchor="middle"')


def tall():
    w = 18
    r = Road([(450, 34), (150, 150), (164, 560), (164, 620)], [110, 2000], w, 385, 110, 6, 520)
    start, length = r.main.curves[0]
    year = [start + length * .35 + 48 * i for i in range(7)]
    above = -w - r.left
    shapes = r.shapes + [
        r.car(r.main, 150, w / 2, "#ffd9df"),
        r.car(r.main, 520, -w / 2, WHITE),
        r.car(r.ramp, r.ramp.length - 150, 0, "#ffb1c2"),
        r.ticks(year[1:6], above - 3, 8, 1.5),
        r.ticks([year[0], year[6]], above - 3, 22, 2.2),
    ]
    x, y, _ = r.main.at(year[0], above - 28)
    labels = [text(x + 2, y + 18, 2019, 22, BOLD), text(x + 2, y + 41, "Roadway design", 18)]
    x, y, _ = r.main.at(year[6], above - 32)
    labels += [text(x, y + 6, 2025, 22, BOLD), text(x, y + 29, "Software, full time", 18)]
    edge = [r.ramp.at(q, -w / 2 - r.left) for q in range(int(r.ramp.length))]
    top = min(p[1] for p in edge if 20 < p[0] < 150)
    labels.append(text(24, top - 16, "Side projects", 18, BOLD))
    return svg("road-tall", "390 520", shapes, labels)


if __name__ == "__main__":
    page = Path(__file__).resolve().parent.parent / "index.html"
    drawing = f"<!-- road:start (drawn by tools/road.py) -->\n{wide()}\n{tall()}\n<!-- road:end -->"
    html, found = re.subn(r"<!-- road:start.*?road:end -->", lambda _: drawing, page.read_text(), flags=re.S)
    if found != 1:
        raise SystemExit("index.html needs exactly one road:start/road:end pair")
    page.write_text(html)
