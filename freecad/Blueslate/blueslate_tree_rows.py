# SPDX-License-Identifier: LGPL-2.1-or-later
"""The rows of the feature tree: how they look, and dragging the rollback bar, a feature or over the eyes."""
import html

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets

from . import blueslate_prefs as prefs
from . import blueslate_reorder
from .blueslate_tree_outline import is_shown

Qt = QtCore.Qt
translate = App.Qt.translate
NAME, KIND, KEY = Qt.UserRole, Qt.UserRole + 1, Qt.UserRole + 2   # object name, row kind, stable id
FAILED = Qt.UserRole + 3                       # the labels of what failed in the rows below
LABEL = Qt.UserRole + 4                        # the object's label, without the marks that the tree adds
AT_ONCE, PIECE, REST = 25, 10, 100             # ms: to check a place during a drag, each time, and after a pause
COLORS = {"Dark": dict(dim="#6b7382", error="#f06460", bar="#3a88ee", card="#272b34", edge="#3f4552",
                       soft="#2a466e"),
          "Light": dict(dim="#8a94a3", error="#d63636", bar="#2678da", card="#fafbfc", edge="#d0d4dc",
                        soft="#d6e6fa")}


def colors():
    return COLORS["Light" if prefs.theme().endswith("Light") else "Dark"]


def below(item):
    """All rows below one, from top to bottom. A QTreeWidgetItemIterator would crash the next clear()."""
    todo = [item.child(i) for i in reversed(range(item.childCount()))]
    while todo:
        row = todo.pop()
        yield row
        todo.extend(row.child(i) for i in reversed(range(row.childCount())))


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
                # only drawn, so that renaming and the filter don't see it
                option.text = translate("Blueslate", "{feature}  (editing)").format(feature=option.text)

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
    unfold = QtCore.Signal()                   # * was pressed, which opens everything below the current row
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
        self.check = None                      # what was found out about the feature so far
        self.asked = self.checking = None      # the place being checked, and the steps that are left
        self.hovered = None                    # (pointer, place) at the last move
        self.rest = QtCore.QTimer(self, singleShot=True)
        self.rest.timeout.connect(self.rested)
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
        if event.key() == Qt.Key_Asterisk:     # Qt would open only the rows that exist
            return self.unfold.emit()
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
            self.reasons, self.check, self.asked, self.checking = {}, None, None, None
            if not self.feature:               # deleted since the press
                self.pressed = None
                return
        place = self.place_for(pos)
        if place and place[1] not in self.reasons:
            if place[1] != self.asked:
                self.asked, self.checking = place[1], self.check_place(place[1])
                self.go_on(AT_ONCE)
            self.rest.start(REST)              # what takes longer waits until the pointer rests
        else:
            self.rest.stop()
        self.show_place(pos, place)

    def show_place(self, pos, place):
        """Draw the line where the feature would go, unless it is known that it can't."""
        self.hovered = pos, place
        reason = self.reasons.get(place[1]) if place else None
        self.target = place if place and not reason else None
        self.viewport().setCursor(Qt.ClosedHandCursor if self.target or not place else Qt.ForbiddenCursor)
        if reason:
            # Qt would take a name such as <b>1</b> for HTML
            text = f'<span style="white-space: pre">{html.escape(reason)}</span>'
            QtWidgets.QToolTip.showText(self.viewport().mapToGlobal(pos), text, self.viewport())
        else:
            QtWidgets.QToolTip.hideText()
        self.viewport().update()

    def rested(self):
        """Go on with the check in short pieces, so that the pointer stays smooth. The drop checks everything again."""
        if not self.feature or not self.checking:
            return
        self.go_on(PIECE)
        if self.checking:
            self.rest.start(0)
        else:
            self.show_place(*self.hovered)

    def go_on(self, ms):
        """Do a part of the check, for about this long."""
        clock = QtCore.QElapsedTimer()
        clock.start()
        while self.checking and not clock.hasExpired(ms):
            if next(self.checking, "done") == "done":
                self.checking = None

    def check_place(self, after):
        """Find out in steps why the feature can't go there, and put it into `reasons`. None means that it can."""
        feature, reason = self.find(self.feature.data(0, NAME)), None
        if not feature:
            reason = translate("Blueslate", "The feature is gone.")
        elif any(r.isHidden() for r in below(self.invisibleRootItem())):
            # the line would skip the features that it hides
            reason = translate("Blueslate", "Clear the filter first.")
        else:
            try:
                self.check = self.check or blueslate_reorder.Check(feature)
                yield from self.check.steps(self.find(after) if after else None)
                reason = blueslate_reorder.blocked()
            except blueslate_reorder.Refused as e:
                reason = str(e)
            except Exception as e:             # not sure that it is safe
                App.Console.PrintWarning(f"Blueslate: can't check a move of {self.feature.text(0)}: {e}\n")
                reason = translate("Blueslate", "Blueslate can't tell whether this is safe.")
        self.reasons[after] = reason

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
        self.rest.stop()
        self.feature = self.pressed = self.check = self.checking = None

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
