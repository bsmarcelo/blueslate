# SPDX-License-Identifier: LGPL-2.1-or-later
"""One dialog with all settings of Blueslate, in View > Blueslate > Settings.

It isn't a page of FreeCAD's Preferences, because a page added from Python can't be removed when a stock theme is on.
Nothing changes until OK or Apply. Only values that were changed are written, and a default is stored as no value.
"""
import re

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets

import blueslate_compact
import blueslate_panels
import blueslate_ribbon
import blueslate_selection
import blueslate_shortcuts
import blueslate_tree

Qt = QtCore.Qt
PARAM = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Blueslate")
SETS = {"Part": "Part", "Sketch": "Sketch", "Assembly": "Assembly"}
DEFAULTS = {
    "Ribbon": True, "Tabs": blueslate_ribbon.DEFAULT_TABS,
    "FeatureTree": True, "ReorderFeatures": True,
    "OnePanel": True, "FitFree": True, "CompactMode": blueslate_compact.MODES[0],
    "CollapsePanels": True,
    "ZoomSmooth": True, "ZoomDuration": 130, "ZoomDrift": 30,
    "SelectionToolbar": True, "ShortcutBox": True, "ShortcutKey": blueslate_shortcuts.DEFAULT_KEY,
    **{"Shortcuts" + kind: names for kind, names in blueslate_shortcuts.SETS.items()},
}
RANGES = {"ZoomDuration": (40, 400), "ZoomDrift": (0, 100)}
# The switches among the commands, whose ticks must follow
COMMANDS = {
    "Ribbon": "ToggleRibbon", "FeatureTree": "ToggleFeatureTree", "ReorderFeatures": "ToggleReorder",
    "OnePanel": "OnePanel", "FitFree": "FitFree", "CollapsePanels": "CollapsePanels",
    "SelectionToolbar": "ToggleSelectionToolbar",
    "ShortcutBox": "ToggleShortcutBox",
}
# What must run after a change. The other settings are read each time they are needed.
EFFECTS = {
    "Ribbon": blueslate_ribbon.changed, "Tabs": blueslate_ribbon.changed,
    "FeatureTree": blueslate_tree.changed, "OnePanel": blueslate_panels.changed,
    "CompactMode": blueslate_compact.changed, "CollapsePanels": blueslate_compact.changed,
    "SelectionToolbar": blueslate_selection.update,
    "ShortcutBox": blueslate_shortcuts.changed, "ShortcutKey": blueslate_shortcuts.changed,
}


# the stored values --------------------------------------------------------------
def names_in(text):
    return [n.strip() for n in text.split(",") if n.strip()]


def read(key):
    default = DEFAULTS[key]
    if isinstance(default, bool):
        return PARAM.GetBool(key, default)
    if isinstance(default, int):
        low, high = RANGES[key]
        return min(max(PARAM.GetInt(key, default), low), high)
    if key == "CompactMode":
        return blueslate_compact.mode()
    text = PARAM.GetString(key, default)
    return portable(QtGui.QKeySequence(text)) if key == "ShortcutKey" else ",".join(names_in(text))


def write(changes):
    """Store {key: value}, then let them take effect."""
    for key, value in changes.items():
        kind = {bool: "Bool", int: "Int", str: "String"}[type(DEFAULTS[key])]
        if value == DEFAULTS[key]:
            getattr(PARAM, "Rem" + kind)(key)
        else:
            getattr(PARAM, "Set" + kind)(key, value)
        if key in COMMANDS:
            tick(COMMANDS[key], value)
    for effect in dict.fromkeys(EFFECTS[k] for k in DEFAULTS if k in changes and k in EFFECTS):
        effect()


def tick(command, on):
    for action in Gui.Command.get("Blueslate_" + command).getAction():
        action.blockSignals(True)              # or FreeCAD runs the command, which stores the value again
        action.setChecked(on)
        action.blockSignals(False)


def portable(keys):
    return keys.toString(QtGui.QKeySequence.PortableText)


