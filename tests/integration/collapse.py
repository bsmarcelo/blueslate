# SPDX-License-Identifier: LGPL-2.1-or-later
"""In a narrow window side panels collapse into a button, and come back as the user had them."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import (Paints, check_collapsed, check_open, choose_compact, dock_settings, drag_edge,  # noqa: E402
                    fold_buttons, free_width, panels_now, part_with_panels, tree_height)

FLOATING = OPTIONS["layout"].startswith("floating")


def check_centred(when, doc):
    wait(900)
    wait_still()
    centre = screen_point(doc.getObject("Body").Shape.BoundBox.Center)
    off = centre.x() - port().width() / 2, centre.y() - port().height() / 2
    check(max(map(abs, off)) <= 2, f"{when}: the part is {off} px off")


def check_limits():
    """Collapsed when less than 600 px would be left, back from 660 px, unchanged in between."""
    resize_window(1000, 900)
    taken = 1000 - free_width()
    check(taken > 200, f"The panels take {taken} px")
    for free, collapsed in ((600, False), (599, True), (630, True), (659, True), (660, False), (601, False)):
        resize_window(free + taken, 900)
        if collapsed:
            check_collapsed(f"with room for {free} px")
        else:
            check_open(f"with room for {free} px")
            check(free_width() == free, f"{free_width()} px are free, not {free}")


def check_slow_drag():
    """The panel changes once in each direction, and is never drawn in between."""
    resize_window()
    wait(500)
    for widths in (range(1400, 590, -30), range(600, 1401, 30)):
        states, paints = [bool(fold_buttons())], None
        for width in widths:
            mw().setGeometry(0, 0, width, 900)
            wait(60)
            collapsed = bool(fold_buttons())
            if collapsed != states[-1]:
                states.append(collapsed)
                if paints:
                    check(not states[-1] or paints.count == 0, "The tree was drawn while collapsed")
                    paints.stop()
                    paints = None
            if collapsed and not paints:
                paints = Paints()
            elif collapsed:
                check(paints.count == 0, f"At {width} px the tree was drawn {paints.count} times while collapsed")
        if paints:
            paints.stop()
        check(len(states) == 2, f"The panel changed {len(states) - 1} times: {states}")
        wait(600)
    check_open("after a slow drag")


def check_cycles():
    before = panels_now(), dock_settings()
    for _ in range(20):
        for width in (760, 1400):
            mw().setGeometry(0, 0, width, 900)
            wait(330)
    wait(700)
    after = panels_now(), dock_settings()
    check(after == before, f"After 20 cycles: {before} became {after}")


def check_button():
    """It opens and closes the panels without moving the view, now or at the next resize."""
    wait_still()
    before, focus = view().getCamera(), QtWidgets.QApplication.focusWidget()
    click(fold_buttons()[0])
    wait(500)
    check_open("after a click", button=True)
    check(view().getCamera() == before, "Opening the panel moved the view")
    b, p = fold_buttons()[0], mw().findChild(QtWidgets.QMdiArea)
    check(b.toolTip() == "Hide panels", f"The tooltip is {b.toolTip()!r}")
    check(QtWidgets.QApplication.focusWidget() is focus, "The button took the focus")
    shot("open")
    resize_window(700, 900)
    check_open("open and narrower", button=True)
    resize_window(760, 900)
    wait_still()
    click(b)
    wait(500)
    check_collapsed("after a second click")
    check(b.toolTip() == "Show panels" and p.geometry().contains(b.geometry()), "The button is out of place")
    click(b)                                   # a resize right after it
    mw().setGeometry(0, 0, 740, 900)
    wait(900)
    mw().setGeometry(0, 0, 760, 900)
    wait(900)
    wait_still()
    click(b)
    wait(500)
    now = camera()
    check_collapsed("after a resize while open")
    view().setCamera(before)
    old = camera()
    moved = max(abs(x - y) for x, y in zip(now["position"], old["position"], strict=True)) / old["size"]
    check(moved < 0.005 and abs(now["size"] / old["size"] - 1) < 0.005, f"A resize right after a click moved: {moved}")


def check_drag(own):
    """Dragging the panel's edge decides nothing. The next resize does."""
    if not FLOATING or OPTIONS.get("right"):
        return
    resize_window()
    resize_window(950, 900)
    check_open("at 950 px")
    drag_edge(500)
    check_open("after dragging the edge")
    resize_window(940, 900)
    check_collapsed("at the next resize")
    resize_window()
    drag_edge(own)
    resize_window(760, 900)


def check_switches():
    trigger("Blueslate_CollapsePanels")
    check_open("Collapse Panels off")
    trigger("Blueslate_CollapsePanels")
    check_collapsed("Collapse Panels on")
    choose_compact("Never")
    check_open("Never")
    choose_compact("Automatic")
    check_collapsed("Automatic")
    trigger("Blueslate_ToggleFeatureTree")
    wait(500)
    check_collapsed("with FreeCAD's tree")
    click(fold_buttons()[0])
    wait(500)
    check_open("FreeCAD's tree", button=True)
    click(fold_buttons()[0])
    trigger("Blueslate_ToggleFeatureTree")
    trigger("Blueslate_ToggleRibbon")
    click(fold_buttons()[0])
    wait(500)
    check_open("without the ribbon", button=True)
    click(fold_buttons()[0])
    trigger("Blueslate_ToggleRibbon")


def check_other_pages(doc):
    """The tree can be reached without a 3D view too."""
    App.closeDocument(doc.Name)
    wait(1000)
    for page in ("no document", "the Start page"):
        if page != "no document":
            Gui.runCommand("Start_Start")
            wait(1500)
        check(len(fold_buttons()) == 1 and tree_height() == 0, f"{page}: not collapsed")
        for _ in range(2):
            click(fold_buttons()[0])
            wait(1200)
            check_open(page, button=True)
            shot(page.replace(" ", "-"))
            click(fold_buttons()[0])
            wait(700)
            check(len(fold_buttons()) == 1 and tree_height() == 0, f"{page}: the button didn't close it")


def main():
    doc = part_with_panels()
    view().setCameraType("Orthographic")
    trigger("Std_ViewFitAll")
    wait(800)
    check_open("at the start")
    before = panels_now(), dock_settings()
    resize_window(760, 900)
    check_collapsed("at 760 px")
    check_centred("at 760 px", doc)
    shot("collapsed")
    resize_window()
    check_open("wide again")
    check((panels_now(), dock_settings()) == before, f"Wide again: {before} became {panels_now(), dock_settings()}")
    check_limits()
    check_slow_drag()
    check_cycles()
    resize_window(760, 900)
    check_button()
    check_drag(300)
    check_switches()
    check_other_pages(doc)
    resize_window()
    new_part()
    check_open("wide at the end")
    resize_window(760, 900)
    check_collapsed("before a stock theme")
    apply_theme("FreeCAD Light")
    wait(1000)
    check(not fold_buttons() and tree_height() > 50, "A stock theme didn't bring the panels back")
    left = [k for k in ("CollapsedOverlayLeft", "CollapsedOverlayRight") if param("Mod/Blueslate").GetString(k)]
    check(not left, f"Left behind: {left}")


run(main)
