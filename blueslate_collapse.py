# SPDX-License-Identifier: LGPL-2.1-or-later
"""Collapse the panels at one side of the window into a button. Compact mode decides when.

A floating panel is hidden without changing FreeCAD's settings. FreeCAD shows it again when a tool opens and after
every resize, so it is hidden again before it is drawn. Docked panels can only be hidden one by one, which FreeCAD
stores. Their names are therefore kept in Mod/Blueslate until they are back, also if FreeCAD was closed in between.
"""
import FreeCAD as App
from PySide import QtCore, QtWidgets

import blueslate_panels
import blueslate_prefs as prefs
import blueslate_ribbon
from blueslate_panels import busy, overlay_of

Qt = QtCore.Qt
AREAS = {"OverlayLeft": Qt.LeftDockWidgetArea, "OverlayRight": Qt.RightDockWidgetArea}
BUTTON, MARGIN = 34, 8


def record_key(name):
    return "Collapsed" + name


def recorded(name):
    """The docked panels that were hidden here."""
    return [n for n in prefs.PARAM.GetString(record_key(name), "").split(",") if n]


def give_back(window):
    """Show docked panels that are still hidden from an earlier session."""
    for name in AREAS:
        for d in filter(None, (window.findChild(QtWidgets.QDockWidget, n) for n in recorded(name))):
            d.show()
        prefs.PARAM.RemString(record_key(name))


class Button(QtWidgets.QToolButton):
    def __init__(self, window):
        super().__init__(window)
        self.setObjectName("PanelButton")
        self.setCheckable(True)
        self.setFocusPolicy(Qt.NoFocus)        # keys and a drawing in progress stay with the view
        self.setFixedSize(BUTTON, BUTTON)
        self.setIconSize(QtCore.QSize(18, 18))
        self.hide()