def users_of(key):
    """What else has this key, or a sequence that starts with it or that it starts with."""
    if key.isEmpty():
        return []
    used = [("Command search", "Ctrl+K")] if read("Ribbon") else []
    for name in Gui.listCommands():
        command = Gui.Command.get(name)
        # The box makes way for Snap Lock by itself, but only with the default key
        if command.getShortcut() and not (name == "Draft_Snap_Lock" and portable(key) == DEFAULTS["ShortcutKey"]):
            used.append((command.getInfo()["menuText"], command.getShortcut()))
    for group in Gui.getMainWindow().findChildren(QtGui.QActionGroup):    # entries that are no commands themselves
        used += [(a.text(), a.shortcut().toString()) for a in group.actions() if not a.shortcut().isEmpty()]
    found = {}
    for name, text in used:
        other = QtGui.QKeySequence(text)
        none = QtGui.QKeySequence.NoMatch      # not false in Python
        if key.matches(other) != none or other.matches(key) != none:
            found[blueslate_ribbon.clean(name) + ("" if other == key else f" ({text})")] = other == key
    return sorted(found, key=found.get, reverse=True)       # those with just this key come first


# the fields: each has value() and show_value() ---------------------------------------
class Check(QtWidgets.QCheckBox):
    value = QtWidgets.QCheckBox.isChecked
    show_value = QtWidgets.QCheckBox.setChecked


class Choice(QtWidgets.QComboBox):
    value = QtWidgets.QComboBox.currentText
    show_value = QtWidgets.QComboBox.setCurrentText


class Slider(QtWidgets.QWidget):
    def __init__(self, key, unit):
        super().__init__()
        self.slider = QtWidgets.QSlider(Qt.Horizontal)
        self.slider.setRange(*RANGES[key])
        self.slider.setMinimumWidth(180)
        label = QtWidgets.QLabel()
        label.setMinimumWidth(52)
        self.slider.valueChanged.connect(lambda v: label.setText(f"{v}{unit}"))
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.slider)
        row.addWidget(label)
        self.value, self.show_value = self.slider.value, self.slider.setValue


class Key(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.edit = QtWidgets.QKeySequenceEdit()
        self.edit.setClearButtonEnabled(True)
        self.warning = note("")
        column = QtWidgets.QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.edit)
        column.addWidget(self.warning)
        self.edit.keySequenceChanged.connect(self.warn)
        self.warn()

    def warn(self, *_):
        names = users_of(self.edit.keySequence())
        if len(names) > 3:
            names[2:] = [f"{len(names) - 2} more"]
        names = " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)
        self.warning.setText(f"⚠ Already used by {names}. Choose another key, or neither will work reliably.")
        self.warning.setVisible(bool(names))

    def value(self):
        return portable(self.edit.keySequence())

    def show_value(self, text):
        self.edit.setKeySequence(QtGui.QKeySequence(text))


class Ordered(QtWidgets.QWidget):
    """A list whose rows can be dragged, or moved with buttons."""

    def __init__(self):
        super().__init__()
        self.list = QtWidgets.QListWidget()
        self.list.setDragDropMode(QtWidgets.QAbstractItemView.InternalMove)
        self.list.setMinimumHeight(150)
        self.buttons = QtWidgets.QVBoxLayout()
        self.button("Move Up", lambda: self.move_row(-1))
        self.button("Move Down", lambda: self.move_row(1))
        self.grid = QtWidgets.QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.addWidget(self.list, 0, 0)
        self.grid.addLayout(self.buttons, 0, 1, Qt.AlignTop)

    def button(self, text, run):
        b = QtWidgets.QPushButton(text)
        b.setAutoDefault(False)                # or Enter in a field would press it
        b.clicked.connect(run)
        self.buttons.addWidget(b)
        return b

    def add(self, name, text, icon=None, checked=None):
        item = QtWidgets.QListWidgetItem(text)
        if icon:
            item.setIcon(icon)
        item.setData(Qt.UserRole, name)
        item.setToolTip(name)
        item.setFlags(item.flags() & ~Qt.ItemIsDropEnabled)   # drop between rows, not on one
        if checked is not None:
            item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.list.addItem(item)
        return item

    def rows(self):
        return [self.list.item(i) for i in range(self.list.count())]

    def move_row(self, step):
        row = self.list.currentRow()
        if row >= 0 and 0 <= row + step < self.list.count():
            self.list.insertItem(row + step, self.list.takeItem(row))
            self.list.setCurrentRow(row + step)


class Tabs(Ordered):
    """All workbenches. The ticked ones are tabs, in this order."""

    def value(self):
        return ",".join(i.data(Qt.UserRole) for i in self.rows() if i.checkState() == Qt.Checked)

    def show_value(self, text):
        found, chosen = blueslate_ribbon.workbenches(), names_in(text)
        self.list.clear()
        for key in chosen:                     # one that isn't there now can come back
            self.add(key, found.get(key, f"{key} (not available)"), checked=True)
        for key in sorted(set(found) - set(chosen), key=lambda k: found[k].lower()):
            self.add(key, found[key], checked=False)
        self.list.setCurrentRow(0)


