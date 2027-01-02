# SPDX-License-Identifier: LGPL-2.1-or-later
"""An error in one of the tree's actions leaves the document as it was, with no open transaction. While a step is open,
as it is for a tool or sketch, the actions join it, so Cancel still takes all of it back."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import tree_actions as actions  # noqa: E402


class Broken(Exception):
    pass


class FailsAfterLabel:
    """Stands for an object whose label changes, but with an error."""

    def __init__(self, obj):
        self.__dict__["obj"] = obj

    def __getattr__(self, name):
        return getattr(self.obj, name)

    def __setattr__(self, name, value):
        setattr(self.obj, name, value)
        raise Broken(name)


def state(doc):
    return [(o.Name, o.Label, o.Visibility, getattr(o, "Suppressed", None), getattr(o, "Tip", None) and o.Tip.Name)
            for o in doc.Objects]


def without_visibility(values):
    return [v[:2] + v[3:] for v in values]


def fails(run):
    try:
        run()
    except Broken:
        return
    raise AssertionError("The error did not reach the caller")


def on_call(number, real):
    """The function, with an error at one of its calls."""
    calls = []

    def replacement(*args):
        calls.append(args)
        if len(calls) == number:
            raise Broken(f"call {number}")
        return real(*args)
    return replacement


def open_pad(doc):
    """Start a new Pad, as a user does. Return the names of what it added."""
    import Part
    body = doc.getObject("Body")
    sketch = add_sketch(body, "Extra", [Part.Circle(App.Vector(12, 0, 0), App.Vector(0, 0, 1), 3)])
    doc.recompute()
    Gui.ActiveDocument.ActiveView.setActiveObject("pdbody", body)
    before = {o.Name for o in doc.Objects}
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sketch)
    Gui.runCommand("PartDesign_Pad")
    wait_until(Gui.Control.activeDialog, "the Pad tool")
    settle()
    return [o.Name for o in doc.Objects if o.Name not in before]


def cancel():
    boxes = [b for b in mw().findChildren(QtWidgets.QDialogButtonBox) if b.isVisible()]
    next(filter(None, (b.button(QtWidgets.QDialogButtonBox.Cancel) for b in boxes))).click()
    wait_until(lambda: not Gui.Control.activeDialog(), "the tool to close")
    wait(600)
    settle()


def context_menu(name):
    click(feature_tree().viewport(), row_point(row_of(name)))
    wait(300)
    feature_tree().customContextMenuRequested.emit(row_point(row_of(name)))
    return wait_until(QtWidgets.QApplication.activePopupWidget, "the context menu")


def entry(menu, text):
    return next(a for a in menu.actions() if a.text() == text)


def rename_by_key(name, label):
    click(feature_tree().viewport(), row_point(row_of(name)))
    wait(300)
    feature_tree().setFocus()
    QTest.keyClick(feature_tree(), Qt.Key_F2)
    editor = wait_until(lambda: feature_tree().findChild(QtWidgets.QLineEdit), "F2 to start renaming")
    QTest.keyClicks(editor, label)
    QTest.keyClick(editor, Qt.Key_Return)
    wait(600)


def cancel_takes_the_tool_back():
    """The real steps: a new Pad, a change in the tree, and Cancel."""
    doc = new_part()
    made = open_pad(doc)
    check(made, "The Pad tool made nothing")
    menu = context_menu("Fillet")
    check(not entry(menu, "Suppress").isEnabled(), "Suppress is enabled while a tool is open")
    menu.close()
    rename_by_key("Pocket", "Bore")
    check(doc.getObject("Pocket").Label == "Bore", "The feature was not renamed")
    check(doc.HasPendingTransaction, "Renaming closed the step of the tool")
    cancel()
    check(not [n for n in made if doc.getObject(n)], "The Pad stayed after Cancel")
    check(doc.getObject("Pocket").Label == "Pocket", "Cancel does not take back the rename made during the tool")
    menu = context_menu("Fillet")
    check(entry(menu, "Suppress").isEnabled(), "Suppress stays disabled")
    menu.close()
    App.closeDocument(doc.Name)
    wait(500)


def main():
    cancel_takes_the_tool_back()
    doc = new_part()
    panel = mw().findChild(QtWidgets.QWidget, "FeatureTreePanel")
    pad, pocket, fillet, body = (doc.getObject(n) for n in ("Pad", "Pocket", "Fillet", "Body"))
    row_of("Fillet")
    is_solid_step = actions.is_solid_step

    def rename():
        item = row_of("Pocket")
        panel.busy = True
        item.setText(0, "Bore")
        panel.busy = False
        panel.own_object = lambda _: FailsAfterLabel(pocket)
        try:
            panel.act.renamed(item, 0)
        finally:
            del panel.own_object

    def suppress():
        actions.is_solid_step = on_call(2, is_solid_step)   # the pad is suppressed by then
        try:
            actions.suppress([pad, pocket], True)
        finally:
            actions.is_solid_step = is_solid_step

    def roll():
        actions.is_solid_step = on_call(len(body.Group), is_solid_step)   # the fillet, which is shown
        try:
            actions.roll_to(body, pad)
        finally:
            actions.is_solid_step = is_solid_step

    def sweep():
        real = actions.toggle_visibility
        actions.toggle_visibility = on_call(2, real)   # the first one is shown by then
        try:
            panel.act.show_swept([o.Name for o in doc.Objects if o.Name in ("Sketch", "Sketch001")], True)
        finally:
            actions.toggle_visibility = real

    for action in (rename, suppress, roll, sweep):
        name = action.__name__
        before, undo = state(doc), list(doc.UndoNames)
        fails(action)
        check(not doc.HasPendingTransaction, f"{name}: a transaction is still open")
        check(state(doc) == before, f"{name}: the document changed: {before} -> {state(doc)}")
        check(list(doc.UndoNames) == undo, f"{name}: there is a new undo step: {doc.UndoNames}")
        wait(600)
        check(row_of("Pocket").text(0) == "Pocket", f"{name}: the tree shows another name")

    # a sweep joins the step of an open tool, and an error there leaves that step to the tool
    doc.openTransaction("Tool")
    fillet.Label = "Round"
    fails(sweep)
    check(doc.HasPendingTransaction, "The step of the tool was closed after an error")
    panel.act.show_swept(["Sketch"], False)
    check(doc.HasPendingTransaction, "The step of the tool was closed")
    doc.commitTransaction()
    check(doc.UndoNames[0] == "Tool", f"The undo steps are {doc.UndoNames}")
    doc.undo()
    check(fillet.Label == "Fillet", "Undo does not take the step of the tool back")

    # the same for every action, also while the tool has booked its step and changed nothing yet
    for action in (rename, suppress, roll, sweep):
        for changed in (False, True):
            name = f"{action.__name__} in a step {'with' if changed else 'without'} changes"
            original = state(doc)
            doc.openTransaction("Tool")
            if changed:
                fillet.Label = "Round"
            step, before = doc.getBookedTransactionID(), state(doc)
            fails(action)
            check(doc.getBookedTransactionID() == step, f"{name}: the step of the tool was closed")
            check(state(doc) == before, f"{name}: the error left a change: {before} -> {state(doc)}")
            doc.abortTransaction()
            # FreeCAD keeps the wrong earlier visibility if the first change of a step is one and it is changed back
            same = without_visibility if not changed else list
            check(same(state(doc)) == same(original), f"{name}: Cancel does not give the document back: {state(doc)}")
            for values in original:
                doc.getObject(values[0]).Visibility = values[2]
            wait(600)
    for run, what in ((lambda: actions.suppress([pocket], True), "Suppress"),
                      (lambda: actions.roll_to(body, pad), "Roll back"),
                      (lambda: panel.act.show_swept(["Sketch"], True), "Show features")):
        original = state(doc)
        doc.openTransaction("Tool")
        step = doc.getBookedTransactionID()
        run()
        check(doc.getBookedTransactionID() == step, f"{what}: the step of the tool was closed")
        check(state(doc) != original, f"{what} changed nothing")
        doc.abortTransaction()
        check(state(doc) == original, f"{what}: Cancel does not take it back: {original} -> {state(doc)}")

    # without an error, each action is one undo step
    for run, step in ((lambda: actions.suppress([pocket], True), "Suppress"),
                      (lambda: actions.roll_to(body, pad), "Roll back"),
                      (lambda: panel.act.show_swept(["Sketch"], True), "Show features")):
        before, count = state(doc), doc.UndoCount
        run()
        check(not doc.HasPendingTransaction, f"{step} is still open")
        check(doc.UndoCount == count + 1 and doc.UndoNames[0] == step, f"{step}: {doc.UndoNames}")
        check(state(doc) != before, f"{step} changed nothing")
        doc.undo()
        check(state(doc) == before, f"Undo does not take back {step}")


run(main)
