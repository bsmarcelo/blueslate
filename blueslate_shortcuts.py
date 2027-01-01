# SPDX-License-Identifier: LGPL-2.1-or-later
"""Shortcut box: a key opens a small palette of common commands at the pointer.

The commands depend on what is open: a sketch, an assembly, or anything else. The key and the commands are
preferences in Mod/Blueslate: ShortcutKey, ShortcutsSketch, ShortcutsAssembly and ShortcutsPart.
"""
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets

import blueslate_prefs as prefs
import blueslate_ribbon
from blueslate_ribbon import CommandButton, sizes

Qt = QtCore.Qt
SNAP_LOCK = ("DraftWorkbench", "BIMWorkbench")  # the default key is Draft's Snap Lock there
COLUMNS = 5
DIGITS = "1234567890"
GAP = 14                                       # between the pointer and the box
TYPING = (QtWidgets.QLineEdit, QtWidgets.QAbstractSpinBox, QtWidgets.QTextEdit, QtWidgets.QPlainTextEdit)


def context():
    """Which set applies now: an open sketch first, then the workbench."""
    editing = Gui.ActiveDocument.getInEdit() if Gui.ActiveDocument else None
    target = getattr(editing, "Object", None)
    if target and target.isDerivedFrom("Sketcher::SketchObject"):
        return "Sketch"
    return "Assembly" if Gui.activeWorkbench().name() == "AssemblyWorkbench" else "Part"


def action_for(name, parent):
    """The action of a command, or None if there is no such command."""
    command = Gui.Command.get(name)
    if command is None:
        return None
    actions = command.getAction()
    if actions:
        return actions[0]
    # FreeCAD makes the action when a workbench first shows the command. Until then, run it by name.
    info = command.getInfo()
    action = QtGui.QAction(Gui.getIcon(info["pixmap"] or name), info["menuText"], parent)
    action.setToolTip(info["toolTip"])
    action.setEnabled(App.ActiveDocument is not None)
    action.triggered.connect(lambda *_: Gui.runCommand(name))
    return action


def actions_for(kind, parent):
    return [a for _, a in actions_of(prefs.names("Shortcuts" + kind), parent)][:len(DIGITS)]


def actions_of(names, parent):
    """(name, action) of each command that exists."""
    if any(n.startswith("PartDesign_") and Gui.Command.get(n) is None for n in names):
        import PartDesignGui  # noqa: F401  its commands exist only once it is loaded
    found = [(n, action_for(n, parent)) for n in names if n]
    return [(n, a) for n, a in found if a]


class BoxButton(CommandButton):
    """A ribbon button that lets the box close before its command runs."""

    def __init__(self, action, digit, box):
        self.box = box
        super().__init__(action, None, True, box.frame)
        self.setObjectName("ShortcutButton")
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.setFixedHeight(sizes()[2] + 10)     # room for two lines of text
        number = QtWidgets.QLabel(digit, self)
        number.setObjectName("ShortcutNumber")
        number.setAttribute(Qt.WA_TransparentForMouseEvents)
        number.move(4, 2)

    def run(self):
        self.box.finish(self.action)