class Commands(Ordered):
    """The commands of one kind of shortcut box."""
    MOST = len(blueslate_shortcuts.DIGITS)

    def __init__(self):
        super().__init__()
        self.button("Remove", self.remove)
        self.edit = QtWidgets.QLineEdit()
        self.edit.setPlaceholderText("Add a command")
        self.edit.setClearButtonEnabled(True)
        self.model = QtGui.QStandardItemModel(self)
        completer = QtWidgets.QCompleter(self.model, self)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.activated[QtCore.QModelIndex].connect(self.picked)
        self.edit.setCompleter(completer)
        self.edit.returnPressed.connect(self.first)
        self.grid.addWidget(self.edit, 1, 0)
        self.list.model().rowsInserted.connect(self.count)
        self.list.model().rowsRemoved.connect(self.count)

    def fill(self):
        """The commands to choose from: those that FreeCAD has loaded."""
        for text, name in sorted((describe(n), n) for n in Gui.listCommands()
                                 if n not in blueslate_ribbon.MISNAMED):
            item = QtGui.QStandardItem(text)
            item.setData(name, Qt.UserRole)
            self.model.appendRow(item)

    def count(self, *_):
        full = self.list.count() >= self.MOST
        if full and self.edit.hasFocus():
            self.list.setFocus()               # or Qt picks a widget elsewhere, where a held Enter closes the page
        self.edit.setEnabled(not full)

    def keyPressEvent(self, event):
        if event.key() not in (Qt.Key_Return, Qt.Key_Enter):    # the page would take these for OK
            super().keyPressEvent(event)

    def first(self):
        """Enter adds the chosen command, or else the first match."""
        completer = self.edit.completer()
        index = completer.popup().currentIndex()
        if not index.isValid():
            index = completer.completionModel().index(0, 0)
        if self.edit.text() and index.isValid():
            self.picked(index)

    def picked(self, index):
        name = index.data(Qt.UserRole)
        if name not in names_in(self.value()):
            self.list.setCurrentItem(self.add(name, describe(name), icon_of(name)))
        QtCore.QTimer.singleShot(0, self.edit, self.edit.clear)   # the completer fills it in after this

    def remove(self):
        self.list.takeItem(self.list.currentRow())

    def value(self):
        return ",".join(i.data(Qt.UserRole) for i in self.rows())

    def show_value(self, text):
        self.list.clear()
        for name in names_in(text):
            self.add(name, describe(name), icon_of(name))
        self.list.setCurrentRow(0)


def describe(name):
    """A command as in the ribbon's search. Its name must do while its workbench isn't loaded."""
    command = Gui.Command.get(name)
    text = blueslate_ribbon.clean(command.getInfo()["menuText"]) if command else ""
    group, _, rest = name.partition("_")
    return f"{text or re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', rest or name)}   ({group})"


def icon_of(name):
    command = Gui.Command.get(name)
    return Gui.getIcon(command.getInfo()["pixmap"] or name) if command else None


# the dialog ------------------------------------------------------------------------
class Observer:
    """Follows changes made elsewhere, such as in the View menu."""

    def __init__(self, changed):
        self.changed = changed

    def onChange(self, group, name):
        self.changed(name.decode() if isinstance(name, bytes) else name)


