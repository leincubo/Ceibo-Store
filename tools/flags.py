"""Dibuja las banderas de data/flags (60×40). Formas propias, sin recortes: QtSvg no los admite."""
import math
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data/flags"
R = lambda x, y, w, h, c: f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>'
P = lambda pts, c: f'<polygon points="{" ".join(f"{x:.2f},{y:.2f}" for x, y in pts)}" fill="{c}"/>'
C = lambda x, y, r, c: f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>'


def star(x, y, r, c, turn=-90):
    pts = [(x + (r if i % 2 == 0 else r * .382) * math.cos(math.radians(turn + i * 36)),
            y + (r if i % 2 == 0 else r * .382) * math.sin(math.radians(turn + i * 36))) for i in range(10)]
    return P(pts, c)


def vertical(*c):
    return "".join(R(i * 20, 0, 20, 40, x) for i, x in enumerate(c))


def horizontal(*c):
    h = 40 / len(c)
    return "".join(R(0, round(i * h, 3), 60, round(h, 3), x) for i, x in enumerate(c))


def nordic(field, cross, inner=""):
    s = R(0, 0, 60, 40, field) + R(17, 0, 10, 40, cross) + R(0, 15, 60, 10, cross)
    return s + (R(19.5, 0, 5, 40, inner) + R(0, 17.5, 60, 5, inner) if inner else "")


def clip(pts):
    """Recorta un polígono al rectángulo de la bandera."""
    for axis, limit, keep in ((0, 0, 1), (0, 60, -1), (1, 0, 1), (1, 40, -1)):
        out = []
        for a, b in zip(pts, pts[1:] + pts[:1]):
            ina, inb = (a[axis] - limit) * keep >= 0, (b[axis] - limit) * keep >= 0
            if ina:
                out.append(a)
            if ina != inb:
                t = (limit - a[axis]) / (b[axis] - a[axis])
                out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        pts = out
    return pts


def band(x1, y1, x2, y2, lo, hi):
    """Franja entre dos paralelas a la recta dada."""
    d = math.hypot(x2 - x1, y2 - y1)
    nx, ny = -(y2 - y1) / d, (x2 - x1) / d
    ex, ey = (x2 - x1) / d * 9, (y2 - y1) / d * 9
    a, b = (x1 - ex, y1 - ey), (x2 + ex, y2 + ey)
    return [(a[0] + nx * lo, a[1] + ny * lo), (b[0] + nx * lo, b[1] + ny * lo), (b[0] + nx * hi, b[1] + ny * hi), (a[0] + nx * hi, a[1] + ny * hi)]


def britain():
    s = R(0, 0, 60, 40, "#012169")
    for line in ((0, 0, 60, 40), (60, 0, 0, 40)):
        s += P(clip(band(*line, -4, 4)), "#fff")
    for x, y in ((0, 0), (60, 0), (60, 40), (0, 40)):       # aspas rojas descentradas
        s += P(clip(band(30, 20, x, y, 0, 2.6)[1:3] + band(30, 20, x, y, 0, 2.6)[3:] + band(30, 20, x, y, 0, 2.6)[:1]), "#c8102e")
    return s + R(23.5, 0, 13, 40, "#fff") + R(0, 13.5, 60, 13, "#fff") + R(26, 0, 8, 40, "#c8102e") + R(0, 16, 60, 8, "#c8102e")


def korea():
    a = math.degrees(math.atan2(2, 3))
    s = R(0, 0, 60, 40, "#fff") + f'<g transform="rotate({a:.2f} 30 20)">' + C(30, 20, 10, "#0047a0")
    s += '<path d="M20 20 A10 10 0 0 1 40 20 Z" fill="#cd2e3a"/>' + C(25, 20, 5, "#cd2e3a") + C(35, 20, 5, "#0047a0") + "</g>"
    signs = {(-1, -1): (1, 1, 1), (1, 1): (0, 0, 0), (1, -1): (0, 1, 0), (-1, 1): (1, 0, 1)}
    for (dx, dy), bars in signs.items():
        x, y = 30 + dx * 16.6, 20 + dy * 11.1
        turn = math.degrees(math.atan2(dy * 11.1, dx * 16.6)) + 90
        s += f'<g transform="rotate({turn:.2f} {x} {y})">'
        for i, whole in enumerate(bars):
            top = y - 3.9 + i * 2.9
            s += R(x - 5, top, 10, 2, "#111") if whole else R(x - 5, top, 4.6, 2, "#111") + R(x + .4, top, 4.6, 2, "#111")
        s += "</g>"
    return s


