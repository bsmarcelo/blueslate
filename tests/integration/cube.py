# SPDX-License-Identifier: LGPL-2.1-or-later
"""The navigation cube has the theme's colours, its text is readable, and the user's own settings come back."""
import collections
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403

CUBE = param("NaviCube")
OWN = {"BaseColor": 0x336655ff, "EmphaseColor": 0xffee00ff, "HiliteColor": 0, "InactiveOpacity": 35}
UNSET = dict.fromkeys(OWN)


def settings():
    """What is set for the cube; None where nothing is."""
    kinds = {name: kind for kind, name, _ in CUBE.GetContents() or []}
    return {key: None if key not in kinds else CUBE.GetInt(key) if kinds[key] == "Integer" else CUBE.GetUnsigned(key)
            for key in OWN}


def expect(wanted, when):
    check(settings() == wanted, f"{when}: the cube has {settings()}, not {wanted}")


def rgb(packed):
    return [packed >> shift & 255 for shift in (24, 16, 8)]


def mix(top, bottom, alpha):
    return [t * alpha + b * (1 - alpha) for t, b in zip(top, bottom, strict=True)]


def contrast(one, two):
    def light(colour):
        parts = [c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in colour]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
    low, high = sorted((light(one), light(two)))
    return (high + 0.05) / (low + 0.05)


def corner():
    """The part of the 3D view with the cube, as {position: colour}."""
    screen = QtGui.QGuiApplication.primaryScreen()
    at = port().mapToGlobal(QtCore.QPoint(port().width() - 150, 10))
    image = screen.grabWindow(0, at.x(), at.y(), 140, 140).toImage()
    return {(x, y): image.pixelColor(x, y).getRgb()[:3] for x in range(140) for y in range(140)}


def near(one, two):
    return all(abs(a - b) <= 4 for a, b in zip(one, two, strict=True))


def check_drawn(name, state, face, text):
    """The face and its text are on the screen in these colours, and differ enough."""
    pixels = collections.Counter(corner().values())
    drawn = sum(n for colour, n in pixels.items() if near(colour, face))
    check(drawn > 500, f"{name}, {state}: {drawn} pixels are {face}; most are {pixels.most_common(4)}")
    check(any(near(colour, text) for colour in pixels), f"{name}, {state}: nothing is drawn in {text}")
    check(contrast(face, text) >= 4.5, f"{name}, {state}: the contrast is {contrast(face, text):.2f}")


def check_cube(name):
    now = settings()
    check(all(v is not None for v in now.values()), f"{name} does not set everything: {now}")
    base, text, bright = (rgb(now[k]) for k in ("BaseColor", "EmphaseColor", "HiliteColor"))
    alpha = now["InactiveOpacity"] / 100
    view().viewTop()
    point_at(QtCore.QPoint(60, port().height() - 60))
    wait_still()
    shot(f"{name}-resting".replace(" ", "-"))
    empty = QtGui.QColor(*next(iter(corner().values()))).getRgb()[:3]   # what shines through
    face = mix(base, empty, alpha)
    check_drawn(name, "resting", face, mix(text, face, alpha))
    middle = [p for p, colour in corner().items() if near(colour, face)]
    x, y = (sum(p[i] for p in middle) / len(middle) for i in (0, 1))
    point_at(QtCore.QPoint(port().width() - 150 + round(x), 10 + round(y)))
    shot(f"{name}-highlighted".replace(" ", "-"))
    check_drawn(name, "highlighted", bright, text)


def point_at(pos):
    QtGui.QCursor.setPos(port().mapToGlobal(pos))
    for step in (3, 2, 1, 0):                  # the cube waits for a few moves on the same face
        QTest.mouseMove(port(), pos + QtCore.QPoint(step, 0))
        wait(60)
    wait(500)


def main():
    if PHASE == 2:                             # the switch back can come after a restart
        check(theme() == "Blueslate Light", f"Started with {theme()}")
        new_document()
        apply_theme("FreeCAD Light")
        expect(OWN, "Own settings, after a restart")
        return
    new_document()                             # empty, so that only the background is behind the cube
    expect(UNSET, "At the start")
    apply_theme("Blueslate Dark")
    check_cube("Blueslate Dark")
    apply_theme("FreeCAD Dark")
    expect(UNSET, "FreeCAD Dark, with nothing set before")
    apply_theme("Blueslate Light")
    check_cube("Blueslate Light")
    apply_theme("FreeCAD Light")
    stock = dict(UNSET, BaseColor=0xf2f2f2ff)
    expect(stock, "FreeCAD Light, which sets one colour itself")

    for key, own in OWN.items():
        CUBE.SetInt(key, own) if key == "InactiveOpacity" else CUBE.SetUnsigned(key, own)
    apply_theme("Blueslate Dark")
    apply_theme("Blueslate Light")
    check(settings() != OWN, "The theme did not set the cube")
    apply_theme("FreeCAD Dark")
    expect(OWN, "Own settings, after both themes")
    apply_theme("Blueslate Light")


run(main)