class Fold(QtCore.QObject):
    """All panels at one side of the window."""

    def __init__(self, window, name):
        super().__init__(window)
        self.window, self.name, self.area = window, name, AREAS[name]
        self.saved = App.ParamGet("User parameter:BaseApp/MainWindow/DockWindows/" + name)
        self.mdi = window.findChild(QtWidgets.QMdiArea)
        self.collapsed = False                 # there is no room for them
        self.opened = False                    # but the user wants to see them
        self.veiled = False                    # the floating panel is hidden here
        self.docked = 0                        # the width of the docked panels while the window kept its size
        self.panel = window.findChild(QtWidgets.QTabWidget, name)   # FreeCAD never deletes it
        self.button = Button(window)
        self.button.clicked.connect(self.toggle)
        for w in (self.panel, self.mdi):
            if w:
                w.installEventFilter(self)

    def close(self):
        """Everything as FreeCAD has it."""
        self.collapsed = self.opened = False
        self.apply()
        for w in (self.panel, self.mdi):
            if w:
                w.removeEventFilter(self)
        self.button.hide()
        self.button.deleteLater()
        self.deleteLater()

    # what is here -------------------------------------------------------------
    def overlay(self):
        return self.panel if self.panel and self.panel.count() else None

    def docks(self):
        """The docked panels, also hidden ones."""
        return [d for d in self.window.findChildren(QtWidgets.QDockWidget, options=Qt.FindDirectChildrenOnly)
                if not d.isFloating() and self.window.dockWidgetArea(d) == self.area]

    def shown_docks(self):
        return [d for d in self.docks() if not d.isHidden()]

    def holds(self, dock):
        return bool(dock) and (overlay_of(dock) is self.overlay() if overlay_of(dock) else dock in self.docks())

    def holds_tool(self):
        return busy() and self.holds(self.window.findChild(QtWidgets.QDockWidget, "Tasks"))

    def hides_itself(self):
        """FreeCAD's own modes for hiding a floating panel. Its default at the right is to show it only for a tool."""
        right = self.area == Qt.RightDockWidgetArea
        return any(self.saved.GetBool(m, right and m == "TaskShow")
                   for m in ("AutoHide", "EditShow", "EditHide", "TaskShow"))

    def place(self):
        """What is where, whether it is visible or not."""
        overlay = self.overlay()
        split = blueslate_panels.splitter_of(overlay) if overlay else None
        return (tuple(split.widget(i).objectName() for i in range(split.count())) if split else (),
                self.hides_itself(), tuple(sorted(d.objectName() for d in self.docks())))

    def in_3d(self):
        """Whether the page in front is a 3D view. FreeCAD hides floating panels itself beside other pages."""
        page = self.mdi.activeSubWindow()
        return bool(page) and any(v.metaObject().className() == blueslate_panels.VIEWER
                                  for v in page.findChildren(QtWidgets.QGraphicsView))

    def is_open(self):
        return self.opened and not (self.overlay() and not self.in_3d() and not self.panel.isVisible())

    # widths -------------------------------------------------------------------
    def floating_width(self):
        """The width of the floating panel when it is open, or 0 if it can't be collapsed."""
        if not self.overlay() or set(self.place()[0]) <= {"Tasks"} or self.hides_itself():
            return 0
        if not self.veiled and not self.panel.isVisible() and self.in_3d():
            return 0                           # the user hid it
        return self.saved.GetInt("Width", 0)

    def docked_now(self):
        """What the docked panels take away from the view now."""
        widths = [d.width() for d in self.shown_docks()]
        gap = self.window.style().pixelMetric(QtWidgets.QStyle.PM_DockWidgetSeparatorExtent, None, self.window)
        return max(widths) + gap if widths else 0

    def note_docked(self):
        """The window has kept its size, so this is the user's width. In a shrinking one Qt squeezes the panels."""
        if self.shown_docks() and not recorded(self.name):
            self.docked = self.docked_now()

    def width(self):
        """What all panels here take away from the view when they are open."""
        docked = self.docked if recorded(self.name) else self.docked_now() and max(self.docked_now(), self.docked)
        return self.floating_width() + docked

    def tool_width(self):
        return self.saved.GetInt("Width", 0) if self.overlay() and self.panel.isVisible() else 0

    # showing and hiding -------------------------------------------------------
    def wanted(self):
        return not self.collapsed or self.opened

    def stale(self):
        """Whether `apply` would change what is visible."""
        if self.wanted():
            return self.veiled or bool(recorded(self.name))
        if self.holds_tool():
            return self.veiled
        return bool(self.overlay() and self.panel.isVisible()) or bool(self.shown_docks())

    def apply(self):
        if self.wanted():
            self.unveil()
            self.show_docks()
        elif self.holds_tool():
            self.unveil()                      # docked, FreeCAD shows only the Tasks panel
        else:
            if self.overlay() and not self.hides_itself():
                self.veil()
            self.hide_docks()
        self.place_button()

    def veil(self):
        self.veiled = True
        if self.panel.isVisible():
            self.leave_focus([self.panel])
            self.panel.hide()

    def unveil(self):
        if not self.veiled:
            return
        self.veiled = False
        if not self.overlay():
            return
        if blueslate_panels.one_panel() and blueslate_panels._panels:
            blueslate_panels._panels.arrange(busy())
        split = blueslate_panels.splitter_of(self.panel)
        for i in range(split.count()):         # changing the workbench hides them one by one
            split.widget(i).show()
        self.panel.show()
        self.panel.raise_()

    def hide_docks(self):
        shown = self.shown_docks()
        if not shown:
            return
        names = recorded(self.name)
        if not names:
            self.docked = max(self.docked, self.docked_now())
        # the front one of a stack of tabs comes last, and is raised again
        shown.sort(key=lambda d: not d.visibleRegion().isEmpty())
        prefs.PARAM.SetString(record_key(self.name), ",".join(
            [n for n in names if n not in [d.objectName() for d in shown]] + [d.objectName() for d in shown]))
        self.leave_focus(shown)
        for d in shown:
            d.hide()
        self.window.layout().activate()

    def show_docks(self):
        names = recorded(self.name)
        if not names:
            return
        docks = [d for d in (self.window.findChild(QtWidgets.QDockWidget, n) for n in names) if d]
        prefs.PARAM.RemString(record_key(self.name))
        for d in docks:
            d.show()
        if blueslate_panels.one_panel() and blueslate_panels._panels:
            blueslate_panels._panels.arrange(busy())
        self.window.layout().activate()
        here = self.shown_docks()
        if here and self.docked and self.docked_now() != self.docked:
            gap = self.docked_now() - max(d.width() for d in here)
            self.window.resizeDocks(here[:1], [self.docked - gap], Qt.Horizontal)
        for d in docks[-1:]:
            if d in here and self.window.tabifiedDockWidgets(d):
                d.raise_()

    def leave_focus(self, widgets):
        """Give the focus to the view before it is hidden with a panel. Qt would choose any other field."""
        focus = QtWidgets.QApplication.focusWidget()
        if focus and any(w is focus or w.isAncestorOf(focus) for w in widgets):
            page = self.mdi.activeSubWindow()
            (page.widget() if page and page.widget() else self.window).setFocus()

    # the user -----------------------------------------------------------------
    def toggle(self, *_):
        self.open(not self.is_open())

    def open(self, on):
        """Show or hide the panels for the user. The view must not move, now or at the next resize."""
        panels = blueslate_panels._panels
        if panels:
            panels.catch_up()
        self.opened = on
        self.apply()
        if on and self.overlay() and not self.in_3d():
            if not self.panel.isVisible():
                self.panel.show()
            inside = next((w for w in self.panel.findChildren(QtWidgets.QAbstractItemView) if w.isVisible()), None)
            if inside:
                inside.setFocus()              # or FreeCAD hides the panel again
        if panels:
            panels.stay()

    # the button ---------------------------------------------------------------
    def place_button(self):
        """In the corner of the view, or beside the open panel."""
        if not self.collapsed or self.holds_tool() or not (self.width() or recorded(self.name)):
            self.button.hide()
            return
        port = self.mdi.viewport()             # without the document tabs
        area = QtCore.QRect(port.mapTo(self.window, QtCore.QPoint(0, 0)), port.size())
        open_panel = self.panel.geometry() if self.overlay() and self.panel.isVisible() else None
        if self.area == Qt.LeftDockWidgetArea:
            x = (max(area.left(), open_panel.right() + 1) if open_panel else area.left()) + MARGIN
        else:
            x = (min(area.right() + 1, open_panel.left()) if open_panel else area.right() + 1) - MARGIN - BUTTON
        self.button.move(x, area.top() + MARGIN + self.cube_height())
        self.button.setChecked(self.is_open())
        self.button.setToolTip("Hide panels" if self.is_open() else "Show panels")
        if self.button.isHidden():
            self.button.show()
            if not blueslate_ribbon.dropped():
                self.button.raise_()

    def cube_height(self):
        """The room that the navigation cube takes in this corner."""
        cube = prefs.group("NaviCube")
        corner = 0 if self.area == Qt.LeftDockWidgetArea else 1
        if not self.in_3d() or not prefs.group("View").GetBool("ShowNaviCube", True) \
                or cube.GetInt("CornerNaviCube", 1) != corner:
            return 0
        return cube.GetInt("OffsetY", 0) + int(cube.GetInt("CubeSize", 132) * 1.1)

    def eventFilter(self, widget, event):
        kind = event.type()
        if widget is self.panel and kind == QtCore.QEvent.Show and self.veiled:
            if self.holds_tool():
                self.unveil()                  # with the Tasks panel in place of the tree from the start
                self.place_button()
            else:
                self.panel.hide()
        elif kind in (QtCore.QEvent.Resize, QtCore.QEvent.Move, QtCore.QEvent.Show, QtCore.QEvent.Hide):
            self.place_button()
        return False
