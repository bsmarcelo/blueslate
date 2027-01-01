# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assertions about the ribbon that more than one scenario needs."""
from harness import *  # noqa: F403


def tab_bar():
    return ribbon().findChild(QtWidgets.QTabBar, "RibbonTabs")


def arrows():
    return [b for b in tab_bar().findChildren(QtWidgets.QToolButton) if b.isVisible()]


def check_tabs(where):
    bar = tab_bar()
    check(bar.count() >= 8, f"{where}: only {bar.count()} tabs")
    check(not arrows(), f"{where}: the tabs have scroll arrows")
    last = bar.tabRect(bar.count() - 1)
    check(last.right() < bar.width(), f"{where}: the last tab is cut off ({last.right()} of {bar.width()})")


def groups():
    return ribbon().findChild(QtWidgets.QWidget, "RibbonGroups")


def shown_groups():
    return [g for g in groups().findChildren(QtWidgets.QFrame, "RibbonGroup") if g.isVisible()]


def check_no_overflow(where):
    row, shown = groups(), shown_groups()
    check(shown, f"{where}: the ribbon has no groups")
    right = max(g.geometry().right() for g in shown)
    check(right < row.width(), f"{where}: the groups need {right + 1} px of {row.width()}")
    check(ribbon().width() <= mw().width(), f"{where}: the ribbon is wider than the window")
    extension = ribbon().findChild(QtWidgets.QToolButton, "qt_toolbar_ext_button")
    check(extension is None or not extension.isVisible(), f"{where}: the ribbon has an overflow button")
    check_tabs(where)


# the shortcut box ----------------------------------------------------------
def box():
    """The open shortcut box, or None."""
    return next((f for f in mw().findChildren(QtWidgets.QFrame, "ShortcutBox") if f.isVisible()), None)


def box_commands():
    """The texts of its buttons, in order."""
    return [b.text().replace("\n", " ") for b in box().findChildren(QtWidgets.QToolButton, "ShortcutButton")]


def press(key, modifiers=Qt.NoModifier, times=1):
    """Press and release a key where the focus is, as a keyboard does. A held key is pressed several times."""
    if modifiers == Qt.ShiftModifier and Qt.Key_A <= key <= Qt.Key_Z:
        key = chr(int(key))                    # QTest sends the text of a key code in lower case
    window = mw().windowHandle()               # not a widget: the release goes to whatever has the focus by then
    for _ in range(times):
        QTest.keyPress(window, key, modifiers)
        wait(30)
    QTest.keyRelease(window, key, modifiers)
    wait(150)


def open_box():
    check(box() is None, "The shortcut box is already open")
    press(Qt.Key_S, Qt.ShiftModifier)
    return wait_until(box, "Shift+S to open the shortcut box", 3)


class Runs:
    """Counts how often a command runs."""

    def __init__(self, command):
        self.count, self.action = 0, action(command)
        self.action.triggered.connect(self.add)

    def add(self, *_):
        self.count += 1

    def stop(self):
        self.action.triggered.disconnect(self.add)


# the camera ----------------------------------------------------------------
def spin(after_step=None):
    """Turn the view by a drag. Return whether it turned.

    Which button turns depends on the navigation style. In Blender's it is the middle one alone.
    """
    style = view().getNavigationType()
    view().setNavigationType("Gui::BlenderNavigationStyle")
    before, start = view().getCameraOrientation(), port().rect().center() + QtCore.QPoint(150, 150)
    QtGui.QCursor.setPos(port().mapToGlobal(start))
    QTest.mouseMove(port(), start)             # FreeCAD measures the drag from the pointer's last place
    wait(20)
    QTest.mousePress(port(), Qt.MiddleButton, Qt.NoModifier, start)
    for i in range(1, 11):
        to = start + QtCore.QPoint(8 * i, 5 * i)
        event = QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(to), QtCore.QPointF(port().mapToGlobal(to)),
                                  Qt.NoButton, Qt.MiddleButton, Qt.NoModifier)
        QtWidgets.QApplication.sendEvent(port(), event)
        wait(10)                               # FreeCAD ignores moves that come all at once
        if after_step:
            after_step()
    turned = not view().getCameraOrientation().isSame(before, 1e-3)
    QTest.mouseRelease(port(), Qt.MiddleButton, Qt.NoModifier, start + QtCore.QPoint(80, 50))
    view().setNavigationType(style)
    return turned


# compact mode --------------------------------------------------------------
def panel(side="OverlayLeft"):
    return mw().findChild(QtWidgets.QTabWidget, side)


def saved_width(side="OverlayLeft"):
    """The width that FreeCAD would use at the next start."""
    return App.ParamGet("User parameter:BaseApp/MainWindow/DockWindows/" + side).GetInt("Width")


