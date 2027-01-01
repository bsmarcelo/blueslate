# SPDX-License-Identifier: LGPL-2.1-or-later
"""Feature tree for FreeCAD: one document, features in build order, sketches inside the feature
that uses them, and a rollback bar. It sits in the Model panel in place of FreeCAD's own tree,
which is only hidden and comes back with one click.
"""
import contextlib
import html

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets

import blueslate_reorder

Qt = QtCore.Qt
PARAM = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Blueslate")
NAME, KIND, KEY = Qt.UserRole, Qt.UserRole + 1, Qt.UserRole + 2   # object name, row kind, stable id
FAILED = Qt.UserRole + 3                       # the labels of what failed in the rows below
LABEL = Qt.UserRole + 4                        # the object's label, without the marks that the tree adds
PLANES = (("XZ_Plane", "Front Plane"), ("XY_Plane", "Top Plane"), ("YZ_Plane", "Right Plane"), ("Origin", "Origin"))
WATCHED = {"Label", "Group", "Tip", "Visibility", "Suppressed", "Profile", "ShapeMaterial", "Sections",
           "Spine", "Transformations", "FullyConstrained", "LinkedObject", "Base", "Tool", "Objects", "Shapes"}
COLORS = {"Dark": dict(dim="#6b7382", error="#f06460", bar="#3a88ee", card="#272b34", edge="#3f4552",
                       soft="#2a466e"),
          "Light": dict(dim="#8a94a3", error="#d63636", bar="#2678da", card="#fafbfc", edge="#d0d4dc",
                        soft="#d6e6fa")}


def find_icon(*names):
    """The first of these that exists. Asking for a missing icon logs a warning, so look first."""
    for n in names:
        for ext in (".svg", ".png", ""):
            if QtCore.QFile.exists("icons:" + n + ext):
                return Gui.getIcon(n)
    return QtGui.QIcon()


def origin_of(obj):
    return next((p for p in obj.InList if is_a(p, "App::Origin")), None)


def is_shown(obj):
    """Planes only show when the origin that holds them does."""
    origin = origin_of(obj) if is_a(obj, "App::DatumElement") else None
    return obj.Visibility and (origin is None or origin.Visibility)


def is_a(obj, kind):
    try:
        return obj.isDerivedFrom(kind)
    except Exception:
        return False


def is_solid_step(obj):
    """A feature that can be a body's tip."""
    return is_a(obj, "PartDesign::Feature") and not is_a(obj, "PartDesign::SubShapeBinder")


def claimed(obj):
    try:
        return [o for o in obj.ViewObject.claimChildren() if o]
    except Exception:
        return []


def top_objects(doc):
    """What no other object holds as a child, as in FreeCAD's tree. `RootObjects` also leaves out what is only used."""
    held = {c.Name for o in doc.Objects for c in claimed(o) if c.Document is doc and c is not o}
    return [o for o in doc.Objects if o.Name not in held]


def colors():
    theme = App.ParamGet("User parameter:BaseApp/Preferences/MainWindow").GetString("Theme", "")
    return COLORS["Light" if theme.endswith("Light") else "Dark"]


def below(item):
    """All rows below one, from top to bottom. A QTreeWidgetItemIterator would crash the next clear()."""
    for i in range(item.childCount()):
        yield item.child(i)
        yield from below(item.child(i))


def split_at_tip(body):
    """The body's rows in order, and how many of them come before the rollback bar."""
    items = [o for o in body.Group if o]
    solids = [i for i, o in enumerate(items) if is_solid_step(o)]
    if not solids:
        return items, len(items)
    tip = items.index(body.Tip) if body.Tip in items else -1
    later = [i for i in solids if i > tip]
    return items, (later[0] if later else len(items))


@contextlib.contextmanager
def undo_step(doc, name):
    """Everything inside is one step for undo. An error takes back what was done so far."""
    doc.openTransaction(name)
    try:
        yield
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()


def roll_to(body, tip):
    """Make `tip` the last active feature. None rolls back to before the first one."""
    if body.Tip == tip:
        return
    with undo_step(body.Document, "Roll back"):
        for o in body.Group:
            if is_solid_step(o) and o is not tip and o.ViewObject.Visibility:
                o.ViewObject.Visibility = False
        body.Tip = tip
        if tip:
            tip.ViewObject.Visibility = True
        body.Document.recompute()


class RowDelegate(QtWidgets.QStyledItemDelegate):
    """Draws the rollback bar, marks the selected rows, the one being edited and folded ones with a failure inside, and
    keeps rows at an even height."""

    def edited(self, index):
        name = self.parent().editing
        return bool(name) and index.siblingAtColumn(0).data(NAME) == name \
            and index.siblingAtColumn(0).data(KIND) in ("step", "object")

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if index.column() == 0 and index.data(FAILED) and not self.parent().isExpanded(index):
            option.text = "⚠ " + option.text.removeprefix("⚠ ")
            option.palette.setColor(QtGui.QPalette.Text, QtGui.QColor(colors()["error"]))
        if self.edited(index):
            option.state &= ~(QtWidgets.QStyle.State_MouseOver | QtWidgets.QStyle.State_Selected)   # it has its own
            if index.column() == 0:
                option.text += "  (editing)"   # only drawn, so that renaming and the filter don't see it

    def setEditorData(self, editor, index):
        """Edit the label alone. In the text, nobody could tell a mark of the tree from the same signs in a label."""
        super().setEditorData(editor, index)
        editor.setText(index.data(LABEL))

    def paint(self, painter, option, index):
        view = self.parent()
        if index.data(KIND) != "bar":
            first, edited = index.column() == 0, self.edited(index)
            strip = QtCore.QRectF(1, option.rect.top() + 1, view.viewport().width() - 2, option.rect.height() - 2)
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            if first and edited:
                painter.setBrush(QtGui.QColor(colors()["soft"]))
                painter.drawRoundedRect(strip, 4, 4)
            super().paint(painter, option, index)
            if first and (edited or option.state & QtWidgets.QStyle.State_Selected):
                strip.setWidth(3)
                painter.setPen(Qt.NoPen)
                painter.setBrush(QtGui.QColor(colors()["bar"]))
                painter.drawRoundedRect(strip, 1.5, 1.5)
            return
        y = option.rect.center().y()
        painter.fillRect(QtCore.QRect(6, y - 1, view.viewport().width() - 12, 3), QtGui.QColor(colors()["bar"]))

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        size.setHeight(9 if index.data(KIND) == "bar" else 23)
        return size


