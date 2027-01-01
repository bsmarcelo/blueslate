# SPDX-License-Identifier: LGPL-2.1-or-later
"""The ribbon in a low window: one row, then only its tabs, which open the groups over the view."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403
from checks import bar, box, check_no_overflow, open_box, pick, choose_compact, press, tab_bar  # noqa: E402


def drop():
    return mw().findChild(QtWidgets.QFrame, "RibbonDrop")


def row():
    return mw().findChild(QtWidgets.QWidget, "RibbonGroups")


def form():
    """What is on the screen: 0 the full ribbon, 1 one row, 2 only the tabs."""
    if not ribbon().isAncestorOf(row()):
        return 2
    labels = [w for w in row().findChildren(QtWidgets.QLabel, "RibbonGroupLabel") if w.isVisible()]
    return 0 if labels else 1


def height(h, w=1280):
    mw().setGeometry(0, 0, w, h)
    wait(450)
    check(mw().height() == h, f"The window is {mw().height()} px high, not {h}")


def names(actions):
    for a in actions:
        if a.menu():
            yield from names(a.menu().actions())
        elif not a.isSeparator():
            yield a.text().replace("&", "")


def reachable():
    found = set()
    for b in row().findChildren(QtWidgets.QToolButton):
        if b.isVisible() and b.menu():
            b.menu().aboutToShow.emit()
            found |= set(names(b.menu().actions()))
        elif b.isVisible():
            found.add(b.action.text().replace("&", ""))
    return found


def click_tab(name):
    bar = tab_bar()
    index = next(i for i in range(bar.count()) if bar.tabData(i) == name + "Workbench")
    click(bar, bar.tabRect(index).center())
    wait(200)


def open_groups(name="PartDesign"):
    click_tab(name)
    wait_until(lambda: drop().isVisible(), f"the groups of {name}")
    wait(200)
    check(drop().geometry().top() >= ribbon().geometry().bottom(), "The groups cover the tabs")
    check(drop().width() == mw().width(), "The groups are not as wide as the window")


def button(command):
    wanted = Gui.Command.get(command).getAction()[0]
    return next(b for b in row().findChildren(QtWidgets.QToolButton)
                if b.isVisible() and hasattr(b, "run") and b.action.text() == wanted.text())


def limits():
    for h, wanted in ((900, 0), (600, 0), (599, 1), (639, 1), (640, 0), (580, 1), (460, 1), (459, 2), (499, 2),
                      (500, 1), (459, 2), (640, 0), (440, 2), (639, 1), (900, 0)):
        height(h)
        wait_until(lambda wanted=wanted: form() == wanted, f"form {wanted} at a height of {h}", 3)
        wait(100)
        check(form() == wanted, f"The ribbon changes again at a height of {h}")
    height(900, 1000)
    check(form() == 1, "The width counts no more")
    height(900)
    height(580)
    width = feature_tree().width()
    height(440)
    check(feature_tree().width() == width, "The height changed a panel's width")
    height(900)


class Painted(QtCore.QObject):
    def __init__(self):
        super().__init__(mw())
        self.names = set()
        QtWidgets.QApplication.instance().installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Paint and isinstance(obj, QtWidgets.QToolBar) and obj.parent() is mw() \
                and obj is not ribbon() and obj.width() and obj.height():
            self.names.add(obj.objectName())
        return False


def main():
    arrange_docked()
    doc = new_part()
    painted = Painted()
    limits()
    QtWidgets.QApplication.instance().removeEventFilter(painted)
    check(not painted.names, f"FreeCAD's toolbars were drawn: {sorted(painted.names)}")

    # every command
    for name in ("PartDesign", "Sketcher", "Part", "TechDraw"):
        height(900)
        workbench(name + "Workbench")
        wait(500)
        full = reachable()
        height(440)
        open_groups(name)
        missing = full - reachable()
        check(full and not missing, f"{name}: not reachable at 440 px: {sorted(missing)}")
        click_tab(name)
        check(not drop().isVisible(), "A second click on the tab doesn't close the groups")
    height(580)
    shot("580")
    height(440)
    shot("440-closed")

    # another tab opens its groups, and the view doesn't move
    wait_still()                               # the resize lets the model glide to the middle
    before, size = camera(), port().size()
    open_groups("PartDesign")
    shot("440-open")
    check(Gui.activeWorkbench().name() == "PartDesignWorkbench", "The tab opened another workbench")
    check(port().size() == size, "The groups push the view")
    press(Qt.Key_Escape, times=5)
    check(not drop().isVisible(), "Escape doesn't close the groups")
    check(camera() == before, "The model moved")
    check(not drop().listening, "Something still listens for Escape")

    # a click outside, a drop-down menu, the search
    open_groups()
    click(port(), QtCore.QPoint(port().width() - 60, port().height() - 30))
    check(not drop().isVisible(), "A click in the view doesn't close the groups")
    open_groups()
    menu = next(b for b in row().findChildren(QtWidgets.QToolButton)
                if b.isVisible() and b.menu() and b.popupMode() == QtWidgets.QToolButton.InstantPopup)
    seen = []

    def look():
        popup = QtWidgets.QApplication.activePopupWidget()
        seen.append((bool(popup), drop().isVisible()))
        QTest.keyClick(popup, Qt.Key_Escape)
    QtCore.QTimer.singleShot(700, look)
    click(menu, menu.rect().center())
    wait(900)
    check(seen == [(True, True)], f"Opening a menu: {seen}")
    check(drop().isVisible(), "Escape in a menu closes the groups too")
    press(Qt.Key_K, Qt.ControlModifier)
    search = mw().findChild(QtWidgets.QLineEdit, "RibbonSearch")
    check(search.hasFocus() and not drop().isVisible(), "Ctrl+K doesn't lead to the search")
    press(Qt.Key_Escape)
    port().setFocus()

    # the shortcut box and the selection toolbar
    trigger("Std_ViewFitAll")
    wait_still()
    open_groups()
    open_box()
    shot("440-box")
    check(not drop().isVisible(), "The groups stay open behind the shortcut box")
    press(Qt.Key_Escape)
    check(not box(), "Escape doesn't close the shortcut box")
    pick(App.Vector(-12, -10, 10))             # on the top face
    wait_until(bar, "the selection toolbar", 3)
    open_groups()
    Gui.Selection.clearSelection()
    press(Qt.Key_Escape)

    # a sketch: its groups, and a drawing in progress
    Gui.ActiveDocument.setEdit(doc.getObject("Sketch"))
    wait(1500)
    check(form() == 2 and not drop().isVisible(), "Opening a sketch opens the groups")
    open_groups("Sketcher")
    shot("440-sketch")
    count = doc.getObject("Sketch").GeometryCount
    ran = []
    line = button("Sketcher_CreatePolyline")
    line.action.triggered.connect(lambda *_: ran.append(1))
    click(line)
    wait(400)
    check(ran == [1], f"The command ran {len(ran)} times")
    check(not drop().isVisible(), "The groups stay open after a command")
    middle = QtCore.QPoint(port().width() * 2 // 3, port().height() // 2)
    for step in (0, 40):
        QTest.mouseMove(port(), middle + QtCore.QPoint(step, step))
        wait(100)
        click(port(), middle + QtCore.QPoint(step, step))
    drawn = doc.getObject("Sketch").GeometryCount
    check(drawn > count, "Nothing was drawn")
    open_groups("Sketcher")
    press(Qt.Key_Escape, times=5)
    check(not drop().isVisible(), "Escape doesn't close the groups in a sketch")
    check(Gui.ActiveDocument.getInEdit(), "Escape left the sketch")
    QTest.mouseMove(port(), middle + QtCore.QPoint(90, 10))
    wait(100)
    click(port(), middle + QtCore.QPoint(90, 10))
    check(doc.getObject("Sketch").GeometryCount > drawn, "Opening and closing the groups ended the drawing")
    Gui.ActiveDocument.resetEdit()
    wait(1000)
    check(not drop().isVisible(), "Closing the sketch opens the groups")

    # a tool
    workbench("PartDesignWorkbench")
    wait(500)
    Gui.ActiveDocument.ActiveView.setActiveObject("pdbody", doc.getObject("Body"))
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.getObject("Fillet"))
    Gui.ActiveDocument.setEdit(doc.getObject("Pad"))
    wait(1000)
    shot("440-tool")
    open_groups()
    press(Qt.Key_Escape)
    check(Gui.Control.activeDialog(), "Escape closed the tool too")
    Gui.Control.closeDialog()
    Gui.ActiveDocument.resetEdit()
    wait(800)

    # toolbars that the ribbon can't show stay, as in a high window
    for name, title in (("Draft", "Draft tray"), ("Spreadsheet", "Spreadsheet")):
        workbench(name + "Workbench")
        wait(1500)
        tray = mw().findChild(QtWidgets.QToolBar, title)
        low = bool(tray) and tray.isVisible() and tray.height() > 0
        height(900)
        high = bool(tray) and tray.isVisible() and tray.height() > 0
        height(440)
        check(low == high, f"{title}: visible {low} in a low window, {high} in a high one")
    workbench("PartDesignWorkbench")
    wait(800)

    # together with a narrow window
    height(440, 700)
    shot("700-closed")
    open_groups()
    shot("700-open")
    height(440, 1280)
    check(drop().width() == mw().width(), "The groups keep the old width")

    # back
    choose_compact("Never")
    check(form() == 0 and not drop().isVisible() and not drop().listening, "Never doesn't bring the full ribbon back")
    choose_compact("Always")
    check(form() == 2, "Always ignores the height")
    height(900)
    check(form() == 1, "Always gives the full ribbon")
    choose_compact("Automatic")
    check(form() == 0, "The ribbon stays low")
    resize_window()
    check_no_overflow("wide again")
    height(440)
    open_groups()
    trigger("Blueslate_ToggleRibbon")
    wait(600)
    check(not drop() or not drop().isVisible(), "The groups stay without the ribbon")
    check([t for t in mw().findChildren(QtWidgets.QToolBar) if t.isVisible() and t.height() > 10],
          "FreeCAD's toolbars don't come back")
    trigger("Blueslate_ToggleRibbon")
    wait(600)
    open_groups()
    press(Qt.Key_Escape)
    height(900)


run(main)
