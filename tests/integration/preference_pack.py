# SPDX-License-Identifier: LGPL-2.1-or-later
"""The ribbon and the tree keep their look when a preference pack from a stock theme is applied under Blueslate."""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.environ["BLUESLATE_TESTS"])

from harness import *  # noqa: E402, F403

OURS = "Blueslate.qss"


def preferences(work):
    """Open Preferences > General, do something there, and press OK."""
    errors = []

    def go():
        dialog = QtWidgets.QApplication.activeModalWidget()
        try:
            work(dialog)
            wait(300)
            box = dialog.findChild(QtWidgets.QDialogButtonBox, "buttonBox")
            click(box.button(QtWidgets.QDialogButtonBox.Ok))
        except Exception:
            errors.append(traceback.format_exc())
            dialog.reject()
    QtCore.QTimer.singleShot(1500, go)
    Gui.showPreferences("General", 0)
    check(not errors, "".join(errors))
    wait(1500)


def save_pack(name):
    def fill():
        dialog = QtWidgets.QApplication.activeModalWidget()
        field = dialog.findChild(QtWidgets.QLineEdit, "lineEdit")
        QTest.keyClicks(field, name)
        dialog.findChild(QtWidgets.QDialogButtonBox, "buttonBox").button(QtWidgets.QDialogButtonBox.Ok).click()

    def work(dialog):
        QtCore.QTimer.singleShot(500, fill)
        dialog.findChild(QtWidgets.QPushButton, "SaveNewPreferencePack").click()
    preferences(work)


def apply_pack(name):
    def work(dialog):
        table = dialog.findChild(QtWidgets.QTableWidget, "PreferencePacks")
        row = next(i for i in range(table.rowCount()) if table.item(i, 0).text() == name)
        table.cellWidget(row, 2).click()
    preferences(work)


def sheet():
    return param("MainWindow").GetString("StyleSheet", "")


def look():
    """What the stylesheet gives the ribbon and the tree."""
    header = [mw().findChild(QtWidgets.QToolButton, "FeatureTree" + n) for n in ("Search", "More", "Collapse")]
    found = [b for b in header if b]
    check(len(found) >= 2, "The feature tree has no buttons")

    def drawn(button):
        """How much of a button is its icon: the pixels that differ from its corner."""
        image = button.grab().toImage()
        spots = [image.pixel(x, y) for x in range(4, image.width() - 4) for y in range(4, image.height() - 4)]
        return sum(s != spots[0] for s in spots)
    # Not the height of the toolbar: any change of the stylesheet takes away its margin until the next start
    large = [b for b in ribbon().findChildren(QtWidgets.QToolButton, "RibbonLarge") if b.isVisible()]
    check(large, "The ribbon has no large buttons")
    return [ribbon().findChild(QtWidgets.QWidget, "RibbonBody").height(), min(b.height() - b.sizeHint().height()
                                                                          for b in large), *map(drawn, found)]


def check_look(when, wanted):
    rules = QtWidgets.QApplication.instance().styleSheet() + mw().styleSheet()
    check(sheet() == OURS and "RibbonTabs" in rules, f"{when}: the stylesheet is {sheet()!r}")
    check(look() == wanted, f"{when}: the look went from {wanted} to {look()}")


def main():
    view = param("View")
    if PHASE == 2:                             # after a restart
        new_part()
        wait(800)
        check(theme() == "Blueslate Dark", f"The theme is {theme()!r}")
        check_look("After a restart", json.loads(param("Mod/BlueslateTests").GetString("Look")))
        param("MainWindow").SetString("StyleSheet", "Mine.qss")
        wait(800)
        check(sheet() == "Mine.qss", f"The user's own stylesheet became {sheet()!r}")
        apply_theme("FreeCAD Light")
        check(sheet() == "FreeCAD.qss", f"Under a stock theme the stylesheet is {sheet()!r}")
        return
    apply_theme("FreeCAD Light")
    background = view.GetUnsigned("BackgroundColor", 0)
    save_pack("Mine")
    apply_theme("Blueslate Dark")
    new_part()
    wait(800)
    before = look()
    check(min(before[2:]) > 10, f"The buttons of the tree are blank: {before}")
    check(view.GetUnsigned("BackgroundColor", 0) != background, "The theme did not change the background")
    apply_pack("Mine")
    shot("applied")
    check(theme() == "Blueslate Dark", f"The pack changed the theme to {theme()!r}")
    check(view.GetUnsigned("BackgroundColor", 0) == background, "The pack's own background is not back")
    check_look("After the pack", before)
    param("Mod/BlueslateTests").SetString("Look", json.dumps(before))


run(main)
