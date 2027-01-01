# SPDX-License-Identifier: LGPL-2.1-or-later
"""Compact mode: in a narrow window, a one-row ribbon, narrower floating panels, and panels collapsed into a button.

In a low window, only the ribbon changes: to one row, and then to its tabs, which open the groups over the view.

FreeCAD saves every change of a floating panel's width as the user's own. The width from before is therefore kept in
Mod/Blueslate until it is given back: when the window grows, when compact mode or the theme is switched off, or at the
next start if FreeCAD was closed in between.
"""
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets

import blueslate_collapse
import blueslate_panels
import blueslate_prefs as prefs
import blueslate_ribbon
from blueslate_commands import Toggle

Qt = QtCore.Qt
MODES = prefs.CHOICES["CompactMode"]
BELOW, ABOVE = 1100, 1160                      # window widths; the gap keeps it from flickering
LOW, FLAT, STEP = 600, 460, 40                 # window heights for one row and for only the tabs, and the gap
ROOM, BACK = 600, 660                          # for the model: panels collapse below, and come back from
SHARE = 0.45                                   # of the view's width, for all side panels together
NARROWEST = 210
SIDES = ("OverlayLeft", "OverlayRight")


def mode():
    return prefs.read("CompactMode")


def collapse():
    return prefs.read("CollapsePanels")


def choose(total, widths, collapsed):
    """The sides to collapse, of {name: width when open} from left to right.

    total is the width for the model and the panels together, and collapsed what is collapsed now. The widths count
    as open even then. Otherwise hiding a panel would make room, which shows it, which takes the room again.
    """
    found = set(collapsed) & set(widths)

    def room(names):
        return total - sum(w for n, w in widths.items() if n not in names)
    while room(found) < ROOM and len(found) < len(widths):
        found.add(max((n for n in widths if n not in found), key=widths.get))
    for name in sorted(reversed(widths), key=widths.get):    # the last to go is the first to come back
        if name in found and room(found - {name}) >= BACK:
            found.discard(name)
    return found


def form(mode, narrow, height, now):
    """How much of the ribbon to show: 0 all of it, 1 one row, 2 only the tabs. `now` is what the height gave last."""
    low = 2 if height < FLAT + (STEP if now == 2 else 0) else 1 if height < LOW + (STEP if now else 0) else 0
    return low, 0 if mode == "Never" else max(low, int(narrow or mode == "Always"))


class Side:
    """The panels floating at one side."""

    def __init__(self, window, name):
        self.window, self.name = window, name
        self.saved = App.ParamGet("User parameter:BaseApp/MainWindow/DockWindows/" + name)
        self.key = "Compact" + name            # where the user's own width waits
        self.last = None                       # the width set here; another one means that the user dragged the edge

    def panel(self):
        found = self.window.findChild(QtWidgets.QTabWidget, self.name)
        return found if found and found.count() else None

    def width(self):
        """FreeCAD's own record. A hidden panel's widget can be narrower."""
        return self.saved.GetInt("Width", 0)

    def own_width(self):
        return prefs.PARAM.GetInt(self.key, 0)

    def set_width(self, width):
        """Move the panel's edge with FreeCAD's own handle, as a drag does.

        This emits the handle's signal. FreeCAD can send a mouse event to what is behind the panel instead,
        depending on where the pointer is.
        """
        panel = self.panel()
        grip = next((w for w in panel.findChildren(QtWidgets.QWidget)
                     if w.metaObject().className() == "Gui::OverlaySizeGrip"), None) if panel else None
        if not grip or self.width() == width:
            return
        if blueslate_panels._panels:
            blueslate_panels._panels.hold()    # keeps the model centred beside the panel
        x = width - 1 if self.name == "OverlayLeft" else panel.width() - width
        QtCore.QMetaObject.invokeMethod(grip, "dragMove", Qt.DirectConnection,
                                        QtCore.Q_ARG(QtCore.QPoint, panel.mapToGlobal(QtCore.QPoint(x, 0))))

    def narrow(self, limit):
        if not self.panel() or not self.width():
            return
        if self.last is not None and self.width() != self.last:
            return                             # the user's choice, until compact mode ends
        if not self.own_width():
            prefs.PARAM.SetInt(self.key, self.width())
        self.set_width(min(self.own_width(), limit))
        self.last = self.width()

    def give_back(self):
        self.last = None
        if self.own_width() and self.panel():
            self.set_width(self.own_width())
            if self.width() == self.own_width():
                prefs.PARAM.RemInt(self.key)


