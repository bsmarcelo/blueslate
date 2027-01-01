# SPDX-License-Identifier: LGPL-2.1-or-later
"""Feature tree for FreeCAD: one document, features in build order, sketches inside the feature
that uses them, and a rollback bar. It sits in the Model panel in place of FreeCAD's own tree,
which is only hidden and comes back with one click.
"""
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

from . import blueslate_prefs as prefs
from .blueslate_commands import tick
from .blueslate_tree_panel import FeatureTree

WATCHED = {"Group", "Tip", "Suppressed", "Profile", "ShapeMaterial", "Sections",
           "Spine", "Transformations", "FullyConstrained", "LinkedObject", "Base", "Tool", "Objects", "Shapes"}


class Watcher:
    """Listens to documents and the selection and asks the tree to catch up."""

    def __init__(self, tree):
        self.tree = tree

    def slotCreatedObject(self, obj): self.tree.schedule()
    def slotDeletedObject(self, obj): self.tree.schedule()
    def slotRecomputedDocument(self, doc): self.tree.schedule()
    def slotActivateDocument(self, doc): self.tree.schedule()
    def slotDeletedDocument(self, doc): self.tree.schedule()
    def slotRelabelDocument(self, doc): self.tree.schedule()
    def slotUndoDocument(self, doc): self.tree.schedule()
    def slotRedoDocument(self, doc): self.tree.schedule()

    def slotChangedObject(self, obj, prop):
        if prop in ("Visibility", "Label"):
            self.tree.touch(obj, prop)
        elif prop in WATCHED:
            self.tree.schedule()

    def addSelection(self, *_): self.tree.select_timer.start()
    def removeSelection(self, *_): self.tree.select_timer.start()
    def setSelection(self, *_): self.tree.select_timer.start()
    def clearSelection(self, *_): self.tree.select_timer.start()


class EditWatcher:
    """Listens to edit mode, which only FreeCAD's interface side reports."""

    def __init__(self, tree):
        self.tree = tree

    def slotInEdit(self, view): self.tree.edit_timer.start()
    def slotResetEdit(self, view): self.tree.edit_timer.start()


_panel = None
_watcher = None
_edit_watcher = None
listeners = []                                 # run after the tree was put into its panel or taken out


def tell():
    for run in listeners:
        run()


def native_tree():
    found = [w for w in Gui.getMainWindow().findChildren(QtWidgets.QWidget)
             if w.metaObject().className() == "Gui::TreePanel"]
    return next((w for w in found if w.isVisible()), found[0] if found else None)


def lost():
    """FreeCAD deleted the panel that held the tree."""
    try:
        return _panel is not None and _panel.parentWidget() is None
    except RuntimeError:
        return True


def has_properties():
    return bool(_panel and not lost() and _panel.properties)


def set_properties(on):
    if _panel and not lost():
        _panel.take_properties() if on else _panel.return_properties()


def keep_focus(old, new):
    """Hand the focus over before `old` is hidden. Qt gives it to the Start page otherwise, which changes the tab."""
    focus = QtWidgets.QApplication.focusWidget()
    if focus and (focus is old or old.isAncestorOf(focus)):
        new.setFocus()


def install():
    global _panel
    native = native_tree()
    if not native:
        return False
    host = native.parentWidget()
    _panel = FeatureTree(native)
    _panel.unwanted.connect(lambda: set_wanted(False))
    if isinstance(host, QtWidgets.QSplitter):  # the combined Model panel
        sizes = host.sizes()
        at = host.indexOf(native)
        host.insertWidget(at, _panel)
        _panel.native_sizes = list(sizes)
        rest = [round(sum(sizes) * 0.35 / max(len(sizes) - 1, 1))] * len(sizes)
        rest[at] = 0
        rest.insert(at, round(sum(sizes) * 0.65))
        keep_focus(native, _panel.tree)
        native.hide()
        host.setSizes(rest)
    else:                                      # a separate Tree View panel
        host.layout().addWidget(_panel, 0, 0)
        keep_focus(native, _panel.tree)
        native.hide()
    return True


def update():
    """Show the feature tree when it is wanted and a Blueslate theme is active."""
    global _panel, _watcher, _edit_watcher
    on = prefs.themed() and prefs.read("FeatureTree")
    if _panel and lost():
        forget()
    if on and not _panel:
        if not install():
            return
        _watcher = Watcher(_panel)
        App.addDocumentObserver(_watcher)
        _edit_watcher = EditWatcher(_panel)
        Gui.addDocumentObserver(_edit_watcher)
        Gui.Selection.addObserver(_watcher)
        _panel.schedule()
        tell()
    elif not on and _panel:
        _panel.native.show()
        keep_focus(_panel, _panel.native.findChild(QtWidgets.QTreeView) or _panel.native)
        _panel.return_properties()
        host = _panel.parentWidget()
        if isinstance(host, QtWidgets.QSplitter):
            sizes = _panel.native_sizes
            sizes.insert(host.indexOf(_panel), 0)
            host.setSizes(sizes)
        _panel.hide()
        _panel.deleteLater()
        forget()
        tell()
    elif _panel:
        _panel.schedule()                      # the theme's colours may have changed


def forget():
    global _panel, _watcher, _edit_watcher
    if _watcher:
        App.removeDocumentObserver(_watcher)
        Gui.Selection.removeObserver(_watcher)
        Gui.removeDocumentObserver(_edit_watcher)
    _panel = _watcher = _edit_watcher = None


def set_wanted(on):
    prefs.write("FeatureTree", bool(on))
    tick("ToggleFeatureTree", bool(on))
    changed()


def changed():
    """The setting was changed."""
    QtCore.QTimer.singleShot(0, update)
