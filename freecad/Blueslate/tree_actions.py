# SPDX-License-Identifier: LGPL-2.1-or-later
"""What the feature tree does to the document: showing, editing, renaming, rolling back, moving, and its menu."""
import contextlib

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

from . import reorder
from .tree_outline import claimed, is_a, is_shown, is_solid_step, origin_of
from .tree_rows import KEY, KIND, NAME

Qt = QtCore.Qt
translate = App.Qt.translate


def step_is_open(doc):
    """Whether a tool or sketch has a step open already. FreeCAD can book one before the first change."""
    return doc.HasPendingTransaction or bool(doc.getBookedTransactionID())


@contextlib.contextmanager
def undo_step(doc, name, *changes):
    """Everything inside is one step for undo, or part of the step that is open already. Opening another one would
    commit that step, and its Cancel would take nothing back. An error takes back what was done so far.

    `changes` are the (object, property) that can change inside, besides what is shown. Only an open step needs them.
    """
    if not step_is_open(doc):
        doc.openTransaction(name)
        try:
            yield
        except Exception:
            doc.abortTransaction()
            raise
        doc.commitTransaction()
        return
    shown = [(o, "Visibility") for o in doc.Objects if hasattr(o, "Visibility")]
    before = [(obj, prop, getattr(obj, prop)) for obj, prop in [*changes, *shown]]
    try:
        yield
    except Exception:
        for obj, prop, value in before:        # aborting would take back all that the tool has done
            if getattr(obj, prop) != value:
                setattr(obj, prop, value)
        doc.recompute()
        raise


def roll_to(body, tip):
    """Make `tip` the last active feature. None rolls back to before the first one."""
    if body.Tip == tip:
        return
    with undo_step(body.Document, translate("Blueslate", "Roll back"), (body, "Tip")):
        for o in body.Group:
            if is_solid_step(o) and o is not tip and o.ViewObject.Visibility:
                o.ViewObject.Visibility = False
        body.Tip = tip
        if tip:
            tip.ViewObject.Visibility = True
        body.Document.recompute()


def toggle_visibility(obj):
    show = not is_shown(obj)
    origin = origin_of(obj) if is_a(obj, "App::DatumElement") else None
    if show and origin and not origin.Visibility:
        for o in origin.OriginFeatures:    # show this one, not the whole origin
            o.Visibility = False
        origin.Visibility = True
    obj.Visibility = show


def set_shown(objects, show):
    for obj in objects:
        if is_shown(obj) != show:
            toggle_visibility(obj)


def suppress(objects, on):
    doc = objects[0].Document
    changes = [(obj, "Suppressed") for obj in objects if hasattr(obj, "Suppressed")]
    with undo_step(doc, translate("Blueslate", "Suppress"), *changes):
        for obj in objects:
            if is_solid_step(obj) and hasattr(obj, "Suppressed"):
                obj.Suppressed = on
        doc.recompute()


def command(name, *objects):
    if objects:
        Gui.Selection.clearSelection()
        for obj in objects:
            Gui.Selection.addSelection(obj)
    Gui.runCommand(name)