class Tree(QtWidgets.QTreeWidget):
    rolled = QtCore.Signal(str, str)           # body name, feature name
    moved = QtCore.Signal(str, str)            # feature name, name of the feature it goes behind
    toggled = QtCore.Signal()                  # Space was pressed
    swept = QtCore.Signal(list, bool)          # names of the rows whose eyes the pointer passed, show or hide

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("FeatureTree")
        self.setColumnCount(2)
        self.setHeaderHidden(True)
        self.header().setStretchLastSection(False)
        self.header().setMinimumSectionSize(20)
        self.header().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.header().setSectionResizeMode(1, QtWidgets.QHeaderView.Fixed)
        self.setColumnWidth(1, 24)
        self.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.setEditTriggers(QtWidgets.QAbstractItemView.EditKeyPressed)
        self.setExpandsOnDoubleClick(False)
        self.setIconSize(QtCore.QSize(16, 16))
        self.setIndentation(16)
        self.setItemDelegate(RowDelegate(self))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.drag = None                       # the bar being dragged
        self.target = None                     # (row it would land under, feature name)
        self.pressed = None                    # (feature name, position) until the drag begins
        self.feature = None                    # the row of the feature being dragged
        self.reasons = {}                      # feature name to go behind -> why not
        self.editing = None                    # name of the object that is open for editing
        self.eyes = None                       # icons for shown and hidden
        self.eye = None                        # (feature name, whether to show it, y) after a press on an eye
        self.passed = []                       # names of the rows passed since then
        self.find = None                       # returns the object with a name, if the tree's document is active

    def dragging(self):
        return bool(self.drag or self.feature or self.eye)

    # dragging the rollback bar, or a feature ----------------------------------
    def mousePressEvent(self, event):
        item = self.itemAt(event.position().toPoint())
        if item and item.data(0, KIND) == "bar" and event.button() == Qt.LeftButton:
            if not Gui.Control.activeDialog():
                self.drag, self.target = item, None
            return
        self.pressed = self.eye = None
        if event.button() == Qt.LeftButton and not event.modifiers() and self.has_eye(item) \
                and self.columnAt(event.position().toPoint().x()) == 1:
            obj = self.find(item.data(0, NAME))
            if obj:
                self.eye, self.passed = (obj.Name, not is_shown(obj), event.position().toPoint().y()), []
        if event.button() == Qt.LeftButton and not event.modifiers() and item and item.data(0, KIND) == "step" \
                and self.columnAt(event.position().toPoint().x()) == 0 and blueslate_reorder.wanted():
            self.pressed = item.data(0, NAME), event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        item = self.itemAt(pos)
        if self.drag:
            self.target = self.landing(item, pos)
            self.viewport().update()
            return
        if self.eye and event.buttons() & Qt.LeftButton:
            return self.sweep(pos)
        if self.pressed and event.buttons() & Qt.LeftButton:
            if self.feature or (pos - self.pressed[1]).manhattanLength() >= QtWidgets.QApplication.startDragDistance():
                self.drag_feature(pos)
            return                             # not a selection of several rows
        self.viewport().setCursor(Qt.SplitVCursor if item and item.data(0, KIND) == "bar" else Qt.ArrowCursor)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.drag:
            body, target = self.drag.data(0, NAME), self.target
            self.drag = self.target = None
            self.viewport().update()
            if target:
                self.rolled.emit(body, target[1])
            return
        if self.feature:
            name, target = self.feature.data(0, NAME), self.target
            self.end_feature_drag()
            if target:                         # not inside the event, because the move recomputes and takes a while
                QtCore.QTimer.singleShot(0, self, lambda: self.moved.emit(name, target[1]))
            return
        eye, passed = self.eye, self.passed
        self.pressed = self.eye = None
        self.passed = []
        if passed:                             # a click without a drag goes on to `clicked`
            self.setState(QtWidgets.QAbstractItemView.NoState)
            return self.swept.emit(passed, eye[1])
        super().mouseReleaseEvent(event)

    def event(self, event):
        if event.type() == QtCore.QEvent.ShortcutOverride and self.is_space(event):
            event.accept()                     # or FreeCAD's Toggle Visibility hides the body around the feature
            return True
        return super().event(event)

    @staticmethod
    def is_space(event):
        return event.key() == Qt.Key_Space and event.modifiers() == Qt.NoModifier

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self.feature:
            return self.end_feature_drag()
        if event.key() == Qt.Key_Escape and self.eye:
            return self.end_sweep()
        if self.is_space(event):
            return self.toggled.emit()
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        self.end_feature_drag()
        self.end_sweep()
        super().focusOutEvent(event)

    # dragging over the eyes -----------------------------------------------------
    @staticmethod
    def has_eye(item):
        return bool(item) and not item.icon(1).isNull()

    def sweep(self, pos):
        """Mark every eye between the last position and this one. The objects change on release, in one undo step."""
        name, show, last = self.eye
        low, high = sorted((last, pos.y()))
        rows = []
        for row in below(self.invisibleRootItem()):
            rect = self.visualItemRect(row)
            if self.has_eye(row) and rect.isValid() and rect.bottom() >= low and rect.top() <= high:
                rows.append(row)
        if not self.passed and all(row.data(0, NAME) == name for row in rows):
            return                             # still on the first eye
        for row in rows if pos.y() >= last else reversed(rows):
            row.setIcon(1, self.eyes[0 if show else 1])
            if row.data(0, NAME) not in self.passed:
                self.passed.append(row.data(0, NAME))
        self.eye = name, show, pos.y()

    def end_sweep(self):
        passed, self.eye, self.passed = self.passed, None, []
        if passed:
            self.swept.emit([], False)         # draws the eyes as they were

    def drag_feature(self, pos):
        """Show where the feature would go, or why it can't."""
        if not self.feature:
            self.feature = next((r for r in below(self.invisibleRootItem()) if r.data(0, KIND) == "step"
                                 and r.data(0, NAME) == self.pressed[0]), None)
            self.reasons = {}
            if not self.feature:               # deleted since the press
                self.pressed = None
                return
        place = self.place_for(pos)
        reason = None
        if place:
            if place[1] not in self.reasons:
                self.reasons[place[1]] = self.why_not(place[1])
            reason = self.reasons[place[1]]
        self.target = place if place and not reason else None
        self.viewport().setCursor(Qt.ClosedHandCursor if self.target or not place else Qt.ForbiddenCursor)
        if reason:
            # Qt would take a name such as <b>1</b> for HTML
            text = f'<span style="white-space: pre">{html.escape(reason)}</span>'
            QtWidgets.QToolTip.showText(self.viewport().mapToGlobal(pos), text, self.viewport())
        else:
            QtWidgets.QToolTip.hideText()
        self.viewport().update()

    def why_not(self, after):
        feature = self.find(self.feature.data(0, NAME))
        if not feature:
            return "The feature is gone."
        if any(r.isHidden() for r in below(self.invisibleRootItem())):
            return "Clear the filter first."   # the line would skip the features that it hides
        try:
            return blueslate_reorder.refusal(feature, self.find(after) if after else None)
        except Exception as e:                 # not sure that it is safe
            App.Console.PrintWarning(f"Blueslate: can't check a move of {feature.Label}: {e}\n")
            return "Blueslate can't tell whether this is safe."

    def place_for(self, pos):
        """(row to draw the line under, name of the feature to go behind), or None if that changes nothing."""
        parent = self.feature.parent()
        steps = [parent.child(i) for i in range(parent.childCount()) if parent.child(i).data(0, KIND) == "step"]
        item = self.itemAt(pos)
        inside = item
        while item and item.parent() is not parent:
            item = item.parent()
        if not item and pos.y() < self.visualItemRect(steps[0]).top():
            return None                        # above this body
        if not item:
            gap = parent.childCount()
        else:
            upper = item is inside and pos.y() < self.visualItemRect(item).center().y()
            gap = parent.indexOfChild(item) + (0 if upper else 1)
        above = [s for s in steps if parent.indexOfChild(s) < gap]
        here = steps.index(self.feature)
        if len(above) in (here, here + 1):
            return None                        # where it is now
        if above:
            return above[-1], above[-1].data(0, NAME)
        return parent.child(max(parent.indexOfChild(steps[0]) - 1, 0)), ""

    def end_feature_drag(self):
        if self.feature:
            QtWidgets.QToolTip.hideText()
            self.viewport().setCursor(Qt.ArrowCursor)
            self.viewport().update()
            self.target = None
        self.feature = self.pressed = None

    def landing(self, item, pos):
        """Where the bar would go: just below the last solid feature at or above the pointer."""
        parent = self.drag.parent()
        if not item and self.viewport().rect().contains(pos):
            item = parent.child(parent.childCount() - 1)      # the empty space below the tree is the end
        while item and item.parent() is not parent:
            item = item.parent()
        if not item:
            return None
        for i in range(parent.indexOfChild(item), -1, -1):
            row = parent.child(i)
            if row.data(0, KIND) == "step":
                return row, row.data(0, NAME)
        rows = (parent.child(i) for i in range(parent.childCount()))
        first = next((row for row in rows if row.data(0, KIND) == "step"), None)
        return (parent.child(max(parent.indexOfChild(first) - 1, 0)), "") if first else None

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.dragging() and self.target:
            row = self.target[0]
            while row.isExpanded() and row.childCount():
                row = row.child(row.childCount() - 1)
            y = self.visualItemRect(row).bottom()
            p = QtGui.QPainter(self.viewport())
            p.setPen(QtGui.QPen(QtGui.QColor(colors()["bar"]), 2, Qt.DashLine))
            p.drawLine(6, y, self.viewport().width() - 6, y)
            p.end()


