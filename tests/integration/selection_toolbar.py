# SPDX-License-Identifier: LGPL-2.1-or-later
"""The selection toolbar stays out of the way: of the click, the keyboard, the camera, open tools and the tree."""
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import Runs, bar, bar_commands, pick, spin  # noqa: E402

V = App.Vector
FACE, EDGE = V(-12, -10, 10), V(0, -15, 10)


def open_bar(point=FACE):
    Gui.Selection.clearSelection()
    pos = pick(point)
    return pos, wait_until(bar, "the toolbar", 3)


def closed(when):
    wait(60)
    check(bar() is None, f"The toolbar is still there after {when}")


def check_none(when):
    """It must not open even for a moment, so look all the time."""
    clock = QtCore.QElapsedTimer()
    clock.start()
    while clock.elapsed() < 800:
        check(bar() is None, f"The toolbar opened {when}: {bar_commands()}")
        wait(5)


def none_after(point, when):
    pick(point)
    check_none(when)


def would_offer(when):
    """The selection is one that the toolbar has commands for, or the check before says nothing."""
    from freecad.Blueslate import selection as blueslate_selection
    check(blueslate_selection.Picked().commands(), f"There is nothing to offer {when}")


def reset_view():
    view().viewIsometric()
    wait(600)
    trigger("Std_ViewFitAll")
    wait(500)
    wait_still()


def check_place():
    """Never on the clicked point, always inside the free part of the view, wherever the part is."""
    from freecad.Blueslate import panels as blueslate_panels
    focus = QtWidgets.QApplication.focusWidget()
    active = QtWidgets.QApplication.activeWindow()
    before = view().getCamera()
    for dx in (-0.46, 0, 0.46):
        for dy in (-0.45, 0, 0.45):
            free = blueslate_panels.free_rect(port()) & port().visibleRegion().boundingRect()
            view().setCamera(before)
            to = QtCore.QPointF(free.center()) + QtCore.QPointF(dx * free.width(), dy * free.height())
            off, cam = screen_point(FACE) - to, blueslate_panels.Camera(view())
            pixel = cam.size / min(port().width(), port().height())
            cam.write(cam.pos + cam.x * (off.x() * pixel) - cam.y * (off.y() * pixel), cam.size)
            wait(300)
            pos, shown = open_bar()
            area = QtCore.QRect(port().mapFromGlobal(shown.mapToGlobal(QtCore.QPoint(0, 0))), shown.size())
            where = f"clicked at {pos.x()}, {pos.y()} of {port().width()} x {port().height()}"
            check(not area.adjusted(-8, -8, 8, 8).contains(pos), f"{where}: the toolbar covers the click")
            check(free.contains(area), f"{where}: the toolbar at {area} leaves the free area {free}")
            shot(f"place{dx}{dy}")
    view().setCamera(before)
    wait(300)
    check(QtWidgets.QApplication.focusWidget() is focus, "The toolbar took the keyboard focus")
    check(QtWidgets.QApplication.activeWindow() is active, "Another window is active")


def check_closing(doc):
    window = mw().windowHandle()
    open_bar()
    QTest.keyClick(window, Qt.Key_Shift)
    closed("a key press")
    check(Gui.Selection.getSelectionEx(), "Closing changed the selection")
    pos, _ = open_bar()
    scroll(pos, 120)
    closed("a scroll")
    reset_view()
    open_bar()
    check(spin(), "The first drag after a click did not turn the view")
    closed("a drag")
    reset_view()
    pick(FACE)                                 # at once, before the toolbar is there
    check(spin(), "A drag right after a click did not turn the view")
    check_none("after a drag")
    reset_view()
    open_bar()
    view().viewTop()
    wait(150)
    check(bar() is None, "The toolbar stays while the camera turns")
    reset_view()
    open_bar()
    Gui.Selection.addSelection(doc.Name, "Body", "Pad.")
    closed("another selection")
    open_bar()
    pick(EDGE)
    wait(700)
    check(bar_commands()[:1] == ["PartDesign_Fillet"], f"A second click shows {bar_commands()}")
    pick(EDGE)                                 # the same edge again
    wait(700)
    check(bar_commands()[:1] == ["PartDesign_Fillet"], f"The same edge again shows {bar_commands()}")


