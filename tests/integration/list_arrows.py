# SPDX-License-Identifier: LGPL-2.1-or-later
"""Entries that can be opened have an arrow, in every list of FreeCAD's and not only in the model tree."""
import os
import sys
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403


def entries(view, parent=None):
    """Every entry that is shown in a list, from top to bottom."""
    model, parent = view.model(), parent or view.rootIndex()
    for row in range(model.rowCount(parent)):
        index = model.index(row, 0, parent)
        yield index
        if view.isExpanded(index):
            yield from entries(view, index)


def arrow_place(view, index):
    """The square just left of an entry, where its arrow belongs."""
    row = view.visualRect(index)
    return QtCore.QRect(row.left() - view.indentation(), row.top(), view.indentation(), row.height())


def arrow(view, index):
    """What is drawn there, as the places of the pixels that stand out."""
    place = arrow_place(view, index).adjusted(1, 1, -1, -1)  # without the lines between the rows
    image = view.viewport().grab(place).toImage()
    back = image.pixelColor(0, 0)
    return {(x, y) for x in range(image.width()) for y in range(image.height())
            if sum(abs(a - b) for a, b in zip(image.pixelColor(x, y).getRgb(), back.getRgb(), strict=True)) > 90}


def check_arrows(view, where):
    """Arrows beside the entries that open, none beside the others, and a click on one works."""
    model = view.model()
    shown = [i for i in entries(view) if view.viewport().rect().contains(arrow_place(view, i))]
    parents = [i for i in shown if model.hasChildren(i)]
    check(parents, f"{where}: nothing can be opened")
    for index in shown:
        drawn = arrow(view, index)
        check(bool(drawn) == model.hasChildren(index),
              f"{where}: {index.data()!r} can{'' if model.hasChildren(index) else 't'} be opened, "
              f"but its arrow has {len(drawn)} pixels")
    index = QtCore.QPersistentModelIndex(parents[0])
    before, was_open = arrow(view, parents[0]), view.isExpanded(parents[0])
    for turn in (1, 2):
        now = model.index(index.row(), index.column(), index.parent())
        click(view.viewport(), arrow_place(view, now).center())
        check(view.isExpanded(now) == (was_open if turn == 2 else not was_open),
              f"{where}: click {turn} on the arrow of {now.data()!r} did nothing")
        QtGui.QCursor.setPos(view.mapToGlobal(QtCore.QPoint(view.width() - 5, view.height() - 5)))
        wait(300)
        check((arrow(view, now) == before) == (turn == 2), f"{where}: the arrow looks the same open and closed")


def in_dialog(open_it, where):
    """Check the first list with entries to open, in a dialog, which may or may not block until it closes."""
    errors, looked = [], []

    def look():
        dialog = next((w for w in QtWidgets.QApplication.topLevelWidgets()
                       if w.isVisible() and isinstance(w, QtWidgets.QDialog)), None)
        try:
            check(dialog, f"{where}: no dialog")
            found = [v for v in dialog.findChildren(QtWidgets.QTreeView) if v.isVisible()
                     and any(v.model().hasChildren(i) for i in entries(v))]
            check(found, f"{where}: no list")
            shot(where)
            check_arrows(found[0], where)
        except Exception:
            errors.append(traceback.format_exc())
        finally:
            looked.append(True)
            if dialog:
                dialog.reject()
    QtCore.QTimer.singleShot(1500, look)
    open_it()
    wait_until(lambda: looked, where)
    check(not errors, "".join(errors))
    wait(300)


def properties():
    """The property list of a selected body."""
    Gui.Selection.addSelection(App.ActiveDocument.Body)
    wait(600)
    bar, tab = next((b, i) for b in feature_tree().window().findChildren(QtWidgets.QTabBar)
                    for i in range(b.count()) if b.tabText(i) == "Properties")
    click(bar, bar.tabRect(tab).center())
    wait(500)
    return wait_until(lambda: next((v for v in mw().findChildren(QtWidgets.QTreeView) if v.isVisible()
                                    and v.metaObject().className() == "Gui::PropertyEditor::PropertyEditor"), None),
                      "the property list")


def main():
    in_dialog(lambda: Gui.showPreferences("General", 0), "preferences")
    in_dialog(lambda: trigger("Std_DlgParameter"), "parameters")
    arrange_docked()
    new_part()
    view = properties()
    shot("properties")
    check_arrows(view, "properties")
    in_dialog(lambda: Gui.runCommand("Material_Edit"), "materials")


run(main)
