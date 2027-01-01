# SPDX-License-Identifier: LGPL-2.1-or-later
"""Keep the side panels from covering the model.

1. One panel at a time: while a tool is open its Tasks panel replaces the tree; closing it brings
   the tree back. Properties become a tab of the feature tree. Only panels that already share a
   place are affected.
2. Free area: with view size W x H and overlay panels leaving a free rectangle w x h, Fit All is
   scaled by min(W, H) / min(w, h), because FreeCAD fits a sphere to the view's shorter side, and
   the centre moves to the middle of that rectangle. Resizing the window keeps what was in it.
"""
import math
import re
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

import blueslate_ribbon
import blueslate_tree

Qt = QtCore.Qt
PARAM = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Blueslate")
VIEWER = "Gui::View3DInventorViewer"
NUMBER = r"[-+]?[\d.]+(?:e[-+]?\d+)?"


def one_panel():
    return PARAM.GetBool("OnePanel", True)


def fit_free():
    return PARAM.GetBool("FitFree", True)


def busy():
    try:
        return bool(Gui.Control.activeDialog())
    except Exception:
        return False


def dock_of(widget):
    while widget and not isinstance(widget, QtWidgets.QDockWidget):
        widget = widget.parentWidget()
    return widget


def overlay_of(dock):
    w = dock.parentWidget() if dock else None
    while w and w.metaObject().className() != "Gui::OverlayTabWidget":
        w = w.parentWidget()
    return w


def splitter_of(overlay):
    return next((s for s in overlay.findChildren(QtWidgets.QSplitter)
                 if s.metaObject().className() == "Gui::OverlaySplitter"), None)


def in_use(dock):
    """Whether a panel is part of the user's layout, although it can be collapsed now."""
    collapsed = ",".join(PARAM.GetString("Collapsed" + side, "") for side in ("OverlayLeft", "OverlayRight"))
    return dock.toggleViewAction().isChecked() or overlay_of(dock) is not None \
        or dock.objectName() in collapsed.split(",")


def find_dock(mw, *names):
    for n in names:
        d = mw.findChild(QtWidgets.QDockWidget, n)
        if d:
            return d
    return None


# the free part of a 3D view --------------------------------------------------
def free_rect(port):
    """The part of the 3D view that overlay panels leave free, in its own pixels."""
    mw = Gui.getMainWindow()
    full = port.rect()
    free = QtCore.QRect(full)
    for tabs in mw.findChildren(QtWidgets.QTabWidget):
        if tabs.metaObject().className() != "Gui::OverlayTabWidget" or not tabs.isVisible() or not tabs.count():
            continue
        split = splitter_of(tabs)
        shown = [split.widget(i).objectName() for i, s in enumerate(split.sizes()) if s] if split else []
        if not shown or (shown == ["Tasks"] and not busy()):
            continue                           # an idle Tasks panel is see-through
        r = QtCore.QRect(port.mapFromGlobal(tabs.mapToGlobal(QtCore.QPoint(0, 0))), tabs.size()) & full
        if r.isEmpty():
            continue
        side = tabs.objectName()
        trial = QtCore.QRect(free)
        if side == "OverlayLeft":
            trial.setLeft(max(free.left(), r.right() + 1))
        elif side == "OverlayRight":
            trial.setRight(min(free.right(), r.left() - 1))
        elif side == "OverlayTop":
            trial.setTop(max(free.top(), r.bottom() + 1))
        elif side == "OverlayBottom":
            trial.setBottom(min(free.bottom(), r.top() - 1))
        if trial.width() >= full.width() / 5 and trial.height() >= full.height() / 5:
            free = trial
    return free


def free_center(port):
    """Where the middle of the free area is. The zoom drift aims here."""
    if not fit_free():
        return QtCore.QPointF(port.width() / 2, port.height() / 2)
    r = free_rect(port)
    return QtCore.QPointF(r.x() + r.width() / 2, r.y() + r.height() / 2)