def drag_edge(width):
    """Drag the edge of the panel at the left, as the user does."""
    QtGui.QCursor.setPos(port().mapToGlobal(QtCore.QPoint(port().width() - 40, port().height() - 40)))
    grip = next(w for w in panel().findChildren(QtWidgets.QWidget)
                if w.metaObject().className() == "Gui::OverlaySizeGrip")
    to = grip.mapFromGlobal(panel().mapToGlobal(QtCore.QPoint(width - 1, 5)))
    QTest.mousePress(grip, Qt.LeftButton)
    event = QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(to), QtCore.QPointF(grip.mapToGlobal(to)),
                              Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
    QtWidgets.QApplication.sendEvent(grip, event)
    QTest.mouseRelease(grip, Qt.LeftButton)
    wait(900)
    check(saved_width() == width, f"The drag gave {saved_width()}, not {width}")


def compact_choices():
    """The three choices, by name."""
    return {a.text(): a for a in Gui.Command.get("Blueslate_CompactMode").getAction()}


def choose_compact(name):
    compact_choices()[name].trigger()
    wait(600)
    ticked = [n for n, a in compact_choices().items() if a.isChecked()]
    check(ticked == [name], f"Ticked: {ticked}, not {name}")


def is_compact():
    """Whether the ribbon is one row of small icons without names."""
    names = [g.label for g in shown_groups() if g.label.isVisible()]
    large = [b for b in groups().findChildren(QtWidgets.QToolButton, "RibbonLarge") if b.isVisible()]
    check(names or not large, f"The ribbon is half compact: no names, but {len(large)} large buttons")
    return not names


# selection toolbar ---------------------------------------------------------
def bar():
    return next((b for b in mw().findChildren(QtWidgets.QFrame, "SelectionBar") if b.isVisible()), None)


def bar_commands():
    return [b.command for b in bar().buttons] if bar() else []


def pick(point, modifiers=Qt.NoModifier):
    """Click a point of the model, as the user does. Return where that is in the view."""
    pos = screen_point(point).toPoint()
    QtGui.QCursor.setPos(port().mapToGlobal(pos))
    wait(150)
    for step in (4, 0):                        # FreeCAD selects what it highlighted
        QTest.mouseMove(port(), pos + QtCore.QPoint(step, 0))
        wait(80)
    QTest.mouseClick(port(), Qt.LeftButton, modifiers, pos)
    return pos


def run_button(command):
    click(next(b for b in bar().buttons if b.command == command))
    wait(1300)


# reordering features -------------------------------------------------------
def snapshot(doc):
    """All that a move could change: order, tip, visibility, links, places and shapes."""
    from freecad.Blueslate import blueslate_reorder as reorder
    found = {}
    for o in doc.Objects:
        shape = getattr(o, "Shape", None)
        solid = shape is not None and not shape.isNull()
        found[o.Name] = {
            "group": [m.Name for m in getattr(o, "Group", [])], "tip": getattr(getattr(o, "Tip", None), "Name", None),
            "visible": o.Visibility, "valid": o.isValid(),
            "links": {p: [(t.Name, tuple(n)) for t, n in reorder.links(o, p)] for p in o.PropertiesList},
            "place": str(getattr(o, "Placement", "")),
            "shape": solid and extent(shape)}
    return found


def extent(shape):
    """Size and place of a shape. BoundBox depends on the mesh drawn on the screen, so it isn't exact."""
    if shape.BoundBox.DiagonalLength > 1e6:    # an endless plane
        return len(shape.Faces)
    box = shape.optimalBoundingBox(False)
    return [round(v, 3) + 0.0 for v in (shape.Volume, shape.Area, len(shape.Faces), box.XMin, box.YMin, box.ZMin,
                                        box.XMax, box.YMax, box.ZMax)]


def differences(before, after):
    return [f"{name}.{key}: {old[key]} -> {after.get(name, {}).get(key)}" for name, old in before.items()
            for key in old if after.get(name, {}).get(key) != old[key]] \
        + [f"new: {n}" for n in after if n not in before]


def order(body):
    from freecad.Blueslate import blueslate_reorder as reorder
    return [o.Name for o in reorder.solids(body)]


