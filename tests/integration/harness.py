# SPDX-License-Identifier: LGPL-2.1-or-later
"""Shared helpers for the scenarios. They run inside FreeCAD, started by tests/run.py."""
import json
import math
import os
import re
import sys
import traceback

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest              # FreeCAD's PySide has no QtTest

Qt = QtCore.Qt
PREFS = "User parameter:BaseApp/Preferences/"
PHASE = int(os.environ["BLUESLATE_PHASE"])
ADDON = os.environ["BLUESLATE_ADDON"]         # where the add-on really is
OPTIONS = json.loads(os.environ["BLUESLATE_OPTIONS"])
NUMBER = r"[-+]?[\d.]+(?:e[-+]?\d+)?"


def param(path):
    return App.ParamGet(PREFS + path)


def mw():
    return Gui.getMainWindow()


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def wait(ms=200):
    """Let the event loop run. A Python error in a slot is raised from here."""
    QTest.qWait(ms)


def wait_until(condition, message, timeout=10.0):
    clock = QtCore.QElapsedTimer()
    clock.start()
    while True:
        value = condition()
        if value:
            return value
        check(clock.elapsed() < timeout * 1000, "Timed out waiting: " + message)
        QTest.qWait(30)


def settle(timeout=5.0):
    """Let FreeCAD catch up. On a busy computer, laying out the window or changing the theme can hold up the event loop
    for a second, and everything behind it is late. Four short waits in a row that end on time mean that it is done."""
    total, clock, calm = QtCore.QElapsedTimer(), QtCore.QElapsedTimer(), 0
    total.start()
    while calm < 4 and total.elapsed() < timeout * 1000:
        clock.start()
        wait(50)
        calm = calm + 1 if clock.elapsed() < 100 else 0


def shot(name):
    screen = QtGui.QGuiApplication.primaryScreen()
    screen.grabWindow(0).save(os.path.join(os.environ["BLUESLATE_SHOTS"], f"{PHASE}-{name}.png"))


def resize_window(width=1400, height=900):
    mw().showNormal()
    mw().setGeometry(0, 0, width, height)
    mw().activateWindow()
    wait(700)                                  # FitFree settles after 220 ms, then glides
    settle()


def run(main):
    """Start `main` once FreeCAD is up, record how it went, and end the process."""
    def go():
        error = None
        try:
            resize_window()
            main()
            shot("end")
        except BaseException:
            error = traceback.format_exc()
            try:
                shot("failure")
            except Exception:
                pass
        console = ""
        try:
            view = mw().findChild(QtWidgets.QDockWidget, "Report view")
            console = view.findChild(QtWidgets.QTextEdit).toPlainText()
            App.saveParameter()                # os._exit skips FreeCAD's own saving
        except Exception:
            error = error or traceback.format_exc()
        with open(os.environ["BLUESLATE_RESULT"], "w", encoding="utf-8") as f:
            json.dump({"error": error, "console": console}, f)
        sys.stdout.flush()
        os._exit(0)
    QtCore.QTimer.singleShot(4000, go)


# themes and commands -------------------------------------------------------
def theme():
    return param("MainWindow").GetString("Theme", "")


def apply_theme(name):
    """Choose a theme in Preferences, as a user does. Return the themes listed there."""
    listed, errors = [], []

    def choose():
        dialog = QtWidgets.QApplication.activeModalWidget()
        try:
            box = dialog.findChild(QtWidgets.QComboBox, "themesCombobox")
            listed.extend(box.itemText(i) for i in range(box.count()))
            check(name in listed, f"{name} is not listed: {listed}")
            box.setCurrentText(name)
            box.activated.emit(box.currentIndex())  # Preferences only applies a choice made by the user
            buttons = dialog.findChild(QtWidgets.QDialogButtonBox, "buttonBox")
            buttons.button(QtWidgets.QDialogButtonBox.Ok).click()
        except Exception:
            errors.append(traceback.format_exc())
            if dialog:
                dialog.reject()
    QtCore.QTimer.singleShot(1500, choose)
    Gui.showPreferences("General", 0)
    check(not errors, "".join(errors))
    wait(1500)
    settle()
    check(theme() == name, f"The theme is {theme()!r}, not {name!r}")
    return listed


def action(command):
    return Gui.Command.get(command).getAction()[0]


def trigger(command):
    action(command).trigger()
    wait(600)
    settle()


def workbench(name):
    Gui.activateWorkbench(name)
    wait(700)
    settle()


def menu_of(parent, name):
    """The submenu of a menu or menu bar whose title is `name`, or None."""
    return next((a.menu() for a in parent.actions() if a.menu() and a.text().replace("&", "") == name), None)