class Camera:
    """Reads and writes the few camera fields needed, through FreeCAD's own text form."""

    def __init__(self, view):
        self.view = view
        self.text = view.getCamera()
        self.ortho = "Orthographic" in self.text
        self.pos = App.Vector(*self.get("position", 3))
        self.focal = self.get("focalDistance", 1)[0]
        self.size = self.get("height", 1)[0] if self.ortho else self.focal
        rot = view.getCameraOrientation()
        self.x, self.y, self.back = (rot.multVec(App.Vector(*v)) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))

    def get(self, field, count):
        m = re.search(r"\b" + field + r"((?:\s+" + NUMBER + r"){" + str(count) + r"})", self.text)
        return [float(v) for v in m.group(1).split()]

    def per_pixel(self, port_size):
        """World units per pixel at the focal plane. The camera's size covers the view's shorter side."""
        side = min(port_size.width(), port_size.height())
        if self.ortho:
            return self.size / side
        return 2 * self.focal * math.tan(self.get("heightAngle", 1)[0] / 2) / side

    def write(self, pos, size):
        def put(text, field, values, count):
            return re.sub(r"\b" + field + r"(?:\s+" + NUMBER + r"){" + str(count) + r"}",
                          field + " " + " ".join(f"{v:.9g}" for v in values), text, count=1)
        text = put(self.text, "position", (pos.x, pos.y, pos.z), 3)
        text = put(text, "height" if self.ortho else "focalDistance", (size,), 1)
        self.view.setCamera(text)


def move_view(view, port_size, old, new_size, new):
    """Return (camera, position, size) that shows in `new` what `old` showed.

    old and new are free rectangles in views of port_size and new_size. The camera's size covers the
    view's shorter side S, so one pixel is u = size / S. Keeping the free area's shorter side showing
    the same length needs u' = u * min(w, h) / min(w', h'), and size' = size * (u' S') / (u S).
    """
    cam = Camera(view)
    u = cam.per_pixel(port_size)
    u2 = u * min(old.width(), old.height()) / min(new.width(), new.height())
    size = cam.size * (u2 * min(new_size.width(), new_size.height())) / (u * min(port_size.width(), port_size.height()))

    def offset(rect, size):                    # from the view's centre, y upwards
        return (rect.x() + rect.width() / 2 - size.width() / 2, size.height() / 2 - rect.y() - rect.height() / 2)
    ax, ay = offset(old, port_size)
    bx, by = offset(new, new_size)
    pos = cam.pos + cam.x * (ax * u - bx * u2) + cam.y * (ay * u - by * u2)
    if not cam.ortho:
        pos = pos + cam.back * (size - cam.focal)
    return cam, pos, size


class CloseWatcher:
    def __init__(self, stop):
        self.stop = stop

    def slotDeletedDocument(self, doc):
        self.stop()


