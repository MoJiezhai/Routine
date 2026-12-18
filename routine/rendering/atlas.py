"""Original vector plates. Coordinates in a 100-unit square."""

from math import sin, cos, tau
import pygame as pg
from ..content import ACTIONS, EMOTIONS, GEAR
from . import PALETTE as P

D = pg.draw
families = {
    "action": ACTIONS,
    "emotion": EMOTIONS,
    "accessory": GEAR,
    "hub": ("daily", "imagination"),
    "broken": ("broken",),
}
registry = {k: f for f, keys in families.items() for k in keys}
if len(registry) != 43:
    raise ValueError("Invalid art catalog")
colors = dict(
    zip(
        ACTIONS[4:],
        "#9FCDB9 #E7B68E #DCCBA1 #A3C6D0 #C3B1DD #99C2B9 #E0A792 #B0CCAA #DBBF96 #87BDD5 #9EABD4".split(),
        strict=True,
    )
)
colors.update(
    zip(
        EMOTIONS[1:],
        "#D9A697 #C6AAA4 #D39484 #BDA4AF #B1A5A2 #CC9179 #DE8F78 #B68F89 #D3A397 #D0A195 #B59894 #BA9391 #DBAA94 #B09A97 #CAA39F #DFA28D #B79B9D".split(),
        strict=True,
    )
)


def color(k):
    return colors.get(k, P.get(k, P["crest"]))


