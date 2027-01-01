# SPDX-License-Identifier: LGPL-2.1-or-later
"""In a narrow window the ribbon shows only whole workbench tabs, with arrows that can be seen."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import arrows, tab_bar  # noqa: E402


def colours(rect):
    """The colours in a part of the tab bar, except for its lowest and highest rows."""
    rect = QtCore.QRect(tab_bar().mapTo(mw(), rect.topLeft()), rect.size()).adjusted(0, 2, 0, -2)
    image = mw().grab(rect).toImage()          # the bar alone would have no background
    return {image.pixelColor(x, y).getRgb()[:3] for x in range(image.width()) for y in range(image.height())}


def difference(one, other):
    return sum(abs(a - b) for a, b in zip(one, other, strict=True))


def check_shown(where):
    """Whole tabs are there, and nothing of the others."""
    bar = tab_bar()
    bar.repaint()
    wait(100)
    found, end = arrows(), min((a.x() for a in arrows()), default=bar.width())
    view = QtCore.QRect(0, 0, end, bar.height())
    whole = 0
    for i in range(bar.count()):
        rect = bar.tabRect(i)
        seen = rect & view
        if seen.width() >= rect.width() - 1:   # Qt can leave out a pixel, which is empty anyway
            whole += 1
            check(len(colours(rect)) > 5, f"{where}: {bar.tabText(i)} fits, but isn't shown")
        elif seen.width() > 0:
            check(len(colours(seen)) == 1, f"{where}: {seen.width()} px of {bar.tabText(i)} are shown")
    check(whole, f"{where}: no whole tab")
    for a in found:
        drawn = colours(a.geometry())
        contrast = max(difference(c, d) for c in drawn for d in drawn)
        check((contrast > 200) == a.isEnabled(), f"{where}: {a.objectName()} {a.isEnabled()}: contrast {contrast}")
    check(any(a.isEnabled() for a in found) == bool(found), f"{where}: both arrows are off")
    return whole


def cut_tab():
    """The middle of the part of a tab that would be cut, and its name."""
    bar, end = tab_bar(), min(a.x() for a in arrows())
    for i in range(bar.count()):
        seen = bar.tabRect(i) & QtCore.QRect(0, 0, end, bar.height())
        if 6 < seen.width() < bar.tabRect(i).width() - 1:
            return seen.center(), bar.tabText(i)
    return None, None


def check_cut_click(where):
    """A click where a tab is left out opens nothing. The wheel still scrolls there."""
    point, name = cut_tab()
    if not point:
        return False
    window, before = mw().windowHandle(), Gui.activeWorkbench().name()
    at = tab_bar().mapToGlobal(point)
    QtGui.QCursor.setPos(at)
    QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, window.mapFromGlobal(at))
    wait(1000)
    check(Gui.activeWorkbench().name() == before, f"{where}: a click beside the tabs opened {name}")
    places = tab_bar().tabRect(0).x()
    up = next(a for a in arrows() if a.objectName() == "ScrollLeftButton").isEnabled()
    QTest.wheelEvent(window, QtCore.QPointF(window.mapFromGlobal(at)), QtCore.QPoint(0, 120 if up else -120))
    wait(300)
    check(tab_bar().tabRect(0).x() != places, f"{where}: the wheel doesn't scroll there")
    check_shown(where + " after the wheel")
    return True


def main():
    new_part()
    clicked = 0
    for name in ("PartDesign", "BIM", "Assembly"):
        workbench(name + "Workbench")
        for width in (1400, 1000, 900, 640):
            resize_window(width, 900)
            where = f"{name}, {width} px"
            shown = check_shown(where)
            bar = tab_bar()
            check((shown == bar.count()) == (not arrows()), f"{where}: {shown} tabs and {len(arrows())} arrows")
            shot(where)
            current = bar.tabRect(bar.currentIndex())
            check(current.left() >= 0 and (not arrows() or current.right() <= min(a.x() for a in arrows())),
                  f"{where}: the current tab is cut")
            if arrows():
                clicked += check_cut_click(where)
                for side in ("Right", "Left"):     # all the way with the arrows
                    for _ in range(bar.count()):
                        arrow = next(a for a in arrows() if a.objectName() == f"Scroll{side}Button")
                        if arrow.isEnabled():
                            click(arrow)
                            check_shown(f"{where}, {side}")
    check(clicked, "No tab was cut at any width")


run(main)