class Panels(QtCore.QObject):
    def __init__(self, mw):
        super().__init__(mw)
        self.mw = mw
        self.active = None                     # was a tool open at the last look?
        self.known = {}                        # port -> (size, free rectangle) before a resize
        self.resizing = set()
        self.ports = []
        self.waited = 0
        self.glide = None
        self.moves = QtCore.QTimer(self, interval=16)
        self.moves.timeout.connect(self.glide_step)
        self.settle = QtCore.QTimer(self, singleShot=True, interval=220)
        self.settle.timeout.connect(self.resized)
        self.look = QtCore.QTimer(self, interval=120)
        self.look.timeout.connect(self.check)
        self.mdi = mw.findChild(QtWidgets.QMdiArea)
        self.mdi.subWindowActivated.connect(self.attach)
        self.closing = CloseWatcher(self.halt)
        App.addDocumentObserver(self.closing)
        self.fits = []
        for name in ("Std_ViewFitAll", "Std_ViewFitSelection"):
            for a in Gui.Command.get(name).getAction()[:1]:
                a.triggered.connect(self.fitted)   # runs after FreeCAD's own fit, which is synchronous
                self.fits.append(a)
        self.attach()
        self.restore_hidden()
        self.look.start()

    def close(self):
        for t in (self.look, self.settle, self.moves):
            t.stop()
        self.mdi.subWindowActivated.disconnect(self.attach)
        App.removeDocumentObserver(self.closing)
        for a in self.fits:
            a.triggered.disconnect(self.fitted)
        for p in self.ports:
            try:
                p.removeEventFilter(self)
            except RuntimeError:
                pass
        blueslate_tree.set_properties(False)
        self.arrange(False, stacked=True)
        self.restore_hidden()

    def halt(self):
        self.glide = None
        self.moves.stop()

    # one panel at a time ----------------------------------------------------
    def check(self):
        if blueslate_tree.lost():
            blueslate_tree.update()            # the panel layout was changed in Preferences
        ribbon = blueslate_ribbon._ribbon
        if ribbon and ribbon.bar:
            ribbon.place_document_tabs()
        self.note()
        if one_panel():
            self.follow_tool()
        for run in listeners:
            run()

    def note(self):
        """Remember what each view shows, for the next resize."""
        for p in list(self.ports):
            try:
                if p.isVisible() and p not in self.resizing:
                    self.known[p] = (p.size(), free_rect(p))
            except RuntimeError:
                self.ports.remove(p)
                self.known.pop(p, None)

    def stay(self):
        """A panel was just opened or closed, and the view stays as it is."""
        self.settle.stop()
        self.resizing.clear()
        self.note()

    def follow_tool(self):
        # FreeCAD restores an overlay's saved sizes when it first shows it, so look again then
        overlay = overlay_of(self.docks()[0])
        now = busy(), bool(overlay and overlay.isVisible())
        if now != self.active:
            self.active = now
            self.arrange(now[0])
            if now[1]:
                QtCore.QTimer.singleShot(300, self.again)

    def again(self):
        if one_panel() and _panels is self:
            self.arrange(busy())

    def reset(self):
        """Apply the current choices from scratch."""
        self.active = None
        on = one_panel()
        blueslate_tree.set_properties(on and self.properties_share_place())
        if not on:
            self.arrange(False, stacked=True)
            self.restore_hidden()

    def docks(self):
        tree = find_dock(self.mw, "Tree view", "Model")
        visible = [find_dock(self.mw, n) for n in ("Tree view", "Model")]
        tree = next((d for d in visible if d and in_use(d)), tree)
        return tree, find_dock(self.mw, "Tasks"), find_dock(self.mw, "Property view")

    def together(self, a, b):
        if not a or not b:
            return False
        oa, ob = overlay_of(a), overlay_of(b)
        if oa or ob:
            return oa is ob
        return not a.isFloating() and not b.isFloating() and self.mw.dockWidgetArea(a) == self.mw.dockWidgetArea(b)

    def properties_share_place(self):
        tree, _, props = self.docks()
        if tree and tree.objectName() == "Model":
            return True
        return self.together(tree, props)

    def arrange(self, tool_open, stacked=False):
        """Show the Tasks panel alone while a tool is open, and everything but it otherwise."""
        tree, tasks, props = self.docks()
        if not self.together(tree, tasks) and not (props and self.together(tree, props)):
            return
        tabbed = blueslate_tree.has_properties()
        shared = self.together(tree, tasks)
        show = [tasks] if tool_open and shared else [tree] + ([props] if props and not tabbed else [])
        hide = [d for d in (tree, tasks if shared else None, props if self.together(tree, props) else None)
                if d and d not in show]
        overlay = overlay_of(tree)
        if overlay:
            split = splitter_of(overlay)
            sizes = split.sizes()
            total = sum(sizes) or split.height()
            keep = [i for i in range(split.count()) if stacked or split.widget(i) not in hide]
            if not keep:
                return
            split.setSizes([total // len(keep) if i in keep else 0 for i in range(split.count())])
            if not stacked and show[0] in [split.widget(i) for i in keep]:
                overlay.setCurrentIndex(split.indexOf(show[0]))
            return
        if stacked or self.mw.tabifiedDockWidgets(tree):
            return                             # FreeCAD already raises the right tab
        hidden = set(filter(None, PARAM.GetString("HiddenPanels", "").split(",")))
        current = self.mdi.activeSubWindow()   # the tab that must stay, usually the document
        for d in hide:
            if d.isVisible() or d.toggleViewAction().isChecked():
                hidden.add(d.objectName())
                if current:
                    blueslate_tree.keep_focus(d, current.widget())
                d.hide()
        for d in show:
            if d.objectName() in hidden:
                hidden.discard(d.objectName())
                d.show()
        PARAM.SetString("HiddenPanels", ",".join(sorted(hidden)))

    def restore_hidden(self):
        for name in filter(None, PARAM.GetString("HiddenPanels", "").split(",")):
            d = find_dock(self.mw, name)
            if d:
                d.show()
        PARAM.SetString("HiddenPanels", "")

    # free area --------------------------------------------------------------
    def attach(self, *_):
        for view in self.mdi.findChildren(QtWidgets.QGraphicsView):
            port = view.viewport()
            if view.metaObject().className() == VIEWER and port not in self.ports:
                port.installEventFilter(self)
                self.ports.append(port)

    def eventFilter(self, port, event):
        kind = event.type()
        if kind == QtCore.QEvent.Resize and port in self.known:
            self.resizing.add(port)
            self.settle.start()
        elif kind in (QtCore.QEvent.Wheel, QtCore.QEvent.MouseButtonPress):
            self.catch_up()                    # the user takes over, from where the view should be
        return False

    @staticmethod
    def view_of(port):
        """The FreeCAD view that owns this port, or None."""
        for name in App.listDocuments():
            doc = Gui.getDocument(name)
            for v in doc.mdiViewsOfType("Gui::View3DInventor") if doc else []:
                try:
                    if v.graphicsView().viewport() is port:
                        return v
                except Exception:
                    continue
        return None

    def fitted(self, *_):
        view = getattr(Gui.ActiveDocument, "ActiveView", None) if Gui.ActiveDocument else None
        if not fit_free() or not view or not hasattr(view, "graphicsView"):
            return
        port = view.graphicsView().viewport()
        free = free_rect(port)
        if free != port.rect():
            self.start(*move_view(view, port.size(), port.rect(), port.size(), free))

    def hold(self):
        """A panel is about to change its width: keep the model in the free area, as for a resize."""
        self.resizing.update(self.known)
        self.settle.start()

    def catch_up(self):
        """Do at once what is left of a move. Stopping halfway would leave the model out of place."""
        if self.settle.isActive():
            self.settle.stop()
            self.resized()
        self.finish()

    def late(self):
        """Whether the panel at the right isn't at the view's edge yet. FreeCAD moves it 200 ms after a resize, or
        later if something else happens meanwhile."""
        panel = self.mw.findChild(QtWidgets.QTabWidget, "OverlayRight")
        if not panel or not panel.count() or not panel.isVisible():
            return False
        gap = App.ParamGet("User parameter:BaseApp/MainWindow/DockWindows/OverlayRight").GetInt("Offset3", 0)
        return abs(self.mdi.geometry().right() - panel.geometry().right() - gap) > 2

    def resized(self):
        if self.late() and self.waited < 5:
            self.waited += 1
            self.settle.start()
            return
        self.waited = 0
        ports, self.resizing = self.resizing, set()
        for port in ports:
            try:
                size, old = self.known[port]
                view = self.view_of(port)
                new = free_rect(port)
                visible = port.isVisible()
            except (KeyError, RuntimeError):
                continue
            self.known[port] = (port.size(), new)
            if not fit_free() or not view or not visible or min(size.width(), size.height()) < 80:
                continue
            self.finish()                      # what was in the free area is where the last glide ends
            self.start(*move_view(view, size, old, port.size(), new))

    def start(self, camera, pos, size):
        self.glide = [camera, camera.pos, camera.size, pos, size, 0]
        self.moves.start()

    def finish(self):
        """Put the view where the running glide would take it."""
        if self.glide:
            self.glide[5] = 7
            self.glide_step()

    def glide_step(self):
        if not self.glide:
            return self.moves.stop()
        camera, p0, s0, p1, s1, step = self.glide
        t = min((step + 1) / 8, 1)
        e = t * t * (3 - 2 * t)
        try:
            camera.write(p0 + (p1 - p0) * e, s0 + (s1 - s0) * e)
        except Exception:                      # the view was closed
            t = 1
        self.glide[5] += 1
        if t >= 1:
            self.glide = None
            self.moves.stop()


_panels = None
listeners = []                                 # run after each look at the panels


def update():
    """Run while a Blueslate theme is active."""
    global _panels
    theme = App.ParamGet("User parameter:BaseApp/Preferences/MainWindow").GetString("Theme", "")
    on = theme.startswith("Blueslate ")
    if on and not _panels:
        _panels = Panels(Gui.getMainWindow())
        _panels.reset()
    elif not on and _panels:
        _panels.close()
        _panels.deleteLater()
        _panels = None


class Toggle:
    def __init__(self, text, tip, key, effect=None):
        self.text, self.tip, self.key, self.effect = text, tip, key, effect

    def GetResources(self):
        return {"MenuText": self.text, "ToolTip": self.tip, "Checkable": PARAM.GetBool(self.key, True)}

    def IsActive(self):
        return _panels is not None

    def Activated(self, state=0):
        PARAM.SetBool(self.key, bool(state))
        if self.effect:
            self.effect()


def changed():
    """The setting was changed."""
    if _panels:
        _panels.reset()


def register():
    Gui.addCommand("Blueslate_OnePanel", Toggle(
        "One Panel at a Time", "Shows a tool's Tasks panel in place of the tree, and properties as a tab", "OnePanel",
        changed))
    Gui.addCommand("Blueslate_FitFree", Toggle(
        "Fit Beside Panels", "Fits and keeps the model in the part of the view that panels leave free", "FitFree"))
    QtCore.QTimer.singleShot(50, update)       # after the feature tree is in place