def plate(s, k, p, r, px):
    u = r / 50

    def pt(x, y):
        return round(p[0] + (x - 50) * u), round(p[1] + (y - 50) * u)

    def points(v):
        return [pt(x, y) for x, y in zip(v[::2], v[1::2])]

    def width(n):
        return (
            max(1, round(n * u), round(1.05 * P["supersample"]) if px < 10 else 1)
            if n
            else 0
        )

    def rect(x, y, w, h):
        return pg.Rect(*pt(x, y), max(1, round(w * u)), max(1, round(h * u)))

    def oval(c, x, y, w, h, t=0):
        D.ellipse(s, c, rect(x, y, w, h), width(t))

    def box(c, x, y, w, h, b=5, t=0):
        D.rect(s, c, rect(x, y, w, h), width(t), round(b * u))

    def dot(c, x, y, d):
        D.circle(s, c, pt(x, y), max(1, round(d * u)))

    def poly(c, *v):
        D.polygon(s, c, points(v))

    def line(c, *v, t=5):
        pts = points(v)
        D.lines(s, c, False, pts, width(t))
        for a in pts:
            D.circle(s, c, a, width(t) // 2)

    bg = P["entity"]
    c = color(k)
    dark = P["background"]
    light = "#F4E9D4"
    gold = "#D6B887"
    blue = "#A9C7D0"
    green = P["accent"]
    if k in GEAR:
        if k == "ordinary_plate":
            dot(gold, 50, 50, 49)
            dot(light, 50, 50, 45)
            dot("#AB906D", 50, 50, 35)
            dot("#E5D2AF", 50, 51, 32)
            D.arc(s, light, rect(22, 24, 56, 56), 1.8, 3.3, width(3))
        if k == "mirror":
            box(gold, 43, 70, 14, 24)
            box(gold, 21, 89, 58, 9)
            oval(gold, 14, 0, 72, 84)
            oval(blue, 20, 6, 60, 72)
            line(light, 30, 54, 58, 15, t=6)
            line(light, 42, 60, 66, 27, t=3)
        if k == "calendar":
            box(light, 4, 13, 92, 82, 8)
            box("#CC8F7F", 4, 13, 92, 24, 5)
            for x in (24, 76):
                box("#847773", x - 4, 3, 8, 22)
            for j in range(3):
                for i in range(4):
                    box(
                        "#BA766A" if i == 2 and j == 1 else "#998E81",
                        16 + i * 19,
                        45 + j * 15,
                        10,
                        9,
                        2,
                    )
        if k == "sticky_notes":
            poly(gold, 1, 24, 78, 4, 98, 81, 23, 98)
            poly(light, 23, 6, 98, 23, 84, 76, 62, 89, 6, 75)
            poly("#B18D6E", 62, 89, 66, 71, 84, 76)
            for y in (30, 44, 58):
                line("#B49F82", 32, y, 75 if y < 58 else 55, y + 7, t=3)
        if k == "phone":
            box(blue, 19, 1, 62, 98, 11)
            box(bg, 24, 6, 52, 88, 8)
            line(blue, 44, 13, 56, 13, t=3)
            for j, a in enumerate((gold, green, blue, "#CA9182", light, green)):
                box(a, 31 + j % 2 * 22, 24 + j // 2 * 19, 15, 14, 4)
            line(light, 43, 86, 57, 86, t=3)
        if k == "habit":
            box(green, 11, 4, 79, 91, 8)
            box(light, 20, 8, 65, 82)
            poly("#BF7769", 65, 7, 78, 7, 78, 34, 71, 28, 65, 34)
            for y in (23, 46, 69):
                line("#8C7760", 6, y, 22, y, t=6)
                line("#477869", 31, y, 36, y + 5, 44, y - 6, t=4)
                line("#827668", 51, y, 60 if y == 23 else 75, y, t=3)
        if k == "reserve":
            box(blue, 14, 20, 72, 77, 16)
            box("#526A73", 20, 26, 60, 65, 12)
            box(green, 22, 50, 56, 39, 9)
            box(gold, 20, 4, 60, 19, 5)
            box(light, 32, 43, 36, 22)
            line(light, 27, 34, 27, 52, t=3)
            line("#887A65", 41, 54, 59, 54, t=3)
        return
    if k in ACTIONS:
        shell = {
            "play": [19, 16, 81, 16, 98, 78, 88, 90, 67, 72, 33, 72, 12, 90, 2, 78],
            "study": [12, 3, 68, 3, 89, 25, 89, 96, 12, 96],
            "refuse": [50, 2, 93, 16, 89, 58, 76, 79, 50, 98, 24, 79, 11, 58, 7, 16],
            "clean": [3, 21, 22, 5, 96, 5, 96, 77, 77, 95, 3, 95],
            "read": [
                2,
                11,
                32,
                9,
                50,
                16,
                68,
                9,
                98,
                11,
                98,
                88,
                69,
                85,
                50,
                93,
                31,
                85,
                2,
                88,
            ],
        }
        if k in shell:
            pts = points(shell[k])
            D.polygon(s, bg, pts)
            D.lines(s, c, True, pts, width(5))
        elif k == "accompany":
            for b, rad in ((c, 34), (bg, 29)):
                for x in (34, 66):
                    dot(b, x, 50, rad)
        elif k in ("rest", "shower"):
            x, y = (2, 12) if k == "rest" else (12, 2)
            box(bg, x, y, 100 - 2 * x, 100 - 2 * y, 19)
            box(c, x, y, 100 - 2 * x, 100 - 2 * y, 19, 5)
        else:
            dot(bg, 50, 50, 47)
            if k == "meditate":
                D.circle(s, c, p, round(48 * u), width(5))
            else:
                for j in range(10):
                    sector(s, c, p, r * 0.96, r * 0.86, j * tau / 10, 0.073 * tau)
        t = 6 if px <= 14 else 4
        if k == "meditate":
            for m in (-1, 1):
                line(
                    c,
                    50,
                    76,
                    50 + 20 * m,
                    70,
                    50 + 30 * m,
                    42,
                    50 + 13 * m,
                    48,
                    50,
                    76,
                    t=t,
                )
            line(c, 38, 48, 41, 34, 50, 22, 59, 34, 62, 48, t=t)
            if px > 16:
                line(c, 30, 81, 70, 81, t=2)
        elif k == "play":
            line(c, 20, 45, 42, 45, t=7)
            line(c, 31, 34, 31, 56, t=7)
            dot(c, 65, 49, 6)
            dot(light, 78, 38, 6)
        elif k == "read":
            for m in (-1, 1):
                line(
                    c,
                    50,
                    75,
                    50 + m * 17,
                    68,
                    50 + m * 34,
                    69,
                    50 + m * 34,
                    29,
                    50 + m * 16,
                    29,
                    50,
                    36,
                    50,
                    75,
                    t=t,
                )
                if px > 15:
                    for y in (42, 52):
                        line(c, 50 + m * 10, y, 50 + m * 24, y - 3, t=3)
        elif k == "study":
            line(c, 66, 6, 66, 26, 86, 26, t=4)
            for y in (30, 43, 56):
                line(c, 25, y, 47 if y == 30 else 38, y, t=4)
            oval(c, 42, 39, 31, 31, t)
            line(c, 69, 68, 80, 81, t=7)
        elif k == "daydream":
            for x, y, d in ((34, 49, 12), (49, 40, 16), (65, 49, 12)):
                dot(c, x, y, d)
            box(c, 33, 48, 32, 13)
            line(c, 50, 55, 50, 68, 36, 76, t=t)
            line(c, 50, 68, 64, 76, t=t)
        elif k == "rest":
            box(c, 24, 25, 52, 39, 10, t)
            line(c, 15, 46, 18, 67, 82, 67, 85, 46, t=t)
            for x in (28, 72):
                line(c, x, 68, x, 75, t=5)
        elif k == "refuse":
            box(c, 21, 39, 58, 14, 6)
            if px > 16:
                line(c, 24, 60, 33, 73, 50, 84, 67, 73, 76, 60, t=3)
        elif k == "accompany":
            for x in (34, 66):
                dot(c, x, 41, 9)
                line(c, x - 12, 65, x - 9, 56, x, 53, x + 9, 56, x + 12, 65, t=t)
        elif k == "clean":
            line(c, 74, 19, 53, 46, t=8)
            poly(c, 41, 36, 64, 54, 43, 80, 17, 60)
            for x in (27, 36):
                line(bg, x, 69 + (x - 27) * 0.7, x + 9, 56 + (x - 27) * 0.7, t=3)
        elif k == "immerse":
            dot(c, 50, 50, 8)
            for d in (20, 32):
                line(c, 50 - d, 50, 50, 50 - d, 50 + d, 50, 50, 50 + d, 50 - d, 50, t=4)
        elif k == "shower":
            line(c, 30, 40, 37, 24, 54, 19, 69, 26, 77, 40, 30, 40, t=t)
            for x in (36, 53, 70):
                line(c, x, 51, x - 7, 74 if x != 53 else 83, t=t)
        return
    # Expressions. The mirror has a separate asymmetrical frame and split plane.
    if k == "self_rejection":
        oval(P["mirror_frame"], 10, 0, 80, 100)
        oval(dark, 14, 4, 72, 92)
        oval(P["mirror_light"], 18, 8, 64, 84)
        crack = [48, 6, 57, 32, 43, 49, 56, 59, 45, 76, 50, 95]
        poly(P["mirror_dark"], *crack, 66, 85, 78, 69, 82, 49, 77, 27, 64, 11)
        line(dark, *crack, t=6)
        line(dark, 24, 42, 31, 47, 39, 46, t=5)
        line(dark, 58, 50, 66, 52, 76, 46, t=5)
        line(dark, 33, 70, 43, 65, t=5)
        line(dark, 56, 68, 65, 74, t=5)
        if px > 15:
            line(dark, 56, 32, 68, 28, 71, 20, t=3)
            line(light, 26, 31, 32, 22, t=3)
        return
    paths = {
        "impulse": [
            1,
            34,
            19,
            31,
            13,
            5,
            41,
            16,
            57,
            0,
            67,
            18,
            95,
            11,
            87,
            39,
            100,
            57,
            81,
            64,
            84,
            90,
            57,
            83,
            39,
            100,
            27,
            80,
            5,
            78,
            14,
            56,
        ],
        "impatience": [27, 6, 99, 12, 86, 73, 66, 94, 5, 88, 12, 33],
        "confusion": [
            3,
            30,
            28,
            4,
            52,
            12,
            72,
            2,
            97,
            32,
            88,
            51,
            99,
            69,
            65,
            95,
            44,
            86,
            23,
            97,
            3,
            72,
            13,
            53,
        ],
        "doubt": [2, 44, 19, 13, 61, 2, 90, 22, 99, 65, 70, 96, 27, 89],
        "disappointment": [
            7,
            34,
            25,
            11,
            75,
            11,
            93,
            34,
            99,
            78,
            75,
            95,
            25,
            95,
            1,
            78,
        ],
    }
    if k in paths:
        poly(c, *paths[k])
    elif k in ("numbness", "monotony"):
        box(c, 4, 5, 92, 90, 20 if k == "numbness" else 4)
    else:
        x, y, w, h = {
            "guilt": (3, 15, 94, 78),
            "fatigue": (0, 19, 100, 65),
            "avoidance": (1, 6, 88, 90),
            "distraction": (0, 11, 92, 87),
            "stress": (1, 7, 98, 86),
        }.get(k, (2, 2, 96, 96))
        oval(c, x, y, w, h)

    def stroke(*v):
        line(dark, *v, t=7 if px < 14 else 5)

    def eye(x, y, d):
        dot(light, x, y, d)
        dot(dark, x, y, max(5, d * 0.58))

    def frown():
        stroke(32, 74, 42, 67, 58, 67, 68, 74)

    for m in (-1, 1):
        x = 50 + m * 21
        if k == "stress":
            stroke(x + m * 10, 29, x - m * 6, 42, x + m * 10, 49)
        elif k == "anxiety":
            eye(x, 41, 15)
        elif k == "sadness":
            stroke(x + m * 12, 35, x - m * 8, 25)
            dot(dark, x, 47, 6)
        elif k == "numbness":
            stroke(x - 9, 42, x + 9, 42)
        elif k == "guilt":
            stroke(x - 9, 50, x, 55, x + 9, 50)
            stroke(x + m * 10, 39, x - m * 6, 34)
        elif k == "obsession":
            dot(dark, x, 45, 19)
            dot(light, x, 45, 13)
            dot(dark, x, 45, 8)
            if px > 14:
                dot(c, x, 45, 3)
        elif k == "impulse":
            stroke(x + 5, 22, x - 9, 40, x + 8, 38, x - 5, 55)
        elif k == "confusion":
            stroke(x - 9, 29, x + 9, 48)
            stroke(x + 9, 29, x - 9, 48)
        elif k == "disappointment":
            stroke(x - 10, 42, x, 47, x + 10, 42)
        elif k == "fatigue":
            stroke(x - 11, 42, x + 11, 42)
            dot(dark, x, 46, 5)
            if px >= 12:
                line(dark, x - 6, 55, x + 6, 55, t=3)
    if k == "stress":
        stroke(20, 69, 30, 60, 40, 69, 50, 60, 60, 69, 70, 60, 80, 69)
    elif k == "anxiety":
        oval(dark, 41, 63, 18, 23)
        poly(blue, 85, 5, 77, 23, 94, 23)
        dot(blue, 85, 23, 9)
    elif k == "sadness":
        frown()
        poly(blue, 24, 51, 15, 69, 32, 69)
        dot(blue, 24, 69, 9)
    elif k == "numbness":
        stroke(34, 68, 66, 68)
    elif k == "monotony":
        for y in (28, 50, 72):
            stroke(22, y, 78, y)
    elif k == "impatience":
        stroke(29, 28, 51, 38)
        stroke(65, 30, 82, 26)
        dot(dark, 42, 49, 6)
        dot(dark, 71, 43, 6)
        stroke(42, 72, 68, 65)
        for y in (48, 62):
            line(c, 1, y, 18, y, t=4)
    elif k == "impulse":
        poly(dark, 35, 72, 68, 56, 60, 77)
    elif k == "guilt":
        stroke(41, 75, 50, 70, 59, 75)
    elif k == "obsession":
        dot(dark, 50, 75, 6)
    elif k == "distraction":
        eye(26, 39, 12)
        eye(65, 58, 14)
        stroke(31, 73, 43, 76)
        line(light, 84, 4, 84, 24)
        line(light, 74, 14, 94, 14)
    elif k == "avoidance":
        stroke(12, 36, 32, 31)
        dot(dark, 17, 46, 6)
        dot(dark, 41, 44, 5)
        poly("#836F7A", 22, 84, 89, 30, 99, 51, 67, 93, 41, 97)
        for x in (43, 56):
            line(c, x, 84, x + 34, 51, t=3)
    elif k == "disappointment":
        stroke(19, 79, 31, 67, 50, 63, 69, 67, 81, 79)
    elif k == "comparison":
        eye(30, 44, 10)
        eye(67, 41, 22)
        stroke(34, 75, 64, 69)
    elif k == "doubt":
        stroke(18, 39, 41, 30)
        dot(dark, 32, 53, 7)
        stroke(56, 31, 63, 23, 75, 26, 78, 36, 66, 46)
        dot(dark, 66, 57, 4)
        stroke(37, 75, 56, 71)
    elif k == "confusion":
        stroke(25, 68, 41, 60, 53, 75, 72, 64)
    elif k == "fatigue":
        oval(dark, 40, 55, 20, 24)
    else:
        raise KeyError(k)


def sector(s, c, p, outer, inner, start, span):
    n = max(6, round(span * outer / 5))
    angles = [start + span * j / n for j in range(n + 1)]
    D.polygon(
        s,
        c,
        [
            (p[0] + cos(a) * r, p[1] - sin(a) * r)
            for r, seq in ((outer, angles), (inner, reversed(angles)))
            for a in seq
        ],
    )
