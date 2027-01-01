# SPDX-License-Identifier: LGPL-2.1-or-later
"""FreeCAD's own parts of the main window, found once instead of at every look.

The window has well over a thousand widgets, and a search goes through all of them. Panels and compact mode look
several times a second, because FreeCAD has no signal for most of what they watch.
"""
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

AREAS = ("OverlayLeft", "OverlayRight", "OverlayTop", "OverlayBottom")
_overlays = {}                                 # name -> (floating panel, its splitter). FreeCAD makes them once
_docks = None                                  # the object that remembers the docks, while a feature needs it


def overlays(window):
    """FreeCAD's widgets for the panels floating at each side, by name. One without any panel is empty and hidden."""
    if len(_overlays) < len(AREAS):
        for tabs in window.findChildren(QtWidgets.QTabWidget):
            if tabs.metaObject().className() == "Gui::OverlayTabWidget":
                split = next((s for s in tabs.findChildren(QtWidgets.QSplitter)
                              if s.metaObject().className() == "Gui::OverlaySplitter"), None)
                _overlays[tabs.objectName()] = tabs, split
    return {name: tabs for name, (tabs, _) in _overlays.items()}


def splitter_of(overlay):
    """What holds the panels of a floating side, one above the other."""
    overlays(Gui.getMainWindow())
    return _overlays[overlay.objectName()][1]


class Docks(QtCore.QObject):
    """Remembers the docks of the window. FreeCAD makes each one as a child of the window, also if it floats later."""

    def __init__(self, window):
        super().__init__(window)
        self.window, self.found = window, None
        window.installEventFilter(self)

    def eventFilter(self, _, event):
        if event.type() == QtCore.QEvent.ChildAdded:
            self.found = None
        return False

    def all(self):
        try:
            for dock in self.found or ():
                dock.objectName()
        except RuntimeError:                   # one was deleted
            self.found = None
        if self.found is None:
            self.found = self.window.findChildren(QtWidgets.QDockWidget)
        return self.found


def watch_docks(window):
    global _docks
    _docks = _docks or Docks(window)


def forget_docks():
    global _docks
    if _docks:
        _docks.window.removeEventFilter(_docks)
        _docks.deleteLater()
        _docks = None


def docks(window):
    """Every dock, whether it is docked, floating or hidden."""
    return _docks.all() if _docks else window.findChildren(QtWidgets.QDockWidget)


def find_dock(window, *names):
    """The first of these docks that exists."""
    found = docks(window)
    return next((d for n in names for d in found if d.objectName() == n), None)