def blueslate_menu():
    view = next(a.menu() for a in mw().menuBar().actions() if a.objectName() == "&View")    # the same in any language
    view.aboutToShow.emit()
    menu = menu_of(view, "Blueslate")
    check(menu is not None, "The View menu has no Blueslate submenu")
    return menu


def report():
    return dock("Report view").findChild(QtWidgets.QTextEdit).toPlainText()


# widgets -------------------------------------------------------------------
def click(widget, pos=None, double=False):
    point = pos if pos is not None else widget.rect().center()
    # FreeCAD drops a press anywhere while the real pointer is over an empty part of a floating panel
    QtGui.QCursor.setPos(widget.mapToGlobal(point))
    if double:
        QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, point)
        QTest.mouseDClick(widget, Qt.LeftButton, Qt.NoModifier, point)
    else:
        QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, point)
    wait(200)


def ribbon():
    return mw().findChild(QtWidgets.QToolBar, "BlueslateRibbon")


def dock(name):
    return mw().findChild(QtWidgets.QDockWidget, name)


def by_class(name):
    return next((w for w in mw().findChildren(QtWidgets.QWidget) if w.metaObject().className() == name), None)


def feature_tree():
    return mw().findChild(QtWidgets.QTreeWidget, "FeatureTree")


def arrange_docked():
    """FreeCAD keeps docked positions in a binary blob, so put the panels together here."""
    if not OPTIONS["layout"].startswith("docked"):
        return
    names = ["Model"] if OPTIONS["layout"].endswith("combined") else ["Tree view", "Property view"]
    docks = [dock(n) for n in names] + [dock("Tasks")]
    check(all(docks), f"Missing a panel: {names}")
    for d in docks:
        mw().addDockWidget(Qt.LeftDockWidgetArea, d)
    for above, below in zip(docks, docks[1:], strict=False):
        mw().splitDockWidget(above, below, Qt.Vertical)
    for d in docks[:-1]:
        d.show()
    docks[-1].hide()
    wait(500)
    if theme().startswith("Blueslate "):       # One Panel decides about properties when switched on
        trigger("Blueslate_OnePanel")
        trigger("Blueslate_OnePanel")


# documents -----------------------------------------------------------------
def new_document(name="Part"):
    doc = App.newDocument(name)
    wait(500)
    return doc


def add_sketch(body, name, geometry, constraints=()):
    sketch = body.newObject("Sketcher::SketchObject", name)
    plane = next(f for f in body.Origin.OriginFeatures if f.Role == "XY_Plane")
    sketch.AttachmentSupport = (plane, [""])
    sketch.MapMode = "FlatFace"
    sketch.addGeometry(geometry, False)
    for c in constraints:
        sketch.addConstraint(c)
    return sketch


def new_part():
    """A body with a pad, a pocket and a fillet. Its first sketch is under-constrained."""
    import Part
    import Sketcher
    doc = new_document()
    body = doc.addObject("PartDesign::Body", "Body")
    corners = [App.Vector(x, y, 0) for x, y in ((-20, -15), (20, -15), (20, 15), (-20, 15))]
    lines = [Part.LineSegment(a, b) for a, b in zip(corners, corners[1:] + corners[:1], strict=True)]
    joins = [Sketcher.Constraint("Coincident", i, 2, (i + 1) % 4, 1) for i in range(4)]
    base = add_sketch(body, "Sketch", lines, joins)
    pad = body.newObject("PartDesign::Pad", "Pad")
    pad.Profile, pad.Length = base, 10
    circle = Part.Circle(App.Vector(0, 0, 0), App.Vector(0, 0, 1), 5)
    hole = add_sketch(body, "Sketch001", [circle], [Sketcher.Constraint("Coincident", 0, 3, -1, 1),
                                                    Sketcher.Constraint("Radius", 0, 5.0)])
    pocket = body.newObject("PartDesign::Pocket", "Pocket")
    pocket.Profile, pocket.Length, pocket.Reversed = hole, 5, True
    doc.recompute()
    upright = next(i for i, e in enumerate(pocket.Shape.Edges, 1)
                   if abs(e.BoundBox.ZLength - 10) < 1e-6 and e.BoundBox.XLength < 1e-6)
    fillet = body.newObject("PartDesign::Fillet", "Fillet")
    fillet.Base, fillet.Radius = (pocket, [f"Edge{upright}"]), 2
    for o in (base, hole, pad, pocket):
        o.ViewObject.Visibility = False
    doc.recompute()
    check(all(o.isValid() for o in (pad, pocket, fillet)), "The test part did not build")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    wait(800)
    return doc


