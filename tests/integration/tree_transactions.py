# SPDX-License-Identifier: LGPL-2.1-or-later
"""An error in one of the tree's actions leaves the document as it was, with no open transaction."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from freecad.Blueslate import blueslate_tree_actions as actions  # noqa: E402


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


def main():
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
