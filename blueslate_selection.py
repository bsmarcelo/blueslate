# SPDX-License-Identifier: LGPL-2.1-or-later
"""Selection toolbar: the usual next commands, beside a click on the model.

It opens after a click in the 3D view, never because the selection changed, so selecting in the tree or from a macro
doesn't show it. It takes no keyboard focus, and closes on the next press, key, scroll or movement of the camera.
"""
import math

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets

import blueslate_prefs as prefs
from blueslate_panels import VIEWER, CloseWatcher, busy, free_rect
from blueslate_ribbon import CommandButton
from blueslate_shortcuts import actions_of

Qt = QtCore.Qt
DELAY = 250                                    # ms after the click
GAP = 18                                       # between the click and the toolbar
NEAR, FAR = 60, 160                            # the pointer's distance at which it starts to fade, and closes
PLANES = ("App::Plane", "PartDesign::Plane", "Part::DatumPlane")
SKETCH = "Sketcher::SketchObject"
SHAPE_OF_SKETCH = ("PartDesign_Pad", "PartDesign_Pocket", "PartDesign_Revolution")


# what is selected ------------------------------------------------------------
def object_path(name):
    """"Body.Pad." of "Body.Pad.Face1" or "Body.Pad.;#5b:1;:M;FLT.Face1"."""
    return "".join(name.split(";")[0].rpartition(".")[:2])


class Picked:
    """The selection, and the commands that make sense for it."""

    def __init__(self):
        self.found = Gui.Selection.getSelectionEx()
        self.whole = Gui.Selection.getSelectionEx("", 0)    # the same, with the path from the top object
        self.body = self.body_path()

    def body_path(self):
        """(top object, path, body) if everything selected is in one body that can be made active, or None."""
        bodies = {}
        for s in self.whole:
            for sub in {object_path(n) for n in s.SubElementNames or [""]}:
                chain = s.Object.getSubObjectList(sub)
                place = next((i for i, o in enumerate(chain) if o.isDerivedFrom("PartDesign::Body")), None)
                if place is None or any(o.isDerivedFrom("App::Link") for o in chain) \
                        or chain[place].Document != App.ActiveDocument:
                    return None
                path = "".join(p + "." for p in sub.split(".")[:place])
                bodies[chain[place].Name] = (s.Object, path, chain[place])
        return next(iter(bodies.values())) if len(bodies) == 1 else None

    def commands(self):
        if not self.found:
            return []
        first, names = self.found[0].Object, [n for s in self.found for n in s.SubElementNames]
        if len(self.found) == 1 and first.isDerivedFrom(SKETCH):
            wanted = ["Sketcher_EditSketch", "PartDesign_Pad", "PartDesign_Pocket", "PartDesign_Revolution"]
            if self.body and not self.has_solid():
                wanted.remove("PartDesign_Pocket")
        elif len(self.found) == 1 and first.TypeId in PLANES:
            wanted = ["PartDesign_NewSketch", "Std_AlignToSelection", "Std_HideSelection"]
        elif any(s.Object.isDerivedFrom(SKETCH) or not s.SubElementNames for s in self.found) \
                or not all(n.startswith(("Face", "Edge")) for n in names):
            return []
        else:
            face = self.flat_face() if len(names) == 1 else None
            if face:
                wanted = ["PartDesign_NewSketch", "PartDesign_Pad", "PartDesign_Pocket", "Std_AlignToSelection",
                          "Std_SetAppearance"]
                if self.has_holes(face):
                    wanted.insert(3, "PartDesign_Hole")
            else:
                wanted = ["PartDesign_Fillet", "PartDesign_Chamfer", "Std_Measure"]
        return [c for c in wanted if self.body or not c.startswith("PartDesign_")]

    def flat_face(self):
        shape = self.found[0].SubObjects[0]
        return shape if shape.ShapeType == "Face" and shape.Surface.TypeId == "Part::GeomPlane" else None

    @staticmethod
    def has_holes(face):
        """Hole drills at the centre of each circle and arc. Without circles it fails, and arcs are rounded corners."""
        round_edges = [e for e in face.Edges if not e.Degenerated and e.Curve.TypeId == "Part::GeomCircle"]
        return bool(round_edges) and all(e.isClosed() for e in round_edges)

    def has_solid(self):
        shape = self.body[2].Shape
        return not shape.isNull() and bool(shape.Solids)

    def prepare(self, command):
        """Make the command act on this selection."""
        if not command.startswith("PartDesign_"):
            return
        view = Gui.ActiveDocument.ActiveView
        top, path, body = self.body
        if view.getActiveObject("pdbody") != body:       # FreeCAD refuses to work on another body
            view.setActiveObject("pdbody", top, path)
        if command in SHAPE_OF_SKETCH and self.found[0].Object.isDerivedFrom(SKETCH) \
                and not all("Face" in n for n in self.found[0].SubElementNames):
            # a click selects one edge or point, which is no profile
            s = self.whole[0]
            name = self.found[0].Object.Name
            parts = s.SubElementNames[0].split(".")
            sketch = "".join(p + "." for p in parts[:parts.index(name) + 1])
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(s.Object.Document.Name, s.Object.Name, sketch)