def china():
    s = R(0, 0, 60, 40, "#de2910") + star(10, 10, 6, "#ffde00")
    for x, y in ((20, 4), (24, 8), (24, 14), (20, 18)):
        s += star(x, y, 2, "#ffde00", math.degrees(math.atan2(10 - y, 10 - x)))
    return s


def india():
    s = horizontal("#ff9933", "#ffffff", "#138808")
    s += '<circle cx="30" cy="20" r="5.2" fill="none" stroke="#000080" stroke-width="1"/>' + C(30, 20, 1.1, "#000080")
    for i in range(12):
        a = math.radians(i * 15)
        x, y = 5 * math.cos(a), 5 * math.sin(a)
        s += f'<line x1="{30 - x:.2f}" y1="{20 - y:.2f}" x2="{30 + x:.2f}" y2="{20 + y:.2f}" stroke="#000080" stroke-width=".35"/>'
    return s


def brazil():
    s = R(0, 0, 60, 40, "#009b3a") + P([(5, 20), (30, 4), (55, 20), (30, 36)], "#fedf00") + C(30, 20, 8.6, "#002776")
    return s + '<path d="M21.6 18.2 Q31 16.6 38.2 22.9 L37.5 24.4 Q30.6 18.4 21.4 19.9 Z" fill="#fff"/>'


def spain():
    s = R(0, 0, 60, 40, "#aa151b") + R(0, 10, 60, 20, "#f1bf00")
    s += R(13.2, 15, 1.6, 10, "#c9c9c9") + R(23.2, 15, 1.6, 10, "#c9c9c9")
    s += '<path d="M15.8 15 H22.2 V21.5 A3.2 3.2 0 0 1 15.8 21.5 Z" fill="#aa151b"/>' + R(19, 15, 3.2, 4.4, "#f5f5f5") + R(15.8, 19.4, 3.2, 3, "#f1bf00")
    return s + '<path d="M16 14.4 L15.6 11.6 L17.4 12.9 L19 11.2 L20.6 12.9 L22.4 11.6 L22 14.4 Z" fill="#c8a200"/>'


# El árabe se habla en más de veinte países: en vez de elegir una bandera lleva su letra «ʿayn», neutral.
ARABIC = "M31.55 34Q29.86 34 28.04 33.61Q26.22 33.22 24.65 32.26Q23.09 31.3 22.1 29.69Q21.11 28.07 21.11 25.63Q21.11 23.09 22.27 20.91Q23.43 18.73 25.47 17.07Q23.9 16.41 22.93 15Q21.96 13.59 21.96 11.93Q21.96 9.95 22.88 8.63Q23.81 7.32 25.27 6.66Q26.72 6 28.35 6Q29.86 6 31.46 6.5L30.92 8.92Q29.61 8.57 28.35 8.57Q26.63 8.57 25.55 9.46Q24.47 10.36 24.47 11.74Q24.47 12.68 25.08 13.42Q25.69 14.15 26.57 14.64Q27.44 15.12 28.26 15.28Q30.71 14.06 33.62 13.56L34.28 16Q31.24 16.57 28.84 17.82Q26.44 19.08 25.06 20.94Q23.68 22.81 23.68 25.25Q23.68 27.1 24.43 28.31Q25.19 29.52 26.39 30.19Q27.6 30.86 28.97 31.15Q30.33 31.43 31.55 31.43Q33.21 31.43 34.94 31.13Q36.66 30.83 38.07 30.24L38.89 32.43Q38.14 32.81 36.9 33.17Q35.66 33.53 34.25 33.76Q32.84 34 31.55 34Z"

FLAGS = {
    "es": spain(), "gb": britain(), "br": brazil(), "fr": vertical("#0055a4", "#fff", "#ef4135"),
    "de": horizontal("#000", "#dd0000", "#ffce00"), "it": vertical("#009246", "#fff", "#ce2b37"), "pl": horizontal("#fff", "#dc143c"),
    "se": nordic("#006aa7", "#fecc00"), "no": nordic("#ba0c2f", "#fff", "#00205b"), "fi": nordic("#fff", "#003580"),
    "ru": horizontal("#fff", "#0039a6", "#d52b1e"), "jp": R(0, 0, 60, 40, "#fff") + C(30, 20, 12, "#bc002d"),
    "cn": china(), "kr": korea(), "in": india(), "ar": R(0, 0, 60, 40, "#0f7a53") + f'<path d="{ARABIC}" fill="#fff"/>',
}
OUT.mkdir(parents=True, exist_ok=True)
for name, body in FLAGS.items():
    (OUT / f"{name}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 40">{body}</svg>\n')