class ShortcutBox(QtWidgets.QWidget):
    """The palette, on a see-through layer over the main window that catches clicks beside it."""

    def __init__(self, window, key):
        super().__init__(window)
        self.setObjectName("ShortcutLayer")
        self.setFocusPolicy(Qt.StrongFocus)
        self.key, self.held, self.chosen, self.done = key, None, None, False
        self.before = QtWidgets.QApplication.focusWidget()
        self.frame = QtWidgets.QFrame(self)
        self.frame.setObjectName("ShortcutBox")
        grid = QtWidgets.QGridLayout(self.frame)
        grid.setContentsMargins(6, 6, 6, 6)
        grid.setSpacing(2)
        self.buttons = []
        for i, action in enumerate(actions_for(context(), self)):
            button = BoxButton(action, DIGITS[i], self)
            grid.addWidget(button, i // COLUMNS, i % COLUMNS)
            grid.setColumnStretch(i % COLUMNS, 1)
            self.buttons.append(button)
        self.current = next((i for i, b in enumerate(self.buttons) if b.isEnabled()), 0)

    def open(self):
        window = self.parentWidget()
        self.setGeometry(window.rect())
        self.mark(self.current)
        self.show()
        blueslate_ribbon.shut_groups()         # Escape is for the box now
        self.raise_()
        self.frame.ensurePolished()
        self.frame.adjustSize()
        self.place(window)
        self.setFocus(Qt.ShortcutFocusReason)

    def place(self, window):
        """Below or above the pointer, inside the part of the window that is on the screen."""
        area, size = window.rect(), self.frame.size()
        screen = window.screen().availableGeometry()
        seen = area & QtCore.QRect(window.mapFromGlobal(screen.topLeft()), screen.size())
        if seen.width() >= size.width() and seen.height() >= size.height() * 2 + GAP * 2:
            area = seen                        # Wayland doesn't tell where the window is, so this can be wrong
        pointer = window.mapFromGlobal(QtGui.QCursor.pos())
        x = max(area.left(), min(pointer.x() - size.width() // 2, area.right() + 1 - size.width()))
        y = pointer.y() + GAP
        if y + size.height() > area.bottom() + 1:
            y = pointer.y() - GAP - size.height()
        y = max(area.top(), min(y, area.bottom() + 1 - size.height()))
        self.frame.move(x, y)

    def mark(self, index):
        self.current = max(0, min(index, len(self.buttons) - 1))
        for i, b in enumerate(self.buttons):
            b.setProperty("current", i == self.current)
            b.style().unpolish(b)
            b.style().polish(b)

    # closing ----------------------------------------------------------------
    def finish(self, action=None):
        """Give the focus back, then run the chosen command, once."""
        if self.done:
            return
        self.done = True
        self.hide()
        try:
            if self.before and self.before.isVisible():
                self.before.setFocus(Qt.PopupFocusReason)
        except RuntimeError:                   # deleted in the meantime
            pass
        if action:
            QtCore.QTimer.singleShot(0, lambda: self.trigger(action))
        else:
            self.deleteLater()

    def trigger(self, action):
        try:
            action.trigger()
        except RuntimeError:                   # deleted with its workbench
            pass
        self.deleteLater()

    def finish_on_release(self, key, action=None):
        """Close once the key is up. A held key repeats, and Escape would then cancel a drawing in the 3D view."""
        self.held, self.chosen = key, action
        self.frame.hide()

    # events -----------------------------------------------------------------
    def event(self, event):
        if event.type() == QtCore.QEvent.ShortcutOverride:
            event.accept()                     # digits and letters are FreeCAD's shortcuts
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        key = event.key()
        if self.held is not None or event.isAutoRepeat() and key == self.key[0].key():
            return
        steps = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_Up: -COLUMNS, Qt.Key_Down: COLUMNS}
        if key == Qt.Key_Escape or QtGui.QKeySequence(event.keyCombination()) == self.key:
            self.finish_on_release(key)
        elif key in steps:
            if 0 <= self.current + steps[key] < len(self.buttons):
                self.mark(self.current + steps[key])
        elif key in (Qt.Key_Return, Qt.Key_Enter):
            self.choose(self.current, key)
        elif event.text() and event.text() in DIGITS:
            self.choose(DIGITS.index(event.text()), key)

    def choose(self, index, key):
        if index < len(self.buttons) and self.buttons[index].isEnabled():
            self.finish_on_release(key, self.buttons[index].action)

    def keyReleaseEvent(self, event):
        if event.key() == self.held and not event.isAutoRepeat():
            self.finish(self.chosen)

    def mousePressEvent(self, event):
        event.accept()

    def mouseReleaseEvent(self, event):        # not on the press, or the view would get half a click
        if not self.frame.geometry().contains(event.position().toPoint()):
            self.finish()

    def wheelEvent(self, event):
        event.accept()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.finish()


class Shortcuts(QtCore.QObject):
    """Owns the key, and switches it off wherever it means something else."""

    def __init__(self, window):
        super().__init__(window)
        self.window, self.box = window, None
        self.shortcut = QtGui.QShortcut(window)
        self.shortcut.setAutoRepeat(False)
        self.shortcut.activated.connect(self.open)
        self.shortcut.activatedAmbiguously.connect(self.open)
        QtWidgets.QApplication.instance().focusChanged.connect(self.check)
        self.timer = QtCore.QTimer(self, singleShot=True, interval=0)
        self.timer.timeout.connect(self.check)
        window.workbenchActivated.connect(self.recheck)
        self.check()

    def recheck(self, *_):
        self.timer.start()

    def check(self, *_):
        """The key works, unless the user is typing or it belongs to Draft."""
        key = QtGui.QKeySequence(prefs.read("ShortcutKey"))
        if self.shortcut.key() != key:
            self.shortcut.setKey(key)
        try:
            workbench = Gui.activeWorkbench().name()
        except AttributeError:                 # it is being changed, and recheck follows
            return
        taken = key == QtGui.QKeySequence(prefs.DEFAULTS["ShortcutKey"]) and workbench in SNAP_LOCK
        self.shortcut.setEnabled(not taken and not self.typing())

    @staticmethod
    def typing():
        focus = QtWidgets.QApplication.focusWidget()
        return isinstance(focus, TYPING) or isinstance(focus, QtWidgets.QComboBox) and focus.isEditable()

    def open(self):
        self.check()
        if not self.shortcut.isEnabled():
            return
        self.close()
        box = ShortcutBox(self.window, self.shortcut.key())
        if not box.buttons:
            box.deleteLater()
            return
        self.box = box
        box.destroyed.connect(lambda *_: self.forget(box))
        box.open()

    def forget(self, box):
        if self.box is box:
            self.box = None

    def close(self):
        box, self.box = self.box, None
        if box:
            try:
                box.finish()
            except RuntimeError:
                pass

    def detach(self):
        self.close()
        QtWidgets.QApplication.instance().focusChanged.disconnect(self.check)
        self.window.workbenchActivated.disconnect(self.recheck)
        self.timer.stop()
        self.shortcut.setEnabled(False)
        self.shortcut.deleteLater()


class ToggleShortcutBox:
    def GetResources(self):
        return {"MenuText": "Shortcut Box", "ToolTip": "Opens common commands at the pointer with a key, Shift+S by "
                "default", "Checkable": prefs.read("ShortcutBox")}

    def IsActive(self):
        return True

    def Activated(self, state=0):
        prefs.write("ShortcutBox", bool(state))
        update()


_shortcuts = None


def update():
    """Listen for the key when it is wanted and a Blueslate theme is active."""
    global _shortcuts
    on = prefs.themed() and prefs.read("ShortcutBox")
    if on and not _shortcuts:
        _shortcuts = Shortcuts(Gui.getMainWindow())
    elif not on and _shortcuts:
        _shortcuts.detach()
        _shortcuts.deleteLater()
        _shortcuts = None


def changed():
    """The switch or the key was changed."""
    update()
    if _shortcuts:
        _shortcuts.check()


def register():
    Gui.addCommand("Blueslate_ToggleShortcutBox", ToggleShortcutBox())
    QtCore.QTimer.singleShot(0, update)
