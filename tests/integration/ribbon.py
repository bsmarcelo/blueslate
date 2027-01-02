# SPDX-License-Identifier: LGPL-2.1-or-later
"""Buttons, tabs and command search work, and no workbench overflows the ribbon."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import check_no_overflow, groups, search, tab_bar  # noqa: E402

WORKBENCHES = ("Draft", "BIM", "TechDraw", "CAM", "Assembly", "Fem", "Spreadsheet", "Mesh")


def button(command):
    """The ribbon button that mirrors a FreeCAD command."""
    wanted = action(command)
    return next((b for b in ribbon().findChildren(QtWidgets.QToolButton)
                 if b.isVisible() and getattr(b, "action", None) == wanted), None)


def holds_widgets(toolbar):
    return any(isinstance(a, QtWidgets.QWidgetAction) and a.isVisible() for a in toolbar.actions())


def main():
    before = len(App.listDocuments())
    click(wait_until(lambda: button("Std_New"), "the New button"))
    wait_until(lambda: len(App.listDocuments()) == before + 1, "the New button to make a document")
    body = wait_until(lambda: (b := button("PartDesign_Body")) and b.isEnabled() and b, "the Body button")
    click(body, QtCore.QPoint(body.width() // 2, 12))   # the lower part of a button may open a menu
    wait_until(lambda: App.ActiveDocument.getObjectsByLabel("Body"), "the button to make a body")

    for command in ("PartDesign_Pad", "PartDesign_Pocket"):
        found = wait_until(lambda c=command: button(c), f"the button of {command}")
        check(found.objectName() == "RibbonLarge", f"{command} has no large button")
    pad, pocket = (button(c).mapTo(mw(), QtCore.QPoint()).x() for c in ("PartDesign_Pad", "PartDesign_Pocket"))
    check(0 < pocket - pad < 100, f"Pocket is not next to Pad: {pad}, {pocket}")

    bar = tab_bar()
    index = next(i for i in range(bar.count()) if bar.tabData(i) == "SketcherWorkbench")
    click(bar, bar.tabRect(index).center())
    wait_until(lambda: Gui.activeWorkbench().name() == "SketcherWorkbench", "a tab to change workbench")

    for keys in ([Qt.Key_Return], [Qt.Key_Down, Qt.Key_Return]):   # typed, and picked from the list
        before = len(App.listDocuments())
        search("New Document", keys)
        made = len(App.listDocuments()) - before
        check(made == 1, f"Search ran the command {made} times")

    for name in WORKBENCHES:
        workbench(name + "Workbench")
        wait_until(lambda name=name: Gui.activeWorkbench().name() == name + "Workbench", name)
        wait(800)
        shot(name)
        check(groups().isVisible(), f"{name}: no ribbon")
        check_no_overflow(name)
        if name == "Draft":
            tray = [t for t in mw().findChildren(QtWidgets.QToolBar)
                    if t is not ribbon() and t.objectName() != "Workbench" and holds_widgets(t)]
            check("Draft tray" in [t.objectName() for t in tray], "Draft has no tray")
            check(all(t.isVisible() and t.height() > 10 and t.width() > 10 for t in tray),
                  f"The tray is hidden: {[(t.objectName(), t.width(), t.height()) for t in tray]}")


run(main)
