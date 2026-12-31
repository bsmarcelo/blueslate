# SPDX-License-Identifier: LGPL-2.1-or-later
"""The ribbon has a row of its own after a toolbar was moved, also after a restart and with another workbench."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403

KEPT = {"DraftWorkbench": "Draft tray", "SpreadsheetWorkbench": "Spreadsheet"}    # can't be mirrored in the ribbon


def toolbar(name):
    return mw().findChild(QtWidgets.QToolBar, name)


def beside():
    """The toolbars that take room in the ribbon's row."""
    row = ribbon().geometry()
    return [t.objectName() for t in mw().findChildren(QtWidgets.QToolBar, options=Qt.FindDirectChildrenOnly)
            if t is not ribbon() and t.isVisible() and t.height() and t.width()
            and t.geometry().top() <= row.bottom() and t.geometry().bottom() >= row.top()
            and mw().toolBarArea(t) == Qt.TopToolBarArea]


class Drawn(QtCore.QObject):
    """Notes every toolbar that is drawn in the ribbon's row."""

    def __init__(self):
        super().__init__(mw())
        self.names = set()
        QtWidgets.QApplication.instance().installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Paint and isinstance(obj, QtWidgets.QToolBar) and obj.parent() is mw():
            self.names.update(beside())
        return False


def drag_to_left_edge(tb):
    """Move a toolbar by its handle, as a user does."""
    grip, target = QtCore.QPoint(4, tb.height() // 2), mw().mapToGlobal(QtCore.QPoint(3, mw().height() // 2))
    start = tb.mapToGlobal(grip)
    QtGui.QCursor.setPos(start)
    QTest.mousePress(tb, Qt.LeftButton, Qt.NoModifier, grip)
    for step in range(1, 17):
        point = start + (target - start) * step / 16
        QtGui.QCursor.setPos(point)
        QTest.mouseMove(tb, tb.mapFromGlobal(point))
        wait(30)
    wait(300)
    QTest.mouseRelease(tb, Qt.LeftButton, Qt.NoModifier, tb.mapFromGlobal(target))
    wait(700)


def check_rows(when):
    drawn = Drawn()
    try:
        for name in (*KEPT, "PartDesignWorkbench", *KEPT):    # FreeCAD arranges the toolbars again in Part Design
            workbench(name)
            wait(1000)
            if name in KEPT:
                tb = toolbar(KEPT[name])
                check(tb and tb.isVisible() and tb.height(), f"{when}: {KEPT[name]} is not shown")
                shot(f"{when} {name}")
                check(tb.y() > ribbon().geometry().bottom(), f"{when}: {KEPT[name]} is not below the ribbon")
            check(not beside(), f"{when}, {name}: beside the ribbon are {beside()}")
            check(ribbon().width() > mw().width() - 60, f"{when}, {name}: the ribbon is {ribbon().width()} px wide")
        check(not drawn.names, f"{when}: drawn beside the ribbon for a moment: {sorted(drawn.names)}")
    finally:
        QtWidgets.QApplication.instance().removeEventFilter(drawn)
    workbench("PartDesignWorkbench")
    wait(500)


def main():
    doc = new_part()
    if PHASE == 1:
        trigger("Blueslate_ToggleRibbon")
        wait(800)
        drag_to_left_edge(toolbar("Structure"))
        check(mw().toolBarArea(toolbar("Structure")) == Qt.LeftToolBarArea, "The toolbar didn't move to the left edge")
        trigger("Blueslate_ToggleRibbon")
        wait(800)
    else:
        check(mw().toolBarArea(toolbar("Structure")) == Qt.LeftToolBarArea, "The moved toolbar is not at its place")
    check_rows(f"Session {PHASE}")
    if PHASE == 3:
        trigger("Blueslate_ToggleRibbon")
        wait(800)
        check(mw().toolBarArea(toolbar("Structure")) == Qt.LeftToolBarArea, "Without the ribbon the toolbar moved")
        check(toolbar("File").height() > 0 and toolbar("Structure").height() > 0, "The toolbars are not back")
        return
    App.closeDocument(doc.Name)
    wait(300)
    mw().close()                               # stores the layout


run(main)