class Compact(QtCore.QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window, self.on = window, False   # on: for the width
        self.low = 0                           # the form of the ribbon that the height asks for
        self.sides = [Side(window, name) for name in SIDES]
        self.mdi = window.findChild(QtWidgets.QMdiArea)
        blueslate_collapse.give_back(window)   # from a session that ended in a narrow window
        self.folds = [blueslate_collapse.Fold(window, name) for name in SIDES]
        self.decided = None                    # for which window and panels
        self.tool, self.due = False, False     # is a tool open, and did the window change since?
        self.listed = []                       # docks whose View > Panels entry is watched
        blueslate_panels.listeners.append(self.follow)
        QtCore.QObject.connect(window, QtCore.SIGNAL("mainWindowClosed()"), self.leave)   # before the layout is saved
        self.soon = QtCore.QTimer(self, singleShot=True, interval=30)
        self.soon.timeout.connect(self.check)
        self.look = QtCore.QTimer(self, interval=500)   # panels can be made to float at any time
        self.look.timeout.connect(self.check)
        window.installEventFilter(self)
        self.look.start()
        self.check()

    def eventFilter(self, _, event):
        if event.type() == QtCore.QEvent.Resize:
            self.soon.start()
        return False

    def wanted(self):
        if mode() != "Automatic":
            return mode() == "Always"
        return self.window.width() < (ABOVE if self.on else BELOW)

    def check(self):
        self.on = self.wanted()
        self.low, ribbon = form(mode(), self.on, self.window.height(), self.low)
        blueslate_ribbon.set_form(ribbon)
        shown = [s for s in self.sides if s.panel()]
        for side in shown:
            if self.on:
                side.narrow(max(NARROWEST, int(self.mdi.width() * SHARE / len(shown))))
            else:
                side.give_back()
        self.fold()

    # collapsing panels --------------------------------------------------------
    def fold(self):
        """Decide again if the window's size or the panels' place changed. Dragging a panel's edge is neither."""
        on = self.on and collapse()
        now = on, self.window.width(), [f.place() for f in self.folds]
        if self.decided and now[1] == self.decided[1]:
            for f in self.folds:
                f.note_docked()
        if now == self.decided:
            return
        self.decided = now
        # The side with a tool's panel stays open. It is decided when the tool closes.
        busy = [f for f in self.folds if f.holds_tool()] if on else []
        self.due = bool(busy)
        rest = [f for f in self.folds if f not in busy]
        total = self.mdi.width() + sum(f.docked_now() for f in rest) - sum(f.tool_width() for f in busy)
        widths = {f.name: f.width() for f in rest if f.width()} if on else {}
        chosen = choose(total, widths, [f.name for f in rest if f.collapsed])
        for f in rest:
            f.collapsed = f.name in chosen
            f.opened = f.opened and f.collapsed
        if any(f.stale() for f in rest) and blueslate_panels._panels:
            blueslate_panels._panels.hold()    # the model moves to the middle of the new free area
        for f in rest:
            f.apply()

    def follow(self):
        """Runs often, after One Panel at a Time has arranged the panels for a tool."""
        for dock in self.window.findChildren(QtWidgets.QDockWidget):
            if dock not in self.listed:
                self.listed.append(dock)
                dock.toggleViewAction().triggered.connect(lambda *_, d=dock: self.picked(d))
        tool = blueslate_panels.busy()
        if tool != self.tool:
            self.tool = tool
            if not tool and self.due:
                self.decided = None
                self.fold()
            for f in self.folds:
                f.apply()
        for f in self.folds:
            if not f.wanted() and f.stale():   # something else showed a panel, such as One Panel at a Time
                f.apply()
            f.place_button()

    def picked(self, dock):
        """An entry of View > Panels was used. FreeCAD does that too, when a tool opens or closes."""
        if self.tool or blueslate_panels.busy():
            return
        for f in self.folds:
            if f.collapsed and not f.opened and f.holds(dock):
                f.open(True)

    def leave(self):
        """Every panel as the user had it."""
        self.look.stop()
        self.soon.stop()
        if self.follow in blueslate_panels.listeners:
            blueslate_panels.listeners.remove(self.follow)
        for f in self.folds:
            f.close()
        self.folds = []

    def close(self):
        self.leave()
        QtCore.QObject.disconnect(self.window, QtCore.SIGNAL("mainWindowClosed()"), self.leave)
        self.window.removeEventFilter(self)
        blueslate_ribbon.set_form(blueslate_ribbon.FULL)


class CompactMode:
    """A submenu with the three choices."""

    def GetResources(self):
        return {"MenuText": "Compact Mode", "ToolTip": "Narrows the ribbon and the floating panels"}

    def GetCommands(self):
        return tuple("Blueslate_Compact" + m for m in MODES)


class Choice:
    TIPS = {"Automatic": "Compact mode in windows narrower than 1,100 or lower than 600 pixels",
            "Always": "Compact mode in any window",
            "Never": "No compact mode"}

    def __init__(self, name):
        self.name = name

    def GetResources(self):
        return {"MenuText": self.name, "ToolTip": self.TIPS[self.name], "Checkable": mode() == self.name}

    def IsActive(self):
        return _compact is not None

    def Activated(self, *_):
        prefs.write("CompactMode", self.name)
        changed()


def mark():
    """Tick the current choice."""
    # FreeCAD keeps the actions of a submenu with its parent
    for m, action in zip(MODES, Gui.Command.get("Blueslate_CompactMode").getAction()):
        action.setChecked(m == mode())


_compact = None


def update():
    """Run while a Blueslate theme is active."""
    global _compact
    on = prefs.themed()
    if on and not _compact:
        _compact = Compact(Gui.getMainWindow())
    elif not on:
        if _compact:
            _compact.close()
            _compact.deleteLater()
            _compact = None
        for name in SIDES:                     # also when the theme changed while FreeCAD was closed
            Side(Gui.getMainWindow(), name).give_back()
        blueslate_collapse.give_back(Gui.getMainWindow())


def changed():
    """The setting was changed."""
    mark()
    if _compact:
        _compact.check()


def register():
    for m in MODES:
        Gui.addCommand("Blueslate_Compact" + m, Choice(m))
    Gui.addCommand("Blueslate_CompactMode", CompactMode())
    Gui.addCommand("Blueslate_CollapsePanels", Toggle(
        "Collapse Panels", "In compact mode, collapses side panels into a button when they leave too little room",
        "CollapsePanels", changed))
    QtCore.QTimer.singleShot(100, update)      # after the ribbon and the panels are in place