# the 3D view ---------------------------------------------------------------
def view():
    return Gui.ActiveDocument.ActiveView


def port():
    return view().graphicsView().viewport()


def camera():
    """The fields of the camera that matter here. pivy is often missing, so read the text."""
    text = view().getCamera()

    def get(field, count):
        found = re.search(r"\b" + field + r"((?:\s+" + NUMBER + r"){" + str(count) + r"})", text)
        return [float(v) for v in found.group(1).split()] if found else None
    ortho = "Orthographic" in text
    return {"ortho": ortho, "position": get("position", 3),
            "size": get("height" if ortho else "focalDistance", 1)[0]}


def screen_point(vector):
    """Where a point of the model is drawn, in the viewport's own pixels, y downwards.

    In a view that is taller than wide, FreeCAD draws the model smaller than getPointOnScreen says.
    """
    x, y = view().getPointOnScreen(vector)[:2]
    middle = QtCore.QPointF(port().width() / 2, port().height() / 2)
    return middle + (QtCore.QPointF(x, port().height() - y) - middle) * min(1, port().width() / port().height())


def model_point(pos):
    """A model point drawn under a viewport position."""
    return view().getPoint(int(round(pos.x())), int(round(port().height() - pos.y())))


def scroll(pos, delta):
    """One real scroll event at a viewport position. sendEvent on the viewport never zooms."""
    window = mw().windowHandle()
    at = window.mapFromGlobal(port().mapToGlobal(QtCore.QPoint(int(pos.x()), int(pos.y()))))
    QTest.wheelEvent(window, QtCore.QPointF(at), QtCore.QPoint(0, delta))


def wait_still(timeout=15.0):
    """Wait until the camera has stopped moving."""
    last = [None, 0]

    def still():
        now = view().getCamera()
        last[0], last[1] = now, last[1] + 1 if now == last[0] else 0
        wait(30)
        return last[1] >= 8
    wait_until(still, "the camera to stop", timeout)


def log_ratio(before, after):
    return math.log(after["size"] / before["size"])


# the feature tree ----------------------------------------------------------
NAME, KIND = Qt.UserRole, Qt.UserRole + 1     # what tree_rows.py stores in a row


def rows(parent=None):
    """The tree's rows below `parent`, top to bottom. The tree makes those below a folded row when it is unfolded, so
    ask it for all of them first."""
    if not parent and feature_tree():
        from freecad.Blueslate import tree as blueslate_tree
        blueslate_tree._panel.grow(blueslate_tree._panel.top_rows())
    parent = parent or feature_tree().invisibleRootItem()
    for i in range(parent.childCount()):
        yield parent.child(i)
        yield from rows(parent.child(i))


def row_of(name):
    """The row of a document object, once the tree has caught up."""
    return wait_until(lambda: next((r for r in rows() if r.data(0, NAME) == name and r.data(0, KIND)
                                    not in ("bar", "material")), None), f"a row for {name}")


def row_point(item, column=0):
    """Scroll a row into view and return where to click it."""
    tree = feature_tree()
    tree.scrollToItem(item)                   # no waiting here: a rebuild would delete the row
    rect = tree.visualItemRect(item)
    x = tree.columnViewportPosition(column) + tree.columnWidth(column) // 2 if column else rect.left() + 30
    return QtCore.QPoint(x, rect.center().y())


class Frames(QtCore.QObject):
    """Counts the scrolls that reach FreeCAD's 3D viewer: one for each frame of a zoom.

    Smooth zoom follows the clock, so it draws fewer frames on a busy computer. A timer as fast as the zoom's own
    counts how many turns the computer had time for until the last scroll, and for as long as a zoom should take.
    """
    ENOUGH = 5
    DURATION = 130                             # ms, the default of ZoomDuration

    def __init__(self):
        super().__init__(mw())
        self.count = self.ticks = self.turns = 0
        self.clock = QtCore.QElapsedTimer()
        self.timer = QtCore.QTimer(self, interval=8)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.turn)
        self.timer.start()
        self.viewer = port().parentWidget()
        self.viewer.installEventFilter(self)

    def turn(self):
        if self.count:
            self.ticks += 1
            if self.clock.elapsed() <= self.DURATION:
                self.turns = self.ticks

    def eventFilter(self, widget, event):
        if event.type() == QtCore.QEvent.Wheel:
            if not self.count:
                self.clock.start()
            self.count += 1
            self.turns = self.ticks
        return False

    def stop(self):
        self.timer.stop()
        self.viewer.removeEventFilter(self)

    def smooth(self):
        """Whether the zoom had enough frames, or as many as a busy computer had time for. One is never smooth."""
        return self.count >= max(2, min(self.ENOUGH, self.turns))