class Card(QtWidgets.QWidget):
    """What the tree lies on. FreeCAD's stylesheet makes floating panels see-through, so this paints itself."""
    floating = False

    def paintEvent(self, event):
        c = colors()
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        if self.floating:
            p.setPen(QtGui.QPen(QtGui.QColor(c["edge"]), 1))
            p.setBrush(QtGui.QColor(c["card"]))
            p.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        else:
            p.fillRect(self.rect(), QtGui.QColor(c["card"]))


class Search(QtWidgets.QLineEdit):
    left = QtCore.Signal()

    def event(self, event):
        """Escape belongs to the field. It closes on release: a held key would go on to cancel the sketch."""
        kinds = QtCore.QEvent.ShortcutOverride, QtCore.QEvent.KeyPress, QtCore.QEvent.KeyRelease
        if event.type() in kinds and event.key() == Qt.Key_Escape:
            event.accept()
            if event.type() == QtCore.QEvent.KeyRelease and not event.isAutoRepeat():
                self.left.emit()
            return True
        return super().event(event)


class FeatureTree(QtWidgets.QWidget):
    def __init__(self, native):
        super().__init__()
        self.native = native
        self.setObjectName("FeatureTreePanel")
        self.outside = QtWidgets.QVBoxLayout(self)
        self.outside.setSpacing(0)
        self.masked = None                     # the floating panel with a hole in it
        self.card = Card(self)
        self.outside.addWidget(self.card)
        col = QtWidgets.QVBoxLayout(self.card)
        col.setContentsMargins(6, 4, 6, 6)
        col.setSpacing(4)
        self.filter = Search(self)
        self.filter.setPlaceholderText("Filter")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self.apply_filter)
        self.filter.hide()
        self.filter.left.connect(lambda: self.search.setChecked(False))
        self.tree = Tree(self)
        self.tree.setStyleSheet("QTreeWidget { border: none; }")   # FreeCAD draws a frame around a floating one
        self.tabs = QtWidgets.QTabBar(self)
        self.tabs.setObjectName("FeatureTreeTabs")
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.addTab("Features")
        self.tabs.addTab("Properties")
        self.tabs.setElideMode(Qt.ElideRight)
        self.tabs.setUsesScrollButtons(False)
        self.tabs.hide()
        self.pages = QtWidgets.QStackedWidget(self)
        self.title = QtWidgets.QLabel("Features", self)
        self.title.setObjectName("FeatureTreeTitle")
        self.search = self.header_button("Search", "Find a feature by its name", checkable=True)
        self.search.toggled.connect(self.show_filter)
        self.more = self.header_button("More", "More")
        self.more.clicked.connect(self.more_menu)
        self.arrow = self.header_button("Arrow", "Collapse", checkable=True)
        self.arrow.toggled.connect(self.fold)
        self.count = QtWidgets.QLabel(self)
        self.count.setObjectName("FeatureTreeCount")
        self.count.hide()
        self.header = QtWidgets.QWidget(self)
        header = QtWidgets.QHBoxLayout(self.header)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(0)
        header.addWidget(self.tabs)
        header.addWidget(self.title)
        header.addWidget(self.filter, 1000)
        header.addWidget(self.count)
        header.addStretch(1)
        for b in (self.search, self.more, self.arrow):
            header.addWidget(b)
        first = QtWidgets.QWidget(self)
        rows = QtWidgets.QVBoxLayout(first)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(4)
        rows.addWidget(self.tree)
        self.pages.addWidget(first)
        self.tabs.currentChanged.connect(self.turn_page)
        self.properties = None                 # (widget, its former parent, its former place)
        col.addWidget(self.header)
        col.addWidget(self.pages)
        self.eyes = self.tree.eyes = Gui.getIcon("TreeItemVisible"), Gui.getIcon("TreeItemInvisible")
        self.folder = find_icon("folder", "Group")
        self.closed_docs = {}                  # document name -> {row key: expanded}
        self.shown = set()                     # the selected features that the tree has unfolded for
        self.doc_name = None
        self.busy = False
        self.moving = False                    # a feature is being moved
        self.rebuild_timer = self.once(60, self.rebuild)
        self.select_timer = self.once(30, self.selection_from_freecad)
        self.edit_timer = self.once(30, self.mark_edited)
        t = self.tree
        t.find = self.find
        t.itemSelectionChanged.connect(self.selection_to_freecad)
        t.itemDoubleClicked.connect(self.edit)
        t.itemClicked.connect(self.clicked)
        t.itemChanged.connect(self.renamed)
        t.itemExpanded.connect(self.remember)
        t.itemCollapsed.connect(self.remember)
        t.customContextMenuRequested.connect(self.menu)
        t.rolled.connect(lambda body, name: self.roll(body, name))
        t.moved.connect(self.move)
        t.toggled.connect(self.toggle_selected)
        t.swept.connect(self.show_swept)

    # the header ---------------------------------------------------------------
    def header_button(self, name, tip, checkable=False):
        b = QtWidgets.QToolButton(self)
        b.setObjectName("FeatureTree" + name)
        b.setToolTip(tip)
        b.setCheckable(checkable)
        b.setAutoRaise(True)
        b.setFocusPolicy(Qt.NoFocus)
        b.setFixedSize(24, 24)
        return b

    def show_filter(self, on):
        if on:
            self.arrow.setChecked(False)
            self.tabs.setCurrentIndex(0)
        self.filter.setVisible(on)
        self.fit_header()
        if on:
            self.filter.setFocus()
        else:
            self.filter.clear()
            self.tree.setFocus()

    def turn_page(self, index):
        self.arrow.setChecked(False)
        self.pages.setCurrentIndex(index)
        self.fit_header()                      # the current tab is bold, so the names need another width

    def fold(self, on):
        """Leave only the header."""
        self.pages.setVisible(not on)
        self.outside.setAlignment(self.card, Qt.AlignTop if on else Qt.Alignment())
        self.arrow.setToolTip("Expand" if on else "Collapse")
        self.outside.activate()
        self.let_through()
        area = Gui.getMainWindow().centralWidget()
        page = area.activeSubWindow() if on and self.card.floating and hasattr(area, "activeSubWindow") else None
        if page and page.widget():
            page.widget().setFocus()           # FreeCAD passes clicks beside the header on only without the focus

    def fit_header(self):
        """The search field takes the place of the names.

        In a narrow panel the names matter more: search and the arrow move into the More menu.
        """
        searching = self.search.isChecked()
        names = self.tabs if self.properties else self.title
        self.tabs.setVisible(names is self.tabs and not searching)
        self.title.setVisible(names is self.title and not searching)
        self.count.setVisible(searching and bool(self.filter.text()))
        # the tree stays in its place when the field replaces the names
        self.header.setFixedHeight(max(26, self.tabs.sizeHint().height(), self.filter.sizeHint().height()))
        room = self.card.width() - 12 - names.sizeHint().width()
        for b in (self.search, self.arrow):
            b.setVisible(room >= 72)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.outside.activate()
        self.fit_header()
        self.let_through()

    def more_menu(self):
        m = QtWidgets.QMenu(self)
        if self.search.isHidden():
            m.addAction("Close Search" if self.search.isChecked() else "Search", self.search.toggle)
            m.addAction("Expand Panel" if self.arrow.isChecked() else "Collapse Panel", self.arrow.toggle)
            m.addSeparator()
        m.addAction("Expand All", self.tree.expandAll)
        m.addAction("Collapse All", self.tree.collapseAll)
        m.addSeparator()
        a = m.addAction("FreeCAD's Own Tree", lambda: set_wanted(False))
        a.setToolTip("View > Blueslate > Feature Tree brings this one back")
        m.addAction("Settings…", lambda: Gui.runCommand("Blueslate_Settings"))
        m.popup(self.more.mapToGlobal(QtCore.QPoint(0, self.more.height())))
        m.aboutToHide.connect(lambda: QtCore.QTimer.singleShot(0, m.deleteLater))

    def let_through(self):
        """Cut the empty space below a folded card out of the floating panel.

        FreeCAD makes a panel solid when the pointer rests on it, and clicks there would never reach the model.
        """
        try:
            if self.masked:
                self.masked.clearMask()
            self.masked = None
            overlay = self.overlay()
            if overlay and self.isVisible() and self.arrow.isChecked():
                space = self.outside.contentsMargins()
                empty = self.rect().adjusted(0, space.top() + self.card.sizeHint().height() + space.bottom(), 0, 0)
                empty.moveTopLeft(self.mapTo(overlay, empty.topLeft()))
                overlay.setMask(QtGui.QRegion(-9999, -9999, 30000, 30000) - QtGui.QRegion(empty))
                self.masked = overlay
        except RuntimeError:                   # Qt has deleted one of them
            self.masked = None

    def overlay(self):
        """The floating panel this is in, or None."""
        w = self.parentWidget()
        while w and w.metaObject().className() != "Gui::OverlayTabWidget":
            w = w.parentWidget()
        return w

    def hideEvent(self, event):
        super().hideEvent(event)
        self.let_through()

    def showEvent(self, event):
        """A card with space around it while the panel floats. A docked one fills its place."""
        floating = bool(self.overlay())
        space = 8 if floating else 0
        self.outside.setContentsMargins(space, space, space, space)
        self.card.floating = floating
        super().showEvent(event)
        QtCore.QTimer.singleShot(0, self.let_through)

    # properties as a tab ----------------------------------------------------
    def take_properties(self):
        w = next((w for w in Gui.getMainWindow().findChildren(QtWidgets.QWidget)
                  if w.metaObject().className() == "Gui::PropertyView"), None)
        if self.properties or not w:
            return
        host = w.parentWidget()
        in_splitter = isinstance(host, QtWidgets.QSplitter)
        self.properties = (w, host, host.indexOf(w) if in_splitter else None, host.sizes() if in_splitter else None)
        # a page of its own: FreeCAD shows this widget again when a tool closes, even on the other tab
        self.page = QtWidgets.QWidget(self)
        inside = QtWidgets.QVBoxLayout(self.page)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.addWidget(w)
        self.pages.addWidget(self.page)
        w.show()
        self.fit_header()

    def return_properties(self):
        if not self.properties:
            return
        w, host, index, sizes = self.properties
        self.properties = None
        self.tabs.setCurrentIndex(0)
        self.fit_header()
        if index is None:
            host.layout().addWidget(w, 0, 0)
        else:
            host.insertWidget(index, w)
            host.setSizes(sizes)
        w.show()
        self.pages.removeWidget(self.page)
        self.page.deleteLater()

    def once(self, ms, slot):
        t = QtCore.QTimer(self, singleShot=True, interval=ms)
        t.timeout.connect(slot)
        return t

    # building ---------------------------------------------------------------
    def schedule(self):
        self.rebuild_timer.start()

    def doc(self):
        """The document that the rows are from, or None once another one is active. Its objects can have the same names,
        and the old rows stay until the next rebuild."""
        doc = App.ActiveDocument
        if (doc.Name if doc else None) != self.doc_name:
            self.schedule()
            return None
        return doc

    def rebuild(self):
        if self.tree.dragging() or self.tree.state() == QtWidgets.QAbstractItemView.EditingState:
            return self.schedule()
        doc = App.ActiveDocument
        # FreeCAD handles events during a recompute, so this can come in the middle of a change
        if self.moving or doc and doc.Recomputing:
            return self.schedule()
        scroll = self.tree.verticalScrollBar().value() if doc and doc.Name == self.doc_name else 0
        self.busy = True
        self.tree.setUpdatesEnabled(False)
        try:
            self.tree.clear()
            self.doc_name = doc.Name if doc else None
            if doc:
                self.fill(doc)
                self.tell_failures()
        finally:
            self.busy = False
            self.tree.setUpdatesEnabled(True)
        self.apply_filter()
        self.mark_edited()
        self.tree.verticalScrollBar().setValue(scroll)
        self.selection_from_freecad()

    def tell_failures(self):
        """Name in the tooltip of every row what failed below it."""
        for item in self.items():
            labels = item.data(0, FAILED)
            if labels:
                more = f" and {len(labels) - 5} more" if len(labels) > 5 else ""
                text = "Failed inside: " + html.escape(", ".join(labels[:5])) + more
                item.setToolTip(0, "<br>".join(filter(None, (item.toolTip(0), text))))

    def row(self, parent, text, icon, name="", kind="", key="", expanded=False, dim=False):
        item = QtWidgets.QTreeWidgetItem(parent, [text])
        item.setData(0, NAME, name)
        item.setData(0, KIND, kind)
        key = f"{parent.data(0, KEY) if isinstance(parent, QtWidgets.QTreeWidgetItem) else ''}/{key or name or text}"
        item.setData(0, KEY, key)
        if icon:
            item.setIcon(0, QtGui.QIcon(icon.pixmap(16, 16, QtGui.QIcon.Disabled)) if dim else icon)
        if dim:
            item.setForeground(0, QtGui.QColor(colors()["dim"]))
        item.setExpanded(self.closed_docs.get(self.doc_name, {}).get(key, expanded))
        return item

    def object_row(self, parent, obj, kind="object", dim=False, expanded=False, text=None):
        label = text or obj.Label
        loose = text is None and is_a(obj, "Sketcher::SketchObject") and obj.GeometryCount and not obj.FullyConstrained
        if loose:
            label = "(-) " + label             # under-constrained, as SolidWorks marks it
        suppressed = bool(getattr(obj, "Suppressed", False))
        item = self.row(parent, label, obj.ViewObject.Icon if obj.ViewObject else None, obj.Name, kind,
                        expanded=expanded, dim=dim or suppressed)
        item.setData(0, LABEL, obj.Label)
        tip = [f"<b>{html.escape(obj.Label)}</b> ({obj.Name})"]
        if loose:
            tip.append("Not fully constrained")
        if suppressed:
            tip.append("Suppressed")
        if dim:
            tip.append("Rolled back")
        if "Invalid" in obj.State or "Error" in obj.State:
            item.setForeground(0, QtGui.QColor(colors()["error"]))
            item.setText(0, "⚠ " + label)
            tip.append(html.escape(obj.getStatusString()))
            above = item.parent()
            while above:
                labels = above.data(0, FAILED) or []
                if obj.Label not in labels:
                    above.setData(0, FAILED, [*labels, obj.Label])
                above = above.parent()
        item.setToolTip(0, "<br>".join(tip))
        if text is None:
            item.setFlags(item.flags() | Qt.ItemIsEditable)
        if hasattr(obj, "Visibility"):
            item.setIcon(1, self.eyes[0] if is_shown(obj) else self.eyes[1])
        return item

    def fill(self, doc):
        root = self.row(self.tree, doc.Label, Gui.getIcon("Document"), kind="doc", key="doc", expanded=True)
        font = root.font(0)
        font.setBold(True)
        root.setFont(0, font)
        tops = top_objects(doc)
        bodies = [o for o in tops if is_a(o, "PartDesign::Body")]
        sheets = [o for o in tops if o.TypeId in ("App::VarSet", "Spreadsheet::Sheet")]
        if sheets:
            folder = self.row(root, "Equations", find_icon("VarSet", "Std_VarSet"), kind="folder", key="equations")
            for o in sheets:
                self.object_row(folder, o)
        if bodies:
            folder = self.row(root, f"Solid Bodies ({len(bodies)})", self.folder, kind="folder", key="bodies")
            for b in bodies:
                self.object_row(folder, b, "body")
        for o in tops:
            if o in sheets:
                continue
            if o in bodies:
                # a document with one body reads as one part, without an extra level
                self.fill_body(root if len(bodies) == 1 else self.object_row(root, o, "body", expanded=True), o)
            else:
                self.fill_object(root, o, {o.Name})

    def fill_body(self, parent, body):
        material = getattr(getattr(body, "ShapeMaterial", None), "Name", "")
        self.row(parent, "Material: " + (material if material and material != "Default" else "not specified"),
                 find_icon("MaterialWorkbench", "Material"), body.Name, "material", key=body.Name + ":material")
        if getattr(body, "Origin", None):
            parts = {getattr(o, "Role", ""): o for o in body.Origin.OriginFeatures}
            for role, text in PLANES:
                if role in parts:
                    self.object_row(parent, parts[role], "plane", text=text)
        items, active = split_at_tip(body)
        nested = {c.Name for o in items for c in claimed(o)}
        placed = False
        for i, o in enumerate(items):
            if i == active:
                self.bar(parent, body)
                placed = True
            if o.Name in nested:
                continue
            self.fill_object(parent, o, {body.Name, o.Name}, "step" if is_solid_step(o) else "object", i >= active)
        if not placed:
            self.bar(parent, body)

    def bar(self, parent, body):
        item = self.row(parent, "", None, body.Name, "bar", key=body.Name + ":bar")
        item.setFlags(Qt.ItemIsEnabled)
        item.setToolTip(0, "Drag to roll the part back or forward")

    def fill_object(self, parent, obj, seen, kind="object", dim=False):
        assembly = is_a(obj, "Assembly::AssemblyObject")
        text = "Mates" if is_a(obj, "Assembly::JointGroup") else None
        item = self.object_row(parent, obj, kind, dim, expanded=assembly or is_a(obj, "App::Part"), text=text)
        if is_a(obj, "PartDesign::Body"):
            item.setData(0, KIND, "body")
            return self.fill_body(item, obj)
        children = [c for c in claimed(obj) if c.Name not in seen and not is_a(c, "App::Origin")]
        if assembly:                           # components first, mates last
            children.sort(key=lambda c: is_a(c, "Assembly::JointGroup"))
        for c in children:
            self.fill_object(item, c, seen | {c.Name}, "object", dim)

    # helpers ----------------------------------------------------------------
    def items(self):
        return below(self.tree.invisibleRootItem())

    def find(self, name):
        doc = self.doc()
        return doc.getObject(name) if doc and name else None

    def object(self, item):
        return self.find(item.data(0, NAME)) if item else None

    def own_object(self, item):
        """The object of a row, also while another document is active."""
        doc = App.listDocuments().get(self.doc_name)
        return doc.getObject(item.data(0, NAME)) if doc else None

    def remember(self, item):
        if not self.busy and not self.filter.text():
            self.closed_docs.setdefault(self.doc_name, {})[item.data(0, KEY)] = item.isExpanded()

    def apply_filter(self, *_):
        text = self.filter.text().strip().lower()
        found = set()                          # a body has two rows

        def visit(item, inherited):
            own = text in item.text(0).lower()
            if own and item.data(0, KIND) not in ("doc", "folder", "bar"):
                found.add((item.data(0, NAME), item.data(0, KIND) == "material"))
            hit = inherited or own
            inherit = hit and item.data(0, KIND) not in ("doc", "body")
            inside = [visit(item.child(i), inherit) for i in range(item.childCount())]
            keep = (hit and item.data(0, KIND) != "bar") or any(inside)
            item.setHidden(bool(text) and not keep)
            if text and any(inside):
                item.setExpanded(True)
            return keep
        for i in range(self.tree.topLevelItemCount()):
            visit(self.tree.topLevelItem(i), False)
        if not text and getattr(self, "filtered", False):
            self.schedule()                    # restores what was expanded before
        self.filtered = bool(text)
        self.count.setText(f"{len(found)}" if self.card.width() < 260 else f"{len(found)} found")
        self.count.setToolTip(f"{len(found)} found")
        self.count.setVisible(self.search.isChecked() and bool(text))
        if text:
            self.arrow.setChecked(False)

    # selection --------------------------------------------------------------
    def selection_to_freecad(self):
        if self.busy:
            return
        doc = self.doc()
        if not doc:
            return
        self.busy = True
        try:
            Gui.Selection.clearSelection()
            for item in self.tree.selectedItems():
                obj = self.object(item)
                if not obj or item.data(0, KIND) in ("bar", "material"):
                    continue
                path = getattr(obj, "Parents", None)
                if path:                       # selects through the containing part or body
                    Gui.Selection.addSelection(doc.Name, path[0][0].Name, path[0][1])
                else:
                    Gui.Selection.addSelection(doc.Name, obj.Name)
        finally:
            self.busy = False

    def selection_from_freecad(self):
        if self.busy or not self.doc():
            return
        chosen = {s.ObjectName for s in Gui.Selection.getSelectionEx()}
        first, found = None, set()
        self.busy = True
        try:
            for item in self.items():
                on = item.data(0, NAME) in chosen and item.data(0, KIND) not in ("bar", "material")
                feature = self.doc_name, item.data(0, NAME)
                if on:
                    found.add(feature)
                if item.isSelected() != on:
                    item.setSelected(on)
                    if on and not first and feature not in self.shown:
                        first = item
            if first:
                self.tree.scrollToItem(first)  # unfolds the rows above it
        finally:
            self.busy = False
        self.shown = found                     # not again after a rebuild: the user may have folded them since
        while first and first.parent():
            first = first.parent()
            self.remember(first)

    # actions ----------------------------------------------------------------
    def clicked(self, item, column):
        obj = self.object(item)
        if column == 1 and obj and not item.icon(1).isNull():
            self.toggle_visibility(obj)

    @staticmethod
    def toggle_visibility(obj):
        show = not is_shown(obj)
        origin = origin_of(obj) if is_a(obj, "App::DatumElement") else None
        if show and origin and not origin.Visibility:
            for o in origin.OriginFeatures:    # show this one, not the whole origin
                o.Visibility = False
            origin.Visibility = True
        obj.Visibility = show

    def set_shown(self, objects, show):
        for obj in objects:
            if is_shown(obj) != show:
                self.toggle_visibility(obj)

    def toggle_selected(self):
        """Hide the selected rows that are shown, and show the others."""
        rows = [r for r in self.tree.selectedItems() if not r.icon(1).isNull()]
        found = {r.data(0, NAME): self.object(r) for r in rows}
        # look at all of them first: showing one feature of a body hides another
        before = [(obj, is_shown(obj)) for obj in found.values() if obj]
        for obj, shown in before:
            self.set_shown([obj], not shown)

    def show_swept(self, names, show):
        """Show or hide all of them as one undo step."""
        doc = self.doc()
        found = [o for o in (doc.getObject(n) for n in names) if o] if doc else []
        self.schedule()                        # also after an error: the sweep has drawn the eyes already
        if found:
            own = not doc.HasPendingTransaction    # an open tool or sketch has its own step
            with undo_step(doc, "Show features" if show else "Hide features") if own else contextlib.nullcontext():
                self.set_shown(found, show)

    def mark_edited(self):
        """Look up what is open for editing. FreeCAD's signal comes before the document knows."""
        try:
            opened = Gui.ActiveDocument.getInEdit() if Gui.ActiveDocument else None
            shown = opened and opened.Object.Document.Name == self.doc_name
            self.tree.editing = opened.Object.Name if shown else None
        except (AttributeError, ReferenceError, RuntimeError):
            self.tree.editing = None
        self.tree.viewport().update()

    def edit(self, item, column=0):
        obj, kind = self.object(item), item.data(0, KIND)
        if column == 1 or not obj or kind == "bar":
            return
        if kind == "material":
            return self.command("Std_SetMaterial", obj)
        if kind != "plane":
            try:
                obj.ViewObject.doubleClicked()
            except Exception:
                Gui.ActiveDocument.setEdit(obj)

    def renamed(self, item, column):
        if self.busy or column:
            return
        obj = self.own_object(item)            # another document may have become active, which closes the field
        if not obj:
            return
        text = item.text(0).strip()            # from the editor, which shows the label without marks
        self.schedule()                        # also after an error: the row shows the new name already
        if text and text != obj.Label:
            with undo_step(obj.Document, "Rename"):
                obj.Label = text

    @staticmethod
    def command(name, *objects):
        if objects:
            Gui.Selection.clearSelection()
            for obj in objects:
                Gui.Selection.addSelection(obj)
        Gui.runCommand(name)

    def chosen(self, item):
        """The objects a menu entry is for: the whole selection, if the row that was clicked is part of it."""
        rows = self.tree.selectedItems() if item.isSelected() else [item]
        found = {r.data(0, NAME): self.object(r) for r in rows if r.data(0, KIND) not in ("bar", "material")}
        return [o for o in found.values() if o]

    def roll(self, body, name):
        if self.doc():
            roll_to(self.find(body), self.find(name) if name else None)

    def move(self, name, after):
        feature = self.find(name)
        if not feature or self.moving:
            return
        self.moving = True
        QtWidgets.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            reason = blueslate_reorder.move(feature, self.find(after) if after else None)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
            self.moving = False
        self.schedule()
        if reason:
            box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Information, "Feature not moved",
                                        f"{feature.Label} stays where it was.\n\n{reason}",
                                        QtWidgets.QMessageBox.Ok, Gui.getMainWindow())
            box.setObjectName("ReorderMessage")
            box.setTextFormat(Qt.PlainText)    # names can look like HTML
            box.setAttribute(Qt.WA_DeleteOnClose)
            box.open()

    def menu(self, pos):
        item = self.tree.itemAt(pos)
        obj = self.object(item)
        if not obj or item.data(0, KIND) == "bar":
            return
        kind = item.data(0, KIND)
        chosen = self.chosen(item)
        m = QtWidgets.QMenu(self)

        def add(text, run):
            return m.addAction(text, lambda: run() if obj.Document is self.doc() else None)
        if kind == "material":
            add("Edit Material", lambda: self.command("Std_SetMaterial", obj))
        else:
            sketch = next((c for c in claimed(obj) if is_a(c, "Sketcher::SketchObject")), None)
            if kind == "plane":
                add("New Sketch", lambda: self.command("PartDesign_NewSketch", obj))
            elif kind == "body":
                add("Activate Body", lambda: self.edit(item))
            else:
                is_sketch = is_a(obj, "Sketcher::SketchObject")
                add("Edit Sketch" if is_sketch else "Edit Feature", lambda: self.edit(item))
            if sketch and kind == "step":
                add("Edit Sketch", lambda: sketch.ViewObject.doubleClicked())
            m.addSeparator()
            add("Hide" if is_shown(obj) else "Show", lambda: self.set_shown(chosen, not is_shown(obj)))
            if hasattr(obj, "Suppressed") and kind == "step":
                add("Unsuppress" if obj.Suppressed else "Suppress",
                    lambda: self.suppress(chosen, not obj.Suppressed))
            if kind == "step":
                body = next((b for b in obj.InList if is_a(b, "PartDesign::Body") and obj in b.Group), None)
                if body:
                    busy = bool(Gui.Control.activeDialog())
                    steps = [o for o in body.Group if is_solid_step(o)]
                    m.addSeparator()
                    a = add("Roll to Here", lambda: roll_to(body, obj))
                    a.setEnabled(body.Tip != obj and not busy)
                    a = add("Roll to End", lambda: roll_to(body, steps[-1]))
                    a.setEnabled(body.Tip != steps[-1] and not busy)
            m.addSeparator()
            add("Zoom to Selection", lambda: Gui.runCommand("Std_ViewFitSelection"))
            add("Normal To", lambda: Gui.runCommand("Std_AlignToSelection"))
            if kind != "plane":
                add("Appearance", lambda: self.command("Std_SetAppearance", *chosen))
                m.addSeparator()
                if item.flags() & Qt.ItemIsEditable:
                    add("Rename", lambda: self.tree.editItem(item, 0))
                add("Delete", lambda: Gui.runCommand("Std_Delete"))
        m.popup(self.tree.viewport().mapToGlobal(pos))
        m.aboutToHide.connect(lambda: QtCore.QTimer.singleShot(0, m.deleteLater))
        self.open_menu = m

    @staticmethod
    def suppress(objects, on):
        doc = objects[0].Document
        with undo_step(doc, "Suppress"):
            for obj in objects:
                if is_solid_step(obj) and hasattr(obj, "Suppressed"):
                    obj.Suppressed = on
            doc.recompute()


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
        if prop in WATCHED:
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
    theme = App.ParamGet("User parameter:BaseApp/Preferences/MainWindow").GetString("Theme", "")
    on = theme.startswith("Blueslate ") and PARAM.GetBool("FeatureTree", True)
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
        rearrange()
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
        rearrange()
    elif _panel:
        _panel.schedule()                      # the theme's colours may have changed


def forget():
    global _panel, _watcher, _edit_watcher
    if _watcher:
        App.removeDocumentObserver(_watcher)
        Gui.Selection.removeObserver(_watcher)
        Gui.removeDocumentObserver(_edit_watcher)
    _panel = _watcher = _edit_watcher = None


def rearrange():
    import blueslate_panels
    if blueslate_panels._panels:
        blueslate_panels._panels.reset()


def set_wanted(on):
    PARAM.SetBool("FeatureTree", bool(on))
    try:
        for a in Gui.Command.get("Blueslate_ToggleFeatureTree").getAction():
            a.setChecked(bool(on))
    except Exception:
        pass
    changed()


def changed():
    """The setting was changed."""
    QtCore.QTimer.singleShot(0, update)


class ToggleFeatureTree:
    def GetResources(self):
        return {"MenuText": "Feature Tree", "ToolTip": "Shows the Blueslate feature tree instead of FreeCAD's own",
                "Checkable": PARAM.GetBool("FeatureTree", True)}

    def IsActive(self):
        return True

    def Activated(self, state=0):
        set_wanted(state)


def register():
    Gui.addCommand("Blueslate_ToggleFeatureTree", ToggleFeatureTree())
    QtCore.QTimer.singleShot(0, update)