def check_fading():
    pos, shown = open_bar()
    opacity = []
    for away in (0, 90, 130, 300):
        QtGui.QCursor.setPos(port().mapToGlobal(pos + QtCore.QPoint(0, away)))
        wait(150)
        opacity.append(shown.graphicsEffect().opacity() if bar() else 0)
    check(opacity[0] == 1 and 1 > opacity[1] > opacity[2] > 0 == opacity[3], f"It fades like {opacity}")


def check_silent(doc):
    """Nothing for the tree, a tool, a sketch, or an empty place."""
    Gui.Selection.clearSelection()
    plane = next(f for f in doc.Body.Origin.OriginFeatures if f.Role == "XY_Plane")
    row = row_of(plane.Name)
    QTest.mouseClick(feature_tree().viewport(), Qt.LeftButton, Qt.NoModifier,
                     feature_tree().visualItemRect(row).center())
    check_none("for the tree")
    would_offer("for the tree")
    Gui.Selection.clearSelection()
    pick(FACE)
    wait(500)
    trigger("Std_SetAppearance")
    wait(500)
    none_after(EDGE, "while a tool is open")
    would_offer("while a tool is open")
    Gui.Control.closeDialog()
    wait(500)
    Gui.ActiveDocument.setEdit(doc.getObject("Sketch"))
    wait(1500)
    none_after(V(20, 5, 0), "in a sketch")
    would_offer("in a sketch")
    Gui.ActiveDocument.resetEdit()
    wait(800)
    reset_view()
    Gui.Selection.clearSelection()
    pos = port().rect().bottomRight() - QtCore.QPoint(60, 60)
    QtGui.QCursor.setPos(port().mapToGlobal(pos))
    QTest.mouseClick(port(), Qt.LeftButton, Qt.NoModifier, pos)
    check_none("for an empty place")


def check_many():
    """The toolbar costs next to nothing while many edges are selected."""
    import Part
    doc = new_document("Many")
    boxes = doc.addObject("Part::Feature", "Boxes")
    boxes.Shape = Part.makeCompound([Part.makeBox(1, 1, 1, V(2 * i, 0, 0)) for i in range(45)])
    wait(500)

    def select():
        Gui.Selection.clearSelection()
        start = time.perf_counter()
        for i in range(1, 501):
            Gui.Selection.addSelection(doc.Name, "Boxes", f"Edge{i}")
        return time.perf_counter() - start
    select()
    times = {True: [], False: []}
    for _ in range(5):                         # in turns, so that a slow spell of the computer hits both
        for shown in (True, False):
            times[shown] += [select(), select()]
            trigger("Blueslate_ToggleSelectionToolbar")
    on, off = min(times[True]), min(times[False])
    check(on - off < 0.1, f"Selecting 500 edges takes {on:.2f} s, and {off:.2f} s without the toolbar")
    App.closeDocument(doc.Name)
    wait(400)
    reset_view()                               # the other view gets its size back, and the camera moves with it


def check_switches(doc):
    open_bar()
    trigger("Blueslate_ToggleSelectionToolbar")
    closed("switching it off")
    Gui.Selection.clearSelection()
    none_after(FACE, "while switched off")
    trigger("Blueslate_ToggleSelectionToolbar")
    open_bar()
    stock = theme()
    apply_theme("FreeCAD Light")
    Gui.Selection.clearSelection()
    none_after(FACE, "under a stock theme")
    apply_theme(stock)
    reset_view()
    open_bar()
    App.closeDocument(doc.Name)                # with the toolbar open
    wait(600)
    check(bar() is None, "The toolbar outlived its document")


def main():
    doc = new_part()
    view().setCameraType("Orthographic")
    wait(500)
    reset_view()
    _, shown = open_bar()
    wait(100)
    shot("face")
    runs = Runs("Std_AlignToSelection")
    QTest.mouseClick(shown.buttons[-2], Qt.LeftButton)
    wait(800)
    check(runs.count == 1, f"One click ran the command {runs.count} times")
    runs.stop()
    reset_view()
    check_place()
    trigger("Blueslate_CollapsePanels")        # with a panel beside the view
    resize_window(760, 900)
    reset_view()
    open_bar()
    wait(100)
    shot("narrow")
    check_place()
    resize_window()
    trigger("Blueslate_CollapsePanels")
    reset_view()
    check_closing(doc)
    check_fading()
    check_silent(doc)
    check_many()
    check_switches(doc)


run(main)