def block(name="Block"):
    """A block with pockets A and B at its ends, a fillet on a corner of the block and one on the rim of A."""
    import Part
    doc = new_document(name)
    body = doc.addObject("PartDesign::Body", "Body")
    c = [App.Vector(x, y, 0) for x, y in ((-30, -20), (30, -20), (30, 20), (-30, 20))]
    pad = body.newObject("PartDesign::Pad", "Pad")
    square = [Part.LineSegment(p, q) for p, q in zip(c, c[1:] + c[:1], strict=True)]
    pad.Profile, pad.Length = add_sketch(body, "Base", square), 10
    doc.recompute()
    for letter, x, radius in (("A", -15, 5), ("B", 15, 7)):
        pocket = body.newObject("PartDesign::Pocket", "Pocket" + letter)
        circle = Part.Circle(App.Vector(x, 0, 0), App.Vector(0, 0, 1), radius)
        pocket.Profile = add_sketch(body, "Sketch" + letter, [circle])
        pocket.Length, pocket.Reversed = 4, True
        doc.recompute()
    dress(doc, "Corner", lambda e: abs(e.BoundBox.ZLength - 10) < 1e-6 and e.BoundBox.XMin < -29
          and e.BoundBox.YMin < -19)
    dress(doc, "Rim", lambda e: e.Curve.TypeId == "Part::GeomCircle" and abs(e.Curve.Radius - 5) < 1e-6
          and abs(e.BoundBox.ZMax) < 1e-6)
    doc.recompute()
    for o in body.Group:
        o.Visibility = o is body.Tip
    doc.recompute()
    check(all(o.isValid() for o in doc.Objects), "The test block did not build")
    wait(500)
    doc.clearUndos()
    return doc


def dress(doc, name, chosen):
    base = doc.Body.Tip
    edge = next(i for i, e in enumerate(base.Shape.Edges, 1) if chosen(e))
    fillet = doc.Body.newObject("PartDesign::Fillet", name)
    fillet.Base, fillet.Radius = (base, [f"Edge{edge}"]), 1
    doc.recompute()
    return fillet


def search(text, keys):
    """Type into the command search, then press keys in its list."""
    field = ribbon().findChild(QtWidgets.QLineEdit, "RibbonSearch")
    QTest.keyClick(mw(), Qt.Key_K, Qt.ControlModifier)
    wait_until(field.hasFocus, "Ctrl+K to focus the search field")
    QTest.keyClicks(field, text)
    popup = field.completer().popup()
    wait_until(popup.isVisible, "the list of commands")
    for key in keys:
        QTest.keyClick(popup, key)
        wait(100)
    wait(1000)
    check(not popup.isVisible() and field.text() == "", "The search did not close")


# collapsed panels ----------------------------------------------------------
def part_with_panels():
    """A part, with the panels as One Panel at a Time wants them. arrange_docked shows a panel that it had hidden."""
    arrange_docked()
    doc = new_part()
    if OPTIONS["layout"].startswith("docked"):
        for _ in range(2):
            trigger("Blueslate_OnePanel")
    return doc


def tree_height():
    """How much of the tree can be seen, Blueslate's or FreeCAD's."""
    found = [feature_tree(), by_class("Gui::TreePanel")]
    return max([w.visibleRegion().boundingRect().height() for w in found if w and w.isVisible()], default=0)


def tasks_height():
    return dock("Tasks").visibleRegion().boundingRect().height()


def fold_buttons():
    """The buttons of the collapsed sides, from left to right."""
    return sorted((b for b in mw().findChildren(QtWidgets.QToolButton, "PanelButton") if b.isVisible()),
                  key=lambda b: b.x())


def free_width():
    """The width of the 3D view that no open panel covers."""
    covered = 0
    for side in ("OverlayLeft", "OverlayRight"):
        p = panel(side)
        if p and p.isVisible():
            covered += p.width()
    return port().width() - covered


class Paints(QtCore.QObject):
    """Counts how often the tree is drawn, to catch a flash."""

    def __init__(self):
        super().__init__(mw())
        self.count, self.port = 0, feature_tree().viewport()
        self.port.installEventFilter(self)

    def eventFilter(self, _, event):
        if event.type() == QtCore.QEvent.Paint:
            self.count += 1
        return False

    def stop(self):
        self.port.removeEventFilter(self)
        return self.count


def dock_settings():
    """What FreeCAD stores about its panels."""
    root = "User parameter:BaseApp/MainWindow/DockWindows"
    found = {}
    for path in (root, root + "/OverlayLeft", root + "/OverlayRight"):
        for _, name, value in App.ParamGet(path).GetContents() or []:
            found[path[len(root):] + "/" + name] = value
    return found


def panels_now():
    """Which panels are visible, and how wide."""
    return {d.objectName(): d.width() for d in mw().findChildren(QtWidgets.QDockWidget) if d.isVisible()}


def check_open(when, button=False):
    check(tree_height() > 200, f"{when}: {tree_height()} px of the tree are visible")
    check(len(fold_buttons()) == int(button), f"{when}: {len(fold_buttons())} buttons")
    if button:
        check(fold_buttons()[0].isChecked(), f"{when}: the button isn't checked")


def check_collapsed(when):
    check(tree_height() == 0, f"{when}: {tree_height()} px of the tree are visible")
    check(len(fold_buttons()) == 1 and not fold_buttons()[0].isChecked(), f"{when}: buttons {fold_buttons()}")
    check(port().width() == mw().width() == free_width(), f"{when}: {free_width()} of {mw().width()} px are free")