class Dialog(QtWidgets.QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("BlueslateSettings")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Blueslate Settings")
        self.fields = {}
        pages = QtWidgets.QTabWidget()
        pages.addTab(self.general(), "General")
        pages.addTab(self.tabs(), "Workbench Tabs")
        pages.addTab(self.box(), "Shortcut Box")
        kinds = QtWidgets.QDialogButtonBox
        buttons = kinds(kinds.Ok | kinds.Cancel | kinds.Apply | kinds.RestoreDefaults)
        for b in buttons.buttons():
            b.setAutoDefault(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(kinds.Apply).clicked.connect(self.apply)
        buttons.button(kinds.RestoreDefaults).clicked.connect(self.restore)
        buttons.button(kinds.RestoreDefaults).setToolTip("Fills in every default. OK or Apply saves them.")
        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(pages)
        layout.addWidget(buttons)

        self.shown = {}
        for key in self.fields:
            self.reload(key)
        self.param = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Blueslate")
        self.observer = Observer(self.reload)
        self.param.Attach(self.observer)
        self.finished.connect(lambda *_: self.param.Detach(self.observer))

    def field(self, key, widget, tip=""):
        widget.setObjectName(key)
        widget.setToolTip(tip)
        self.fields[key] = widget
        return widget

    def general(self):
        def group(title, *rows):
            box = QtWidgets.QGroupBox(title)
            form = QtWidgets.QFormLayout(box)
            for row in rows:
                form.addRow(*row) if isinstance(row, tuple) else form.addRow(row)
            layout.addWidget(box)
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        smooth = self.field("ZoomSmooth", Check("Smooth zoom"))
        duration = self.field("ZoomDuration", Slider("ZoomDuration", " ms"))
        smooth.toggled.connect(duration.setEnabled)
        compact = self.field("CompactMode", Choice(), "A one-row ribbon and narrower floating panels. Automatic: in "
                             "windows narrower than 1,100 or, for the ribbon, lower than 600 pixels")
        compact.addItems(blueslate_compact.MODES)
        group("Interface",
              self.field("Ribbon", Check("Ribbon"), "Shows the Blueslate ribbon instead of the toolbars"),
              self.field("FeatureTree", Check("Feature tree"),
                         "Shows the Blueslate feature tree instead of FreeCAD's own"),
              self.field("ReorderFeatures", Check("Reorder features by dragging"),
                         "Lets you drag features to another place in the feature tree"),
              self.field("SelectionToolbar", Check("Selection toolbar"),
                         "Shows common commands beside a clicked face, edge, plane or sketch"))
        group("Panels",
              self.field("OnePanel", Check("One panel at a time"),
                         "Shows a tool's Tasks panel in place of the tree, and properties as a tab"),
              self.field("FitFree", Check("Fit beside panels"),
                         "Fits and keeps the model in the part of the view that panels leave free"),
              ("Compact mode", compact),
              self.field("CollapsePanels", Check("Collapse panels"), "In compact mode, collapses the side panels into "
                         "a button when they leave less than 600 pixels for the model"))
        group("Zoom", smooth, ("Duration", duration),
              ("Drift to centre when zooming out", self.field("ZoomDrift", Slider("ZoomDrift", " %"))))
        layout.addStretch()
        return page

    def tabs(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        layout.addWidget(note("Tick the workbenches to show as tabs, and drag them into order. The workbench in use "
                              "always has a tab."))
        layout.addWidget(self.field("Tabs", Tabs()))
        return page

    def box(self):
        page = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(page)
        form = QtWidgets.QFormLayout()
        form.addRow(self.field("ShortcutBox", Check("Shortcut box"), "Opens common commands at the pointer with a key"))
        form.addRow("Key", self.field("ShortcutKey", Key(), "Click here and press the new key"))
        layout.addLayout(form)
        sets = QtWidgets.QTabWidget()
        for kind, text in SETS.items():
            commands = self.field("Shortcuts" + kind, Commands())
            commands.fill()
            sets.addTab(commands, text)
        layout.addWidget(note(f"Up to {Commands.MOST} commands, in this order. Commands of a workbench can be added "
                              "once it has been open."))
        layout.addWidget(sets)
        return page

    def reload(self, key):
        """Show what is stored, if that is news."""
        if key in self.fields:
            stored = read(key)
            if self.shown.get(key) != stored:
                self.shown[key] = stored
                self.fields[key].show_value(stored)

    def restore(self):
        for key, field in self.fields.items():
            field.show_value(DEFAULTS[key])

    def apply(self):
        values = {k: f.value() for k, f in self.fields.items()}
        changes = {k: v for k, v in values.items() if v != self.shown[k]}
        self.shown.update(changes)
        write(changes)

    def accept(self):
        self.apply()
        super().accept()


def note(text):
    label = QtWidgets.QLabel(text)
    label.setWordWrap(True)
    return label


# the menu -----------------------------------------------------------------------------
def themed():
    theme = App.ParamGet("User parameter:BaseApp/Preferences/MainWindow").GetString("Theme", "")
    return theme.startswith("Blueslate ")


def opened():
    return Gui.getMainWindow().findChild(QtWidgets.QDialog, "BlueslateSettings")


class Settings:
    def GetResources(self):
        return {"MenuText": "Settings…", "ToolTip": "All settings of the Blueslate interface"}

    def IsActive(self):
        return themed()

    def Activated(self, *_):
        dialog = opened() or Dialog(Gui.getMainWindow())
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()


def update():
    """The settings do nothing under a stock theme."""
    dialog = opened()
    if dialog and not themed():
        dialog.reject()


def register():
    Gui.addCommand("Blueslate_Settings", Settings())
