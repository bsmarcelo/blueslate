# SPDX-License-Identifier: LGPL-2.1-or-later
"""After a switch to another document, the tree's old rows never act on the objects with the same names there."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403


def state(doc):
    """What the actions can change, for each object."""
    return {o.Name: (o.Label, o.Visibility, getattr(o, "Suppressed", None), getattr(o, "Tip", None) and o.Tip.Name,
                     [m.Name for m in getattr(o, "Group", [])]) for o in doc.Objects}


def changes(before, after):
    return [f"{n}: {before.get(n)} -> {after.get(n)}" for n in sorted({*before, *after})
            if before.get(n) != after.get(n)]


def restore(doc, before):
    while doc.UndoCount and state(doc) != before:
        doc.undo()
    for name, values in before.items():
        doc.getObject(name).Visibility = values[1]


def move_mouse(start, end):
    viewport = feature_tree().viewport()
    for step in range(1, 9):
        pos = start + (end - start) * step / 8
        event = QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(pos),
                                  QtCore.QPointF(viewport.mapToGlobal(pos)), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
        QtWidgets.QApplication.sendEvent(viewport, event)
        wait(20)


def press(point):
    QTest.mousePress(feature_tree().viewport(), Qt.LeftButton, Qt.NoModifier, point)


def release(point):
    QTest.mouseRelease(feature_tree().viewport(), Qt.LeftButton, Qt.NoModifier, point)


def start_rename(text):
    tree = feature_tree()
    click(tree.viewport(), row_point(row_of("Pad")))
    wait(300)
    tree.setFocus()
    QTest.keyClick(tree, Qt.Key_F2)
    editor = wait_until(lambda: tree.findChild(QtWidgets.QLineEdit), "F2 to start renaming")
    QTest.keyClicks(editor, text)
    return editor


def menu_entry(name, entry):
    """Open the context menu of a row and return one of its entries."""
    wait(300)
    click(feature_tree().viewport(), row_point(row_of(name)))
    wait(300)
    feature_tree().customContextMenuRequested.emit(row_point(row_of(name)))
    menu = wait_until(lambda: QtWidgets.QApplication.activePopupWidget(), "the context menu")
    return menu, next(a for a in menu.actions() if a.text() == entry)


def main():
    first = new_part()
    second = new_part()
    check(first.Name != second.Name and state(first).keys() == state(second).keys(), "Not two documents alike")
    found = []

    def switch():
        App.setActiveDocument(second.Name)     # as a macro or a command does it, without a click elsewhere

    def rename_then_switch():
        editor = start_rename("Renamed")
        switch()
        wait(400)                              # the rows stay while a name is being edited
        if feature_tree().findChild(QtWidgets.QLineEdit):
            QTest.keyClick(editor, Qt.Key_Return)

    def rename_then_click_tab():
        start_rename("Renamed")
        bar = mw().findChild(QtWidgets.QMdiArea).findChild(QtWidgets.QTabBar)
        at = next(i for i in range(bar.count()) if bar.tabText(i).startswith(second.Label + " "))
        click(bar, bar.tabRect(at).center())

    def roll_back():
        bar = next(r for r in rows() if r.data(0, KIND) == "bar")
        start, end = row_point(bar), row_point(row_of("Pad"))
        press(start)
        move_mouse(start, end)
        switch()
        wait(400)
        release(end)

    def move():
        start, end = row_point(row_of("Fillet")), row_point(row_of("Pocket")) - QtCore.QPoint(0, 7)
        press(start)
        move_mouse(start, end)
        check(feature_tree().target, "The fillet can't go before the pocket")
        release(end)                           # the move itself comes a moment later
        switch()

    def refuse():
        start, end = row_point(row_of("Fillet")), row_point(row_of("Pocket")) - QtCore.QPoint(0, 7)
        press(start)
        App.setActiveDocument(second.Name)
        move_mouse(start, end)
        if feature_tree().target:
            found.append("refuse: the tree offers a place in the other document")
        release(end)

    def sweep():
        start, end = row_point(row_of("Pad"), 1), row_point(row_of("Pocket"), 1)
        press(start)
        move_mouse(start, end)
        switch()
        wait(400)
        release(end)

    def click_eye():
        point = row_point(row_of("Fillet"), 1)
        switch()
        press(point)
        release(point)

    def space():
        click(feature_tree().viewport(), row_point(row_of("Fillet")))
        wait(300)
        feature_tree().setFocus()
        switch()
        QTest.keyClick(feature_tree(), Qt.Key_Space)

    def select():
        point = row_point(row_of("Pocket"))
        Gui.Selection.clearSelection()
        wait(200)
        switch()
        press(point)
        release(point)
        chosen = [(s.DocumentName, s.ObjectName) for s in Gui.Selection.getCompleteSelection()]
        if any(name == second.Name for name, _ in chosen):
            found.append(f"select: {chosen}")

    def suppress():
        menu, entry = menu_entry("Fillet", "Suppress")
        switch()
        wait(400)
        entry.trigger()
        menu.close()

    def suppress_late():
        point = row_point(row_of("Fillet"))
        switch()
        feature_tree().customContextMenuRequested.emit(point)
        menu = QtWidgets.QApplication.activePopupWidget()
        if menu:
            next(a for a in menu.actions() if a.text() == "Suppress").trigger()
            menu.close()

    def roll_to_here():
        menu, entry = menu_entry("Pad", "Roll to Here")
        switch()
        wait(400)
        entry.trigger()
        menu.close()

    def hide():
        menu, entry = menu_entry("Fillet", "Hide")
        switch()
        wait(400)
        entry.trigger()
        menu.close()

    def delete():
        menu, entry = menu_entry("Fillet", "Delete")
        Gui.Selection.addSelection(second.Name, "Body", "Fillet.")   # Delete would take what is selected there
        switch()
        wait(400)
        entry.trigger()
        menu.close()

    def delete_key():
        click(feature_tree().viewport(), row_point(row_of("Fillet")))
        wait(300)
        switch()
        Gui.runCommand("Std_Delete")

    def edit():
        point = row_point(row_of("Fillet"))
        click(feature_tree().viewport(), point)
        wait(300)
        switch()
        QTest.mouseDClick(feature_tree().viewport(), Qt.LeftButton, Qt.NoModifier, point)
        wait(500)
        opened = second_gui.getInEdit()
        if opened:
            found.append(f"edit: {opened.Object.Name} is open in the other document")
        for d in (first_gui, second_gui):
            if d.getInEdit():
                d.resetEdit()
        Gui.Control.closeDialog()

    first_gui, second_gui = Gui.getDocument(first.Name), Gui.getDocument(second.Name)
    for action in (rename_then_switch, rename_then_click_tab, roll_back, move, refuse, sweep, click_eye, space, select,
                   suppress, suppress_late, roll_to_here, hide, delete, delete_key, edit):
        App.setActiveDocument(first.Name)
        Gui.Selection.clearSelection()
        wait(500)
        name = action.__name__
        mine, other = state(first), state(second)
        try:
            action()
            wait(700)
        except Exception:
            found.append(f"{name}: {traceback.format_exc().splitlines()[-1]}")
        for box in mw().findChildren(QtWidgets.QMessageBox):
            found.append(f"{name}: message {box.text()!r}")
            box.close()
        hit = changes(other, state(second))
        if hit:
            found.append(f"{name}: changed the other document: {hit}")
        own = changes(mine, state(first))
        if name.startswith("rename"):
            if first.getObject("Pad").Label != "Renamed" or len(own) != 1:
                found.append(f"{name}: in its own document: {own}")
        elif own:
            found.append(f"{name}: changed its own document: {own}")
        if App.ActiveDocument is not second:
            found.append(f"{name}: the other document is not active")
        restore(first, mine)
        restore(second, other)
        wait(200)
    check(not found, "\n".join(found))


run(main)