class Actions(QtCore.QObject):
    """The user's clicks, keys and menu entries in the tree of a panel."""

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel

    def clicked(self, item, column):
        obj = self.panel.object(item)
        if column == 1 and obj and not item.icon(1).isNull():
            toggle_visibility(obj)

    def toggle_selected(self):
        """Hide the selected rows that are shown, and show the others."""
        rows = [r for r in self.panel.tree.selectedItems() if not r.icon(1).isNull()]
        found = {r.data(0, NAME): self.panel.object(r) for r in rows}
        # look at all of them first: showing one feature of a body hides another
        before = [(obj, is_shown(obj)) for obj in found.values() if obj]
        for obj, shown in before:
            set_shown([obj], not shown)

    def show_swept(self, names, show):
        """Show or hide all of them as one undo step."""
        doc = self.panel.doc()
        found = [o for o in (doc.getObject(n) for n in names) if o] if doc else []
        self.panel.schedule()                  # also after an error: the sweep has drawn the eyes already
        if found:
            name = translate("Blueslate", "Show features") if show else translate("Blueslate", "Hide features")
            with undo_step(doc, name):
                set_shown(found, show)

    def edit(self, item, column=0):
        obj, kind = self.panel.object(item), item.data(0, KIND)
        if column == 1 or not obj or kind == "bar":
            return
        if kind == "material":
            return command("Std_SetMaterial", obj)
        if kind != "plane":
            self.open(obj)

    def open(self, obj):
        """Open an object for editing, as a double click does."""
        try:
            obj.ViewObject.doubleClicked()
        except Exception as e:                 # any part of FreeCAD or an add-on can run here
            App.Console.PrintError(f"Blueslate: {obj.Label} could not be opened: {type(e).__name__}: {e}\n")

    def renamed(self, item, column):
        if self.panel.busy or column:
            return
        obj = self.panel.own_object(item)      # another document may have become active, which closes the field
        if not obj:
            return
        text = item.text(0).strip()            # from the editor, which shows the label without marks
        self.panel.touch(obj, "Label")         # also after an error: the row shows the new name already
        if text and text != obj.Label:
            with undo_step(obj.Document, translate("Blueslate", "Rename"), (obj, "Label")):
                obj.Label = text

    def chosen(self, item):
        """The objects a menu entry is for: the whole selection, if the row that was clicked is part of it."""
        rows = self.panel.tree.selectedItems() if item.isSelected() else [item]
        found = {r.data(0, NAME): self.panel.object(r) for r in rows if r.data(0, KIND) not in ("bar", "material")}
        return [o for o in found.values() if o]

    def roll(self, body, name):
        if self.panel.doc():
            roll_to(self.panel.find(body), self.panel.find(name) if name else None)

    def move(self, name, after):
        feature = self.panel.find(name)
        if not feature or self.panel.moving:
            return
        self.panel.moving = True
        QtWidgets.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            reason = reorder.move(feature, self.panel.find(after) if after else None)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
            self.panel.moving = False
        self.panel.schedule()
        if reason:
            text = translate("Blueslate", "{feature} stays where it was.").format(feature=feature.Label)
            box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Information, translate("Blueslate", "Feature not moved"),
                                        f"{text}\n\n{reason}",
                                        QtWidgets.QMessageBox.Ok, Gui.getMainWindow())
            box.setObjectName("ReorderMessage")
            box.setTextFormat(Qt.PlainText)    # names can look like HTML
            box.setAttribute(Qt.WA_DeleteOnClose)
            box.open()

    def menu(self, pos):
        item = self.panel.tree.itemAt(pos)
        obj = self.panel.object(item)
        if not obj or item.data(0, KIND) == "bar":
            return
        kind = item.data(0, KIND)
        # A rebuild deletes the rows while the menu is open, and objects can go too. Keep what finds them again.
        doc, name, key = self.panel.doc_name, obj.Name, item.data(0, KEY)
        chosen = [o.Name for o in self.chosen(item)]
        m = QtWidgets.QMenu(self.panel)

        def found(names):
            return [o for o in (self.panel.find(n) for n in names) if o]

        def add(text, run):
            """`run` gets the object that the menu was opened for, and its row, which is None if there is none now."""
            def use():
                now = self.panel.find(name) if self.panel.doc_name == doc else None
                if now:
                    run(now, self.panel.row_with(key))
            return m.addAction(text, use)
        if kind == "material":
            add(translate("Blueslate", "Edit Material"), lambda o, _: command("Std_SetMaterial", o))
        else:
            self.edit_entries(add, obj, kind, found)
            m.addSeparator()
            add(translate("Blueslate", "Hide") if is_shown(obj) else translate("Blueslate", "Show"),
                lambda o, _: set_shown(found(chosen), not is_shown(o)))
            if kind == "step":
                self.step_entries(m, add, obj, lambda: found(chosen))
            m.addSeparator()
            add(translate("Blueslate", "Zoom to Selection"), lambda *_: Gui.runCommand("Std_ViewFitSelection"))
            add(translate("Blueslate", "Normal To"), lambda *_: Gui.runCommand("Std_AlignToSelection"))
            if kind != "plane":
                add(translate("Blueslate", "Appearance"), lambda *_: command("Std_SetAppearance", *found(chosen)))
                m.addSeparator()
                if item.flags() & Qt.ItemIsEditable:
                    add(translate("Blueslate", "Rename"), lambda _, row: row and self.panel.tree.editItem(row, 0))
                add(translate("Blueslate", "Delete"), lambda *_: Gui.runCommand("Std_Delete"))
        m.popup(self.panel.tree.viewport().mapToGlobal(pos))
        m.aboutToHide.connect(lambda: QtCore.QTimer.singleShot(0, m.deleteLater))
        self.open_menu = m

    def edit_entries(self, add, obj, kind, found):
        """The entries that open something. `found` returns the objects with these names."""
        if kind == "plane":
            return add(translate("Blueslate", "New Sketch"), lambda o, _: command("PartDesign_NewSketch", o))
        if kind == "body":
            text = translate("Blueslate", "Activate Body")
        else:
            is_sketch = is_a(obj, "Sketcher::SketchObject")
            text = translate("Blueslate", "Edit Sketch") if is_sketch else translate("Blueslate", "Edit Feature")
        add(text, lambda _, row: row and self.edit(row))
        sketch = next((c.Name for c in claimed(obj) if is_a(c, "Sketcher::SketchObject")), None)
        if sketch and kind == "step":
            add(translate("Blueslate", "Edit Sketch"), lambda *_: [self.open(o) for o in found([sketch])])

    def step_entries(self, m, add, obj, chosen):
        """Suppressing and rolling, for a feature that changes the solid. `chosen` returns the selected objects."""
        busy = bool(Gui.Control.activeDialog())    # a tool or sketch is open
        if hasattr(obj, "Suppressed"):
            a = add(translate("Blueslate", "Unsuppress") if obj.Suppressed else translate("Blueslate", "Suppress"),
                    lambda o, _: suppress(chosen(), not o.Suppressed))
            a.setEnabled(not busy)
        body = next((b for b in obj.InList if is_a(b, "PartDesign::Body") and obj in b.Group), None)
        if body:
            steps = [o for o in body.Group if is_solid_step(o)]
            inside, last = body.Name, steps[-1].Name
            m.addSeparator()
            a = add(translate("Blueslate", "Roll to Here"), lambda o, _: self.roll(inside, o.Name))
            a.setEnabled(body.Tip != obj and not busy)
            a = add(translate("Blueslate", "Roll to End"), lambda *_: self.roll(inside, last))
            a.setEnabled(body.Tip != steps[-1] and not busy)
