# SPDX-License-Identifier: LGPL-2.1-or-later
"""The button that makes a sketch says so, in the ribbon and in both lists of commands, not Create Datum."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import search, shown_groups  # noqa: E402

GROUP = "PartDesign_CompSketches"
ENTRIES = ["New Sketch", "Attach Sketch", "Edit Sketch"]


def button():
    return wait_until(lambda: next((b for b in ribbon().findChildren(QtWidgets.QToolButton) if b.isVisible()
                                    and getattr(b, "action", None) and b.action.data() == GROUP), None), "the button")


def names(menu):
    return [a.text().replace("&", "") for a in menu.actions() if not a.isSeparator()]


def check_button(when):
    b, new = button(), Gui.Command.get(GROUP).getAction()[0]
    check(b.text().replace("\n", " ") == "New Sketch", f"{when}: the button says {b.text()!r}")
    check("New Sketch" in b.toolTip() and "Edit Sketch" not in b.toolTip(), f"{when}: its tooltip is {b.toolTip()!r}")
    size = b.iconSize()
    check(b.icon().pixmap(size).toImage() == new.icon().pixmap(size).toImage(), f"{when}: it has another icon")
    check(names(b.menu()) == ENTRIES, f"{when}: its menu has {names(b.menu())}")


def check_click(doc):
    """A click makes a sketch, and doesn't edit the chosen one."""
    before = len(doc.findObjects("Sketcher::SketchObject"))
    b = button()
    click(b, QtCore.QPoint(b.width() // 3, 15))
    wait(1500)
    made = len(doc.findObjects("Sketcher::SketchObject")) - before
    check(made == 1, f"The button made {made} sketches")
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.ActiveDocument.resetEdit()
    wait(800)
    workbench("PartDesignWorkbench")
    wait(800)


def choose(entry):
    """Click an entry in the button's menu."""
    b = button()

    def pick():
        menu = b.menu()
        act = next(a for a in menu.actions() if a.text().replace("&", "") == entry)
        QTest.mouseClick(menu, Qt.LeftButton, Qt.NoModifier, menu.actionGeometry(act).center())
    QtCore.QTimer.singleShot(600, pick)
    arrow = QtCore.QPoint(b.width() - 5, b.height() // 2)
    QtGui.QCursor.setPos(b.mapToGlobal(arrow))
    # No release, which goes to the menu. The button itself is gone by then: the sketch has another workbench
    QTest.mousePress(b, Qt.LeftButton, Qt.NoModifier, arrow)
    wait(1500)


def check_lists():
    field = ribbon().findChild(QtWidgets.QLineEdit, "RibbonSearch")
    field.reload()
    rows = [field.model.item(i).text() for i in range(field.model.rowCount())]
    check(not [r for r in rows if "Create Datum" in r], "The search lists Create Datum")
    for name in ENTRIES:
        found = [r for r in rows if r == f"{name}   (PartDesign)"]
        check(len(found) == 1, f"The search lists {name} {len(found)} times")

    from freecad.Blueslate import settings as blueslate_settings
    commands = blueslate_settings.Commands()
    commands.fill()
    items = [commands.model.item(i) for i in range(commands.model.rowCount())]
    offered = {i.data(Qt.UserRole): i.text() for i in items}   # another Create Datum is rightly called that
    check(GROUP not in offered, f"The shortcut box offers the button as {offered.get(GROUP)}")
    check(offered.get("PartDesign_NewSketch") == "New Sketch   (PartDesign)", "The shortcut box has no New Sketch")
    commands.deleteLater()


def check_shrunken():
    """Without room, a group is one button. Its menu is there from the start and has the same names."""
    menus = [b.menu() for g in shown_groups() for b in g.findChildren(QtWidgets.QToolButton)
             if b.menu() and "New Body" in names(b.menu())]
    check(len(menus) == 1, f"{len(menus)} menus for the group with New Body")
    shown = names(menus[0])
    check("Create Datum" not in shown and all(n in shown for n in ENTRIES), f"The shrunken group has {shown}")


def main():
    doc = new_part()
    view().setActiveObject("pdbody", doc.Body)
    shot("button")
    check_button("At first")
    check_lists()
    check_shrunken()

    Gui.Selection.addSelection(doc.Sketch)
    wait(500)
    choose("Edit Sketch")
    check(Gui.ActiveDocument.getInEdit(), "Edit Sketch in the menu didn't open the sketch")
    Gui.ActiveDocument.resetEdit()
    wait(800)
    workbench("PartDesignWorkbench")
    wait(800)
    check_button("After Edit Sketch")          # FreeCAD leaves its icon on the button, which still makes a sketch
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Sketch)
    wait(500)
    check_click(doc)

    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Sketch)
    wait(500)
    search("Edit Sketch   (PartDesign)", [Qt.Key_Down, Qt.Key_Return])
    wait(1000)
    check(Gui.ActiveDocument.getInEdit(), "Edit Sketch in the search didn't open the sketch")
    Gui.ActiveDocument.resetEdit()
    wait(500)


run(main)
