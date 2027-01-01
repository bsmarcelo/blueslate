# SPDX-License-Identifier: LGPL-2.1-or-later
"""FreeCAD's own parts of the main window: its floating panels, its docks and its 3D views.

The window has well over a thousand widgets, and a search goes through all of them. Panels and compact mode look
several times a second, because FreeCAD has no signal for most of what they watch. So these are found once instead of
at every look.
"""
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

VIEWER = "Gui::View3DInventorViewer"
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


# the 3D views ----------------------------------------------------------------
def alive(port):
    """Whether Qt still has this 3D view. The view of a closed document is gone, and only its name is left."""
    try:
        port.objectName()
    except RuntimeError:
        return False
    return True


class CloseWatcher:
    """Stops at once when a document closes: FreeCAD crashes if a dying view gets a scroll."""

    def __init__(self, stop):
        self.stop = stop

    def slotDeletedDocument(self, doc):
        self.stop()


class Views(QtCore.QObject):
    """Every 3D view that is open, with its events sent through the event filter of `owner`.

    `stop` runs when a document closes, and `view_closed` when a view does.
    """

    def __init__(self, owner, window, stop, view_closed=None):
        super().__init__(owner)
        self.owner, self.view_closed = owner, view_closed
        self.ports = []
        self.mdi = window.findChild(QtWidgets.QMdiArea)
        self.mdi.subWindowActivated.connect(self.attach)
        self.closing = CloseWatcher(stop)
        App.addDocumentObserver(self.closing)
        self.attach()

    def attach(self, *_):
        for view in self.mdi.findChildren(QtWidgets.QGraphicsView):
            port = view.viewport()
            if view.metaObject().className() == VIEWER and port not in self.ports:
                port.installEventFilter(self.owner)
                port.destroyed.connect(self.gone)
                self.ports.append(port)

    def gone(self, *_):
        """A 3D view closes. Qt says so before its Python object knows, so look a little later."""
        if self.view_closed:
            self.view_closed()
        QtCore.QTimer.singleShot(0, self.forget)

    def forget(self):
        self.ports = [port for port in self.ports if alive(port)]

    def detach(self):
        App.removeDocumentObserver(self.closing)
        self.mdi.subWindowActivated.disconnect(self.attach)
        for port in self.ports:
            try:
                port.removeEventFilter(self.owner)
            except RuntimeError:               # that view is already closed
                pass
        self.ports = []