# the toolbar -------------------------------------------------------------------
class BarButton(CommandButton):
    def __init__(self, action, command, bar):
        self.bar, self.command = bar, command
        super().__init__(action, None, False, bar)
        self.setObjectName("SelectionButton")

    def run(self):
        self.bar.owner.run(self.command, self.action)


class Bar(QtWidgets.QFrame):
    """A row of small buttons over the 3D view."""

    def __init__(self, owner, window, commands):
        super().__init__(window)
        self.owner = owner
        self.setObjectName("SelectionBar")
        self.setFocusPolicy(Qt.NoFocus)
        self.setContextMenuPolicy(Qt.PreventContextMenu)
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(4, 4, 4, 4)
        row.setSpacing(1)
        self.buttons = []
        for command, action in actions_of(commands, self):
            if action.isEnabled():
                self.buttons.append(BarButton(action, command, self))
                row.addWidget(self.buttons[-1])
        self.fade = QtWidgets.QGraphicsOpacityEffect(self)
        self.fade.setEnabled(False)            # drawing without it is cheaper and sharper
        self.setGraphicsEffect(self.fade)

    def place(self, click, area):
        """Above the click, or below, right or left of it. False if there is no room."""
        self.ensurePolished()
        self.adjustSize()
        w, h = self.width(), self.height()
        x = max(area.left(), min(click.x() - w // 2, area.right() + 1 - w))
        y = max(area.top(), min(click.y() - h // 2, area.bottom() + 1 - h))
        for spot in ((x, click.y() - GAP - h), (x, click.y() + GAP), (click.x() + GAP, y), (click.x() - GAP - w, y)):
            if area.contains(QtCore.QRect(*spot, w, h)):
                self.move(*spot)
                self.near = self.geometry().united(QtCore.QRect(click, QtCore.QSize(1, 1)))
                return True
        return False

    def distance(self, pointer):
        r = self.near
        return math.hypot(max(r.left() - pointer.x(), 0, pointer.x() - r.right()),
                          max(r.top() - pointer.y(), 0, pointer.y() - r.bottom()))

    def mousePressEvent(self, event):
        event.accept()


class Toolbar(QtCore.QObject):
    """Watches the clicks in the 3D views, and owns the bar."""

    def __init__(self, window):
        super().__init__(window)
        self.window, self.bar, self.ports, self.handle = window, None, [], None
        self.pressed = self.click = None       # (port, position, camera)
        self.soon = QtCore.QTimer(self, singleShot=True, interval=DELAY)
        self.soon.timeout.connect(self.open)
        self.watch = QtCore.QTimer(self, interval=40)
        self.watch.timeout.connect(self.follow)
        self.mdi = window.findChild(QtWidgets.QMdiArea)
        self.mdi.subWindowActivated.connect(self.attach)
        self.closing = CloseWatcher(self.close)
        App.addDocumentObserver(self.closing)
        Gui.Selection.addObserver(self)
        self.attach()

    def attach(self, *_):
        self.close()
        for view in self.mdi.findChildren(QtWidgets.QGraphicsView):
            port = view.viewport()
            if view.metaObject().className() == VIEWER and port not in self.ports:
                port.installEventFilter(self)
                port.destroyed.connect(self.close)
                self.ports.append(port)

    def detach(self):
        self.close()
        Gui.Selection.removeObserver(self)
        App.removeDocumentObserver(self.closing)
        self.mdi.subWindowActivated.disconnect(self.attach)
        for port in self.ports:
            try:
                port.removeEventFilter(self)
            except RuntimeError:               # that view is already closed
                pass
        self.ports = []

    # a new selection closes the bar. This runs for every edge selected, so it does nothing else.
    def addSelection(self, *_):
        if self.bar:
            self.close()

    removeSelection = setSelection = clearSelection = addSelection

    # events -----------------------------------------------------------------
    def eventFilter(self, target, event):
        kind = event.type()
        if target is self.handle:
            if kind in (QtCore.QEvent.KeyPress, QtCore.QEvent.ShortcutOverride, QtCore.QEvent.Wheel,
                        QtCore.QEvent.NativeGesture, QtCore.QEvent.TouchBegin, QtCore.QEvent.Resize) \
                    or kind == QtCore.QEvent.MouseButtonPress \
                    and not self.bar.geometry().contains(event.position().toPoint()):
                self.close()
        elif kind == QtCore.QEvent.MouseButtonPress:
            self.close()
            if event.button() == Qt.LeftButton and event.buttons() == Qt.LeftButton:
                self.pressed = target, event.position().toPoint(), self.camera()
        elif kind in (QtCore.QEvent.MouseButtonDblClick, QtCore.QEvent.Wheel):
            self.close()
        elif kind == QtCore.QEvent.MouseButtonRelease and self.pressed:
            click, self.pressed = self.pressed, None
            moved = (event.position().toPoint() - click[1]).manhattanLength()
            if click[0] is target and moved < QtWidgets.QApplication.startDragDistance():
                self.click = click
                self.soon.start()              # FreeCAD selects after this
        return False

    @staticmethod
    def camera():
        view = getattr(Gui.ActiveDocument, "ActiveView", None) if Gui.ActiveDocument else None
        return view.getCamera() if hasattr(view, "getCamera") else None

    # opening and closing ------------------------------------------------------
    def open(self):
        click, self.click = self.click, None
        if not click or busy() or not Gui.ActiveDocument or Gui.ActiveDocument.getInEdit() \
                or QtWidgets.QApplication.mouseButtons() or not self.window.isActiveWindow():
            return
        port, at, camera = click
        try:
            if camera is None or camera != self.camera() or not port.isVisible():
                return
            free = free_rect(port) & port.visibleRegion().boundingRect()   # a narrow window cuts the view
            corner = port.mapTo(self.window, QtCore.QPoint(0, 0))
        except RuntimeError:                   # the view was closed
            return
        picked = Picked()
        commands = picked.commands()
        if not commands:
            return
        bar = Bar(self, self.window, commands)
        if not bar.buttons or not bar.place(at + corner, free.translated(corner)) \
                or bar.distance(self.pointer()) >= FAR:
            bar.deleteLater()
            return
        self.bar, self.picked, self.seen = bar, picked, camera
        self.handle = self.window.windowHandle()
        self.handle.installEventFilter(self)
        bar.show()
        bar.raise_()
        self.watch.start()

    def pointer(self):
        return self.window.mapFromGlobal(QtGui.QCursor.pos())

    def follow(self):
        """Fade while the pointer moves away, and close when the camera moves or a tool opens."""
        far = (self.bar.distance(self.pointer()) - NEAR) / (FAR - NEAR)
        if far >= 1 or self.camera() != self.seen or busy() or not self.window.isActiveWindow():
            return self.close()
        self.bar.fade.setEnabled(far > 0)
        self.bar.fade.setOpacity(1 - max(far, 0))

    def close(self, *_):
        self.soon.stop()
        self.watch.stop()
        self.pressed = self.click = None
        bar, self.bar = self.bar, None
        handle, self.handle = self.handle, None
        if bar:
            handle.removeEventFilter(self)
            bar.hide()
            bar.deleteLater()

    def run(self, command, action):
        picked = self.picked
        self.close()                           # the bar lives until the event loop runs again

        def trigger():
            try:
                picked.prepare(command)
                action.trigger()
            except (RuntimeError, ReferenceError):   # the action or the object was deleted in the meantime
                pass
        QtCore.QTimer.singleShot(0, trigger)


# the off switch ------------------------------------------------------------------
class ToggleSelectionToolbar:
    def GetResources(self):
        return {"MenuText": "Selection Toolbar", "ToolTip": "Shows common commands beside a clicked face, edge, plane "
                "or sketch", "Checkable": prefs.read("SelectionToolbar")}

    def IsActive(self):
        return True

    def Activated(self, state=0):
        prefs.write("SelectionToolbar", bool(state))
        update()


_toolbar = None


def update():
    """Run when it is wanted and a Blueslate theme is active."""
    global _toolbar
    on = prefs.themed() and prefs.read("SelectionToolbar")
    if on and not _toolbar:
        _toolbar = Toolbar(Gui.getMainWindow())
    elif not on and _toolbar:
        _toolbar.detach()
        _toolbar.deleteLater()
        _toolbar = None


def register():
    Gui.addCommand("Blueslate_ToggleSelectionToolbar", ToggleSelectionToolbar())
    QtCore.QTimer.singleShot(0, update)
