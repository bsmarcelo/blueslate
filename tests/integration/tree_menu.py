# SPDX-License-Identifier: LGPL-2.1-or-later
"""Hide, Suppress and Appearance in the tree's menu apply to every selected row. The tree can be rebuilt while its menu
is open, and the entries then act on the new rows. Edit Sketch reports a sketch that can't be opened."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import tree_actions as actions  # noqa: E402


def select(*names):
    """Click the first row and Ctrl+click the others."""
    Gui.Selection.clearSelection()
    wait(300)
    for i, name in enumerate(names):
        QTest.mouseClick(feature_tree().viewport(), Qt.LeftButton, Qt.ControlModifier if i else Qt.NoModifier,
                         row_point(row_of(name)))
        wait(150)
    chosen = {r.data(0, NAME) for r in feature_tree().selectedItems()}
    check(chosen == set(names), f"Selected {chosen}, not {names}")


def menu(name, entry):
    feature_tree().customContextMenuRequested.emit(row_point(row_of(name)))
    popup = wait_until(lambda: QtWidgets.QApplication.activePopupWidget(), "the context menu")
    found = next((a for a in popup.actions() if a.text() == entry), None)
    check(found, f"No {entry!r} for {name}: {[a.text() for a in popup.actions()]}")
    found.trigger()
    popup.close()
    wait(500)


def open_menu(name):
    feature_tree().customContextMenuRequested.emit(row_point(row_of(name)))
    return wait_until(lambda: QtWidgets.QApplication.activePopupWidget(), "the context menu")


def use(popup, entry):
    next(a for a in popup.actions() if a.text() == entry).trigger()
    popup.close()
    wait(700)
    settle()


def rebuild():
    """As after a recompute: every row is deleted and made again."""
    panel = mw().findChild(QtWidgets.QWidget, "FeatureTreePanel")
    panel.rebuild()
    wait(200)


def close_editing():
    Gui.ActiveDocument.resetEdit()
    Gui.Control.closeDialog()
    wait(700)
    settle()


def rebuild_while_open(doc):
    Gui.Selection.clearSelection()
    wait(300)
    popup = open_menu("Pocket")
    rebuild()
    use(popup, "Rename")
    editor = wait_until(lambda: feature_tree().findChild(QtWidgets.QLineEdit), "Rename to open the field")
    QTest.keyClicks(editor, "Bore")
    QTest.keyClick(editor, Qt.Key_Return)
    wait(700)
    check(doc.getObject("Pocket").Label == "Bore", "Rename after a rebuild did nothing")
    doc.undo()
    wait(500)

    for name, entry in (("Fillet", "Edit Feature"), ("Sketch", "Edit Sketch"), ("Pad", "Edit Sketch")):
        row_of("Pad").setExpanded(True)
        popup = open_menu(name)
        rebuild()
        use(popup, entry)
        opened = Gui.ActiveDocument.getInEdit()
        wanted = "Sketch" if entry == "Edit Sketch" else name
        check(opened and opened.Object.Name == wanted, f"{entry} of {name} did not open {wanted}")
        close_editing()

    popup = open_menu("Fillet")
    rebuild()
    use(popup, "Suppress")
    check(doc.getObject("Fillet").Suppressed, "Suppress after a rebuild did nothing")
    doc.undo()
    wait(500)

    box = doc.addObject("Part::Box", "Box")
    doc.recompute()
    wait(500)
    popup = open_menu("Box")
    doc.removeObject(box.Name)
    rebuild()
    use(popup, "Rename")
    check(not feature_tree().findChild(QtWidgets.QLineEdit), "Rename opened a field for a deleted object")


def edit_sketch_reports_errors(doc):
    class Stuck:
        """A sketch whose tool fails to open."""
        Label = "Stuck sketch"
        Name = "Sketch"

        class ViewObject:
            @staticmethod
            def doubleClicked():
                raise RuntimeError("no tool today")

    opened = actions.Actions.open
    actions.Actions.open = lambda self, obj: opened(self, Stuck)
    try:
        row_of("Pad").setExpanded(True)
        use(open_menu("Pad"), "Edit Sketch")
    finally:
        actions.Actions.open = opened
    check(report().count("Stuck sketch could not be opened: RuntimeError: no tool today") == 1,
          f"The Report view says: {report()}")


def main():
    doc = new_part()
    sketch, pad, pocket, fillet = (doc.getObject(n) for n in ("Sketch", "Pad", "Pocket", "Fillet"))
    row_of("Pad").setExpanded(True)
    features = pad, pocket, fillet

    select("Pad", "Pocket", "Fillet")
    menu("Fillet", "Hide")                     # the fillet is shown and the others are hidden already
    check(not any(o.Visibility for o in features), "Hide left a selected feature visible")
    select("Pad", "Sketch")
    menu("Sketch", "Show")
    check(pad.Visibility and sketch.Visibility, "Show left a selected row hidden")
    menu("Pad", "Hide")
    check(not pad.Visibility and not sketch.Visibility, "Hide left a selected row visible")

    fillet.Visibility = True
    wait(300)
    select("Pad", "Sketch")
    menu("Fillet", "Hide")                     # not part of the selection
    check(not fillet.Visibility, "Hide did not work on a row outside the selection")

    select("Pocket", "Fillet", "Sketch")       # a sketch can't be suppressed
    menu("Fillet", "Suppress")
    check(pocket.Suppressed and fillet.Suppressed and not pad.Suppressed, "Not every selected feature is suppressed")
    doc.undo()
    wait(500)
    check(not pocket.Suppressed and not fillet.Suppressed, "One undo did not bring all features back")
    pocket.Suppressed = True
    doc.recompute()
    wait(500)
    select("Pocket", "Fillet")
    menu("Fillet", "Suppress")                 # one was suppressed already
    check(pocket.Suppressed and fillet.Suppressed, "Suppress switched a suppressed feature on again")
    menu("Fillet", "Unsuppress")
    check(not pocket.Suppressed and not fillet.Suppressed, "Unsuppress missed a selected feature")

    select("Pad", "Fillet")
    menu("Fillet", "Appearance")
    used = {o.Name for o in Gui.Selection.getSelection()}
    check(used == {"Pad", "Fillet"}, f"Appearance is for {used}")
    for w in QtWidgets.QApplication.topLevelWidgets():
        if isinstance(w, QtWidgets.QDialog) and w.isVisible():
            w.close()
    Gui.Control.closeDialog()
    wait(500)

    rebuild_while_open(doc)
    edit_sketch_reports_errors(doc)


run(main)
