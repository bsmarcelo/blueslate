# SPDX-License-Identifier: LGPL-2.1-or-later
"""The mouse wheel over the workbench tabs scrolls them if they don't fit, and never marks another workbench."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import arrows, tab_bar  # noqa: E402


def turn(delta, times=1):
    """Turn the wheel over the middle of the tabs."""
    window, bar = mw().windowHandle(), tab_bar()
    at = bar.mapToGlobal(bar.rect().center())
    QtGui.QCursor.setPos(at)
    for _ in range(times):
        QTest.wheelEvent(window, QtCore.QPointF(window.mapFromGlobal(at)), delta)
        wait(60)
    wait(300)


def swipe(pixels):
    """A touchpad's sideways swipe. QTest has no such device."""
    kind = QtGui.QInputDevice.Capability
    pad = QtGui.QPointingDevice("Touchpad", 1, QtGui.QInputDevice.DeviceType.TouchPad,
                                QtGui.QPointingDevice.PointerType.Finger, kind.Scroll | kind.PixelScroll, 2, 2)
    bar, delta = tab_bar(), QtCore.QPoint(pixels, 0)
    at = QtCore.QPointF(bar.rect().center())
    event = QtGui.QWheelEvent(at, QtCore.QPointF(bar.mapToGlobal(at)), delta, delta, Qt.NoButton, Qt.NoModifier,
                              Qt.ScrollUpdate, False, Qt.MouseEventNotSynthesized, pad)
    QtWidgets.QApplication.sendEvent(bar, event)
    wait(100)


def check_mark(where):
    marked, name = tab_bar().tabData(tab_bar().currentIndex()), Gui.activeWorkbench().name()
    check(marked == name, f"{where}: {marked} is marked, but {name} is open")
    check(name == "PartDesignWorkbench", f"{where}: the wheel opened {name}")


def place(index):
    return tab_bar().tabRect(index).left()


def in_view(index):
    rect = tab_bar().tabRect(index)
    return rect.left() >= 0 and rect.right() <= min((a.x() for a in arrows()), default=tab_bar().width())


def main():
    new_part()
    workbench("PartDesignWorkbench")
    last = tab_bar().count() - 1
    for width, height in ((1400, 900), (760, 900), (760, 440)):    # the last one shows only the tabs
        resize_window(width, height)
        where = f"{width} x {height}"
        check(bool(arrows()) == (width == 760), f"{where}: the scroll arrows are {arrows()}")
        for down, up in ((QtCore.QPoint(0, -120), QtCore.QPoint(0, 120)),
                         (QtCore.QPoint(-120, 0), QtCore.QPoint(120, 0))):
            before = place(0)
            turn(down)
            check_mark(f"{where}, one step")
            check((place(0) < before) == bool(arrows()), f"{where}: the first tab went from {before} to {place(0)}")
            turn(down, last)
            check_mark(f"{where}, down")
            check(in_view(last), f"{where}: the wheel doesn't lead to the last tab")
            if arrows():
                shot(f"{where} scrolled")
            turn(up, last + 1)
            check_mark(f"{where}, up")
            check(in_view(0), f"{where}: the wheel doesn't lead back to the first tab")
        before = place(0)
        turn(QtCore.QPoint(0, -40), 2)         # a fine wheel sends parts of a step
        check(place(0) == before, f"{where}: a part of a step scrolled the tabs")
        turn(QtCore.QPoint(0, -40))
        check((place(0) < before) == bool(arrows()), f"{where}: three parts did not add up to a step")
        turn(QtCore.QPoint(0, 120), last)
        check_mark(f"{where}, parts of a step")
        before = place(0)
        swipe(-15)
        check(place(0) == before - 15 * bool(arrows()), f"{where}: a swipe of 15 px moved {before - place(0)} px")
        check_mark(f"{where}, a swipe")
    resize_window()
    other = next(i for i in range(last + 1) if tab_bar().tabData(i) == "SketcherWorkbench")
    click(tab_bar(), tab_bar().tabRect(other).center())
    wait_until(lambda: Gui.activeWorkbench().name() == "SketcherWorkbench", "Sketcher after a click on its tab")


run(main)
