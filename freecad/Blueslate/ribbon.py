# SPDX-License-Identifier: LGPL-2.1-or-later
"""Ribbon layout for FreeCAD, built from the active workbench's own toolbars.

The original toolbars are never hidden or edited, only squeezed to zero size, so FreeCAD keeps
controlling which ones apply (for example while a sketch is open) and turning this off is lossless.
"""
import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets

from . import prefs, text as texts
from .logic import fit_groups, group_title, put_behind, two_lines
from .window import overlays

Qt = QtCore.Qt
translate = App.Qt.translate
QUICK = ("File", "Edit", "Clipboard")          # small buttons left of the tabs
IGNORED = ("Workbench", "Help")                # replaced by the tabs, or already in the menu
LAST = ("View", "Individual Views", "Structure", "Macro")
MISNAMED = ("PartDesign_CompSketches",)        # FreeCAD calls this group of sketch commands "Create Datum"
MEDIUM = 24                                    # FreeCAD's toolbar icon size that the other sizes are based on
UNLIMITED = 16777215
FULL, ROW, TABS = 0, 1, 2                     # forms: with names, one row of small icons, and only the tabs


def line():
    """Height of a line of the ribbon's text, whose size the stylesheet sets to 8 pt."""
    font = QtWidgets.QApplication.font()
    font.setPointSize(8)
    return QtGui.QFontMetrics(font).lineSpacing()


def sizes(toolbar=MEDIUM):
    """Small icon, large icon, height of a group's buttons, and that height in compact mode, for a toolbar icon size."""
    small, large = round(20 * toolbar / MEDIUM), round(28 * toolbar / MEDIUM)
    return small, large, max(large + 36, large + 2 * line() + 6, 2 * small + 17), small + 10


def toolbar_size():
    """FreeCAD's Size of toolbar icons."""
    return Gui.getMainWindow().iconSize().width()


def clean(text):
    return text.replace("&", "").rstrip(".… ").strip()


class Titles(QtCore.QObject):
    """The titles read so far. Reading those of all commands takes a while, and the settings page does it for each of
    its lists. Forgotten when they can have changed: with the language, and when a workbench is activated.
    """

    def __init__(self, window):
        super().__init__(window)
        self.known = {}
        window.installEventFilter(self)
        window.workbenchActivated.connect(self.forget)

    def forget(self, *_):
        self.known.clear()

    def eventFilter(self, window, event):
        if event.type() == QtCore.QEvent.LanguageChange:
            self.forget()
        return False


def command_title(name):
    """What FreeCAD calls a command in its menus, in the user's language."""
    global _titles
    if not _titles:
        _titles = Titles(Gui.getMainWindow())
    if name not in _titles.known:
        _titles.known[name] = read_title(name)
    return _titles.known[name]


def read_title(name):
    actions = Gui.Command.get(name).getAction()
    # A list of files or windows can have a single entry, whose text isn't the name of the command
    text = actions[0].text() if len(actions) == 1 and name not in NOT_LISTED else texts.of_command(name)
    return clean(text)


def workbenches():
    """{name: title} of those that are switched on in Preferences."""
    off = prefs.group("Workbenches").GetString("Disabled", "").split(",")
    return {k: getattr(w, "MenuText", k) for k, w in Gui.listWorkbenches().items()
            if k != "NoneWorkbench" and k not in off}


class CommandButton(QtWidgets.QToolButton):
    """Mirrors a FreeCAD action, with its own label and size."""

    def __init__(self, action, menu, large, parent=None, toolbar=MEDIUM):
        super().__init__(parent)
        self.action, self.large = action, large
        self.setObjectName("RibbonLarge" if large else "RibbonSmall")
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.NoFocus)
        small_icon, large_icon, row, _ = sizes(toolbar)
        icon = large_icon if large else small_icon
        self.setIconSize(QtCore.QSize(icon, icon))
        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon if large else Qt.ToolButtonIconOnly)
        if menu:
            self.setMenu(menu)
            self.setPopupMode(QtWidgets.QToolButton.MenuButtonPopup)
        if large:
            self.setFixedHeight(row)
        self.clicked.connect(self.run)
        action.changed.connect(self.sync)
        self.sync()

    def run(self):
        self.action.trigger()
        self.sync()

    def sync(self):
        try:
            a = self.action
            # This button always runs its first entry, but FreeCAD leaves the icon of the last one chosen on it
            shown = self.menu().actions()[0] if a.data() in MISNAMED and self.menu() else a
            self.setIcon(shown.icon())
            self.setEnabled(a.isEnabled())
            self.setCheckable(a.isCheckable())
            self.setChecked(a.isChecked())
            self.setToolTip(shown.toolTip())
            if self.large:
                self.setText(two_lines(clean(shown.text())))
        except RuntimeError:                   # the action was deleted with its workbench
            self.setEnabled(False)


class Group(QtWidgets.QFrame):
    """One toolbar as a labelled group that can shrink in steps."""

    LEVELS = (6, 3, 0, None)                   # number of large buttons; None is a single drop-down
    COMPACT = (0, None)

    def __init__(self, title, entries, parent, compact=False):
        super().__init__(parent)
        self.setObjectName("RibbonGroup")
        self.compact, self.levels = compact, self.COMPACT if compact else self.LEVELS
        self.title, self.entries, self.level = title, entries, -1
        box = QtWidgets.QVBoxLayout(self)
        box.setContentsMargins(6, 2, 6, 2)
        box.setSpacing(0)
        self.pages = [self.page(n) for n in self.levels]
        for p in self.pages:
            box.addWidget(p)
            p.hide()
        self.label = QtWidgets.QLabel(title, self)
        self.label.setObjectName("RibbonGroupLabel")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setToolTip(title)
        self.label.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
        self.label.setVisible(not compact)
        box.addWidget(self.label)

    def page(self, count):
        w = QtWidgets.QWidget(self)
        w.setObjectName("RibbonPage")
        small_icon, large_icon, height, compact_height = sizes(toolbar_size())
        w.setFixedHeight(compact_height if self.compact else height)
        row = QtWidgets.QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(1)
        if count is None:
            b = QtWidgets.QToolButton(w)
            b.setAutoRaise(True)
            b.setPopupMode(QtWidgets.QToolButton.InstantPopup)
            b.setIcon(self.entries[0][0].icon())
            if self.compact:
                b.setObjectName("RibbonSmall")
                b.setIconSize(QtCore.QSize(small_icon, small_icon))
                b.setToolTip(self.title)
            else:
                b.setObjectName("RibbonLarge")
                b.setFixedHeight(height)
                b.setIconSize(QtCore.QSize(large_icon, large_icon))
                b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                b.setText(two_lines(self.title))
            menu = QtWidgets.QMenu(b)
            for action, sub in self.entries:
                if sub and action.data() in MISNAMED:
                    menu.addActions(sub.actions())
                elif sub:
                    m = menu.addMenu(action.icon(), clean(action.text()))
                    m.addActions(sub.actions())
                else:
                    menu.addAction(action)
            b.setMenu(menu)
            row.addWidget(b)
            return w
        # a remainder of one or two reads better as large buttons
        if count and len(self.entries) - count <= 1:
            count = len(self.entries)
        for action, menu in self.entries[:count]:
            row.addWidget(CommandButton(action, menu, True, w, toolbar_size()))
        rest = self.entries[count:]
        if rest:
            grid = QtWidgets.QGridLayout()
            grid.setContentsMargins(0, 2, 0, 2)
            grid.setSpacing(1)
            half = len(rest) if self.compact else (len(rest) + 1) // 2
            for i, (action, menu) in enumerate(rest):
                grid.addWidget(CommandButton(action, menu, False, w, toolbar_size()), i // half, i % half)
            row.addLayout(grid)
        return w

    def width_at(self, level):
        page = self.pages[level]
        for c in page.findChildren(QtWidgets.QWidget):
            c.ensurePolished()
        page.layout().invalidate()
        return max(page.sizeHint().width(), 0 if self.compact else 56) + 13

    def set_level(self, level):
        if level != self.level:
            self.level = level
            for i, p in enumerate(self.pages):
                p.setVisible(i == level)
            self.setFixedWidth(self.width_at(level))
            self.elide()

    def elide(self):
        # a drop-down already shows the name on its button
        text = "" if self.levels[self.level] is None else self.title
        room = self.width() - 14
        self.label.ensurePolished()
        self.label.setText(self.label.fontMetrics().elidedText(text, Qt.ElideRight, room))


class Groups(QtWidgets.QWidget):
    """The row of groups. Shrinks them from the right when space runs out."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("RibbonGroups")
        self.row = QtWidgets.QHBoxLayout(self)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(0)
        self.groups, self.widths = [], []
        self.setMinimumWidth(100)
        self.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)

    def fill(self, specs):
        while self.row.count():
            item = self.row.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()
        height, compact_height = sizes(toolbar_size())[2:]
        self.setFixedHeight(compact_height + 4 if _form else height + max(24, line() + 9))
        self.groups = [Group(t, e, self, _form != FULL) for t, e in specs]
        for g in self.groups:
            self.row.addWidget(g)
        self.row.addStretch(1)
        self.widths = [[g.width_at(i) for i in range(len(g.levels))] for g in self.groups]
        self.fit()

    def fit(self):
        for group, level in zip(self.groups, fit_groups(self.widths, self.width(), _form != FULL), strict=False):
            group.set_level(level)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()


class Drop(QtWidgets.QFrame):
    """The groups, opened over the view while the ribbon shows only its tabs.

    It never takes the focus, so that a drawing in progress goes on. It therefore sees Escape and clicks elsewhere
    only through the application, and listens there only while it is open.
    """

    def __init__(self, window, bar, tabs):
        super().__init__(window)
        self.setObjectName("RibbonDrop")
        self.setFocusPolicy(Qt.NoFocus)
        self.window, self.bar, self.tabs = window, bar, tabs
        self.row = QtWidgets.QVBoxLayout(self)
        self.row.setContentsMargins(4, 2, 6, 3)
        self.escape = False                    # Escape closed this and is still down
        self.listening = False
        self.hide()

    def place(self):
        low = self.bar.mapTo(self.window, QtCore.QPoint(0, self.bar.height()))
        self.setGeometry(0, low.y(), self.window.width(), self.sizeHint().height())

    def open(self):
        self.place()
        self.show()
        self.raise_()
        self.listen(True)

    def shut(self):
        self.hide()
        self.listen(self.escape)

    def listen(self, on):
        if on != self.listening:
            self.listening = on
            app = QtWidgets.QApplication.instance()
            app.installEventFilter(self) if on else app.removeEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QtCore.QEvent.ShortcutOverride, QtCore.QEvent.KeyPress, QtCore.QEvent.KeyRelease):
            return event.key() == Qt.Key_Escape and self.escaped(event)
        if kind == QtCore.QEvent.WindowDeactivate and obj is self.window:
            self.escape = False                # its release goes to another window
            self.listen(self.isVisible())
        elif kind == QtCore.QEvent.MouseButtonPress and self.isVisible() and isinstance(obj, QtWidgets.QWidget) \
                and not QtWidgets.QApplication.activePopupWidget():
            pos = event.globalPosition().toPoint()    # not obj: a press goes on to the parents of what ignores it
            if not any(w.rect().contains(w.mapFromGlobal(pos)) for w in (self, self.tabs)):
                self.shut()                    # the click still does what it does there
        elif kind == QtCore.QEvent.ZOrderChange and self.isVisible() \
                and obj.metaObject().className() == "Gui::OverlayTabWidget":
            self.raise_()                      # FreeCAD raises its floating panels now and then
        return False

    def escaped(self, event):
        """Close for Escape, and keep the key from everything else until it is up: a held one repeats."""
        if self.escape:
            if event.type() == QtCore.QEvent.KeyRelease and not event.isAutoRepeat():
                self.escape = False
                self.listen(self.isVisible())
            return True
        if event.type() == QtCore.QEvent.KeyRelease or not self.isVisible() \
                or QtWidgets.QApplication.activePopupWidget() or QtWidgets.QApplication.activeModalWidget():
            return False                       # a menu or a dialog closes first
        event.accept()
        self.escape = True
        self.shut()
        return True


WHEEL_STEP = 120                               # in Qt's units


class TabsEdge(QtWidgets.QWidget):
    """Hides a tab that is only partly in view. It takes the clicks there, but leaves the wheel to the tabs."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("RibbonTabsEdge")
        self.setAttribute(Qt.WA_StyledBackground)

    def mousePressEvent(self, event):
        event.accept()


class WorkbenchTabs(QtWidgets.QTabBar):
    """A tab bar that asks for room again whenever its tabs change width.

    The current tab is bold, so the total width depends on which one it is. Qt keeps the old width
    and cuts the last tab instead.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.currentChanged.connect(self.remeasure)
        self.turned = 0                        # parts of a wheel step
        self.edges = TabsEdge(self), TabsEdge(self)

    def remeasure(self, *_):
        self.updateGeometry()

    def paintEvent(self, event):
        self.cover()                           # Qt says nothing when it scrolls, but always paints
        super().paintEvent(event)

    def cover(self):
        """Show only whole tabs, or what there is if not even one fits."""
        start, end = 0, self.width()
        arrows = [b.geometry() for b in self.findChildren(QtWidgets.QToolButton) if b.isVisible()]
        if arrows and self.isRightToLeft():
            start = max(a.right() + 1 for a in arrows)
        elif arrows:
            end = min(a.left() for a in arrows)
        # Qt can leave out a pixel at either side, which is empty anyway
        whole = [r for r in map(self.tabRect, range(self.count())) if r.left() >= start - 1 and r.right() <= end]
        gaps = (0, 0), (0, 0)
        if arrows and whole:
            first, last = min(r.left() for r in whole), max(r.right() for r in whole) + 1
            gaps = (start, first), (last, end)
        for edge, (left, right) in zip(self.edges, gaps, strict=False):
            place = QtCore.QRect(left, 0, max(right - left, 0), self.height())
            if edge.geometry() != place:
                edge.setGeometry(place)
            edge.setVisible(not place.isEmpty())

    def wheelEvent(self, event):
        """Scroll the tabs, if they don't all fit. Qt would mark the next tab, but its workbench would not open."""
        delta = event.angleDelta()
        sideways = abs(delta.x()) > abs(delta.y())
        if sideways and event.device().capabilities() & QtGui.QInputDevice.Capability.PixelScroll:
            return super().wheelEvent(event)   # a touchpad: Qt scrolls smoothly and marks nothing
        event.accept()
        self.turned += delta.x() if sideways else delta.y()
        steps = int(self.turned / WHEEL_STEP)
        self.turned -= steps * WHEEL_STEP
        arrow = self.findChild(QtWidgets.QToolButton, "ScrollLeftButton" if steps > 0 else "ScrollRightButton")
        if arrow and arrow.isVisible():
            for _ in range(abs(steps)):
                arrow.click()

    def tabLayoutChange(self):
        super().tabLayoutChange()
        self.updateGeometry()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QtCore.QEvent.FontChange, QtCore.QEvent.StyleChange):
            self.updateGeometry()


# Groups whose entries are workbenches, which the search lists anyway, or files, macros and windows
NOT_LISTED = ("Std_Workbench", "Std_RecentFiles", "Std_RecentMacros", "Std_WindowsMenu")
MATCHED = Qt.UserRole + 1                      # what the search compares with the typed text


class CommandSearch(QtWidgets.QLineEdit):
    """Finds and runs any loaded command, or opens a workbench.

    Escape and Return give the focus back to where it was, but only once the key is up. A held key repeats, and would
    go on to cancel a drawing or to accept a tool.
    """

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("RibbonSearch")
        self.before = self.held = self.chosen = None    # the last focus, the key that is down, and what it picked
        self.name_texts()
        self.setClearButtonEnabled(True)
        self.setFixedWidth(220)
        self.model = QtGui.QStandardItemModel(self)
        c = QtWidgets.QCompleter(self.model, self)
        c.setCompletionRole(MATCHED)
        c.setFilterMode(Qt.MatchContains)
        c.setCaseSensitivity(Qt.CaseInsensitive)
        c.setMaxVisibleItems(12)
        c.popup().setMinimumWidth(340)
        c.popup().setObjectName("RibbonSearchPopup")
        c.activated[QtCore.QModelIndex].connect(self.picked)
        self.setCompleter(c)
        self.returnPressed.connect(self.first)
        self.textEdited.connect(self.explain)  # comes before Qt opens the list
        c.popup().installEventFilter(self)
        QtWidgets.QApplication.instance().focusChanged.connect(self.remember)

    def name_texts(self):
        self.setPlaceholderText(translate("Blueslate", "Search commands  {key}").format(key="Ctrl+K"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QtCore.QEvent.LanguageChange:
            self.name_texts()

    def remember(self, old, new):
        if new is self and old:                # none when the whole window gets the focus back
            self.before = old

    def focusInEvent(self, event):
        if event.reason() != Qt.PopupFocusReason:
            self.held = self.chosen = None
            self.reload()
        super().focusInEvent(event)

    def event(self, event):
        kinds = QtCore.QEvent.ShortcutOverride, QtCore.QEvent.KeyPress, QtCore.QEvent.KeyRelease
        if event.type() not in kinds or event.key() not in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            return super().event(event)
        if event.type() == QtCore.QEvent.KeyRelease:
            self.released(event)
        elif event.type() == QtCore.QEvent.KeyPress and not event.isAutoRepeat() and self.held is None:
            self.held = event.key()
            if self.held != Qt.Key_Escape:
                return super().event(event)
            self.completer().popup().hide()
        event.accept()
        return True

    def eventFilter(self, popup, event):
        if event.type() == QtCore.QEvent.KeyRelease:
            self.released(event)               # the list was still open when the key went down
        return super().eventFilter(popup, event)

    def released(self, event):
        if event.key() != self.held or event.isAutoRepeat():
            return
        chosen, self.held, self.chosen = self.chosen, None, None
        if event.key() == Qt.Key_Escape:
            self.leave()
        elif chosen:
            QtCore.QTimer.singleShot(0, lambda: self.run(chosen))

    def leave(self):
        """Empty the search and give the focus back. A field selects its text, so that typing replaces it."""
        self.clear()
        try:
            if self.before and self.before.isVisible():
                self.before.setFocus(Qt.ShortcutFocusReason)
        except RuntimeError:                   # deleted in the meantime
            pass
        if self.hasFocus():
            self.clearFocus()

    def reload(self):
        self.model.clear()
        rows, groups, listed = [], [], set()   # each row: (order in the list, text, key, enabled)
        for key, wb in Gui.listWorkbenches().items():
            if key != "NoneWorkbench":
                text = translate("Blueslate", "Open workbench: {name}").format(name=getattr(wb, "MenuText", key))
                rows.append(((text.lower(), 0), text, "wb:" + key, True))
        for name in Gui.listCommands():
            try:
                cmd = Gui.Command.get(name)
                # Read the state FreeCAD already keeps on the action. Calling isActive() on every
                # command crashes FreeCAD 26.3.
                actions = cmd.getAction()
                text = command_title(name)
                source = f"   ({name.split('_')[0]})"
                if text and len(actions) > 1:
                    groups.append((name, text, source, actions))
                elif text and actions:
                    rows.append(((text.lower(), 0), text + source, "cmd:" + name, actions[0].isEnabled()))
                    listed.add((text, source, actions[0].toolTip()))
            except RuntimeError:               # Qt has deleted the action, such as with its menu
                continue
        # Running a group itself would always take its first entry, so list the entries instead. Leave out those that
        # are listed as a command of their own. Different commands can share a name, but not the tooltip as well.
        for name, text, source, actions in groups:
            if name in NOT_LISTED:
                continue
            for i, action in enumerate(actions):
                entry = clean(action.text())
                if entry and action.isVisible() and (entry, source, action.toolTip()) not in listed:
                    title = entry if name in MISNAMED else f"{text}: {entry}"
                    order = (title.lower(), 0) if name in MISNAMED else (text.lower(), i)
                    rows.append((order, title + source, f"entry:{i}:{name}", action.isEnabled()))
        for _, text, key, active in sorted(rows, key=lambda r: (not r[3], r[0])):
            item = QtGui.QStandardItem(text)
            item.setData(key, Qt.UserRole)
            item.setData(text, MATCHED)
            item.setEnabled(bool(active))
            self.model.appendRow(item)
        self.note = QtGui.QStandardItem(translate("Blueslate", "No match in the workbenches opened so far"))
        self.note.setEnabled(False)
        # the grey of "More" beside it, because the grey of a disabled command is too faint to read a sentence in
        more = self.parent().findChild(QtWidgets.QToolButton, "RibbonMore")
        self.note.setForeground(more.palette().color(QtGui.QPalette.ButtonText))
        self.model.appendRow(self.note)

    def explain(self, text):
        """Without a match, list a note that says why. FreeCAD knows a workbench's commands only once it was opened."""
        self.note.setData("", MATCHED)
        self.completer().setCompletionPrefix(text)
        if text and not self.completer().completionCount():
            self.note.setData(text, MATCHED)   # so that the note is the one match

    def first(self):
        index = self.completer().popup().currentIndex()
        if not index.isValid():
            index = self.completer().completionModel().index(0, 0)
        if self.text() and index.isValid() and index.flags() & Qt.ItemIsEnabled:
            self.picked(index)

    def picked(self, index):
        key = index.data(Qt.UserRole)
        if self.held is None:
            QtCore.QTimer.singleShot(0, lambda: self.run(key))
        else:
            self.chosen = key

    def run(self, key):
        if not self.text():                    # Return and the popup can both report one pick
            return
        self.leave()                           # first, so that what the command opens can take the focus
        kind, name = key.split(":", 1)
        if kind == "wb":
            Gui.activateWorkbench(name)
            return
        if kind == "entry":
            index, name = name.split(":", 1)
            Gui.Command.get(name).getAction()[int(index)].trigger()
            return
        # `runCommand` always tells a switch to turn off, and leaves its tick as it was. Click its action instead.
        actions = Gui.Command.get(name).getAction()
        if len(actions) == 1 and actions[0].isCheckable():
            actions[0].trigger()
        else:
            Gui.runCommand(name)


class Ribbon(QtCore.QObject):
    def __init__(self):
        self.mw = Gui.getMainWindow()
        super().__init__(self.mw)
        self.bar = None
        self.watched = []
        self.early = []                        # squeezed before `refresh` has seen them
        self.timer = QtCore.QTimer(self, singleShot=True, interval=30)
        self.timer.timeout.connect(self.refresh)
        self.changed = False                   # the workbench, since the last layout
        self.row_timer = QtCore.QTimer(self, singleShot=True, interval=0)
        self.row_timer.timeout.connect(self.keep_row)
        self.mw.workbenchActivated.connect(self.on_workbench)
        self.mw.iconSizeChanged.connect(self.on_workbench)

    # switching on and off ---------------------------------------------------
    def set_active(self, on):
        if on and not self.bar:
            self.build()
            self.refresh()
        elif not on and self.bar:
            self.mw.removeEventFilter(self)
            for tb in self.watched + self.early:
                try:
                    tb.removeEventFilter(self)
                    tb.setMaximumSize(UNLIMITED, UNLIMITED)
                except RuntimeError:
                    pass
            self.watched, self.early = [], []
            self.drop.escape = False
            self.drop.shut()
            self.drop.deleteLater()
            self.mw.removeToolBar(self.bar)
            self.bar.deleteLater()
            self.bar = None
            self.set_document_tabs(QtWidgets.QTabWidget.South)

    def set_document_tabs(self, side):
        mdi = self.mw.findChild(QtWidgets.QMdiArea)
        if not mdi or mdi.tabPosition() == side:
            return
        # FreeCAD asks the tab bar itself for close buttons. Qt forgets that when it moves the tabs.
        tabs = mdi.findChild(QtWidgets.QTabBar)
        closable = bool(tabs) and tabs.tabsClosable()
        mdi.setTabPosition(side)
        if tabs:
            tabs.setTabsClosable(closable)

    def place_document_tabs(self):
        """Above the view, unless a panel floating at the left or top would cover them."""
        found = overlays(self.mw)
        covered = any(found[name].count() for name in ("OverlayLeft", "OverlayTop") if name in found)
        self.set_document_tabs(QtWidgets.QTabWidget.South if covered else QtWidgets.QTabWidget.North)

    def build(self):
        self.bar = QtWidgets.QToolBar(translate("Blueslate", "Ribbon"), self.mw)
        self.bar.setObjectName("BlueslateRibbon")
        self.bar.setMovable(False)
        self.bar.setContextMenuPolicy(Qt.PreventContextMenu)
        self.bar.toggleViewAction().setVisible(False)
        body = QtWidgets.QWidget(self.bar)
        body.setObjectName("RibbonBody")
        body.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        col = QtWidgets.QVBoxLayout(body)
        col.setContentsMargins(4, 2, 6, 2)
        col.setSpacing(2)
        top = QtWidgets.QHBoxLayout()
        top.setSpacing(4)
        self.quick = QtWidgets.QHBoxLayout()
        self.quick.setSpacing(1)
        top.addLayout(self.quick)
        self.tabs = WorkbenchTabs(body)
        self.tabs.setObjectName("RibbonTabs")
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setFocusPolicy(Qt.NoFocus)
        self.tabs.setSizePolicy(QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Fixed)
        self.tabs.tabBarClicked.connect(self.open_tab)
        top.addWidget(self.tabs)
        more = self.more = QtWidgets.QToolButton(body)
        more.setObjectName("RibbonMore")
        self.name_texts()
        more.setAutoRaise(True)
        more.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        self.more_menu = QtWidgets.QMenu(more)
        self.more_menu.aboutToShow.connect(self.fill_more)
        more.setMenu(self.more_menu)
        top.addWidget(more)
        top.addStretch(1)
        self.search = CommandSearch(body)
        top.addWidget(self.search)
        shortcut = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+K"), self.bar)
        shortcut.activated.connect(self.find)
        self.groups = Groups(body)
        self.column = col
        col.addLayout(top)
        col.addWidget(self.groups)
        self.drop = Drop(self.mw, self.bar, self.tabs)
        self.opening = None                    # the workbench whose groups open once they are there
        self.bar.addWidget(body)
        self.place_bar()
        self.bar.show()
        self.mw.installEventFilter(self)
        self.place_document_tabs()

    def name_texts(self):
        self.more.setText(translate("Blueslate", "More"))
        self.more.setToolTip(translate("Blueslate", "All workbenches"))

    def place_bar(self):
        """Give the ribbon a row of its own, before FreeCAD's first toolbar."""
        first = next((t for t in self.native()), None)
        if first:
            self.mw.insertToolBar(first, self.bar)
            self.mw.insertToolBarBreak(self.bar)
            self.mw.insertToolBarBreak(first)
        else:
            self.mw.addToolBar(Qt.TopToolBarArea, self.bar)

    def keep_row(self):
        """Once a toolbar was moved, FreeCAD's Tux module adds them all again whenever that workbench opens, and at
        start-up. It doesn't know the ribbon and puts it at the end of the last row."""
        if not self.bar or QtWidgets.QApplication.mouseButtons():    # a toolbar may be on its way
            return
        row = self.bar.geometry()
        # A squeezed toolbar has no height and lies in the middle of its row
        if any(t.isVisible() and row.top() < t.geometry().center().y() < row.bottom() for t in self.native()):
            self.place_bar()

    def find(self):
        self.drop.shut()
        self.search.setFocus(Qt.ShortcutFocusReason)

    def place_groups(self):
        """In the ribbon, or in the drop-down when it shows only its tabs."""
        inside = self.groups.parentWidget() is self.drop
        if (_form == TABS) != inside:
            self.drop.shut()
            (self.drop.row if _form == TABS else self.column).addWidget(self.groups)
            self.groups.show()
        if _form == TABS:
            self.drop.place()

    # content ----------------------------------------------------------------
    def native(self):
        """FreeCAD's toolbars along the top edge. Ones the user moved elsewhere stay as they are."""
        return [t for t in self.mw.findChildren(QtWidgets.QToolBar, options=Qt.FindDirectChildrenOnly)
                if t is not self.bar and t.objectName() and not t.isFloating()
                and self.mw.toolBarArea(t) == Qt.TopToolBarArea]

    def on_workbench(self, *_):
        if self.bar:
            self.timer.start()
            self.changed = True

    def eventFilter(self, obj, event):
        if obj is self.mw:
            # A toolbar that FreeCAD just made. Squeeze it before it is drawn, or it flashes under the ribbon.
            # Not at ChildAdded: its C++ object is still being built then.
            if event.type() == QtCore.QEvent.ChildPolished and isinstance(event.child(), QtWidgets.QToolBar):
                tb = event.child()
                if tb is not self.bar and tb not in self.watched and tb not in self.early and not self.has_widgets(tb):
                    self.early.append(tb)
                    tb.setMaximumSize(0, 0)
                    self.timer.start()
            elif event.type() == QtCore.QEvent.LayoutRequest:
                if self.changed:
                    # Qt can't tell whether hidden toolbars share the ribbon's row. So place it every time, before
                    # the toolbars of the new workbench are drawn there.
                    self.changed = False
                    self.place_bar()
                self.row_timer.start()
            elif event.type() == QtCore.QEvent.Resize and self.drop.isVisible():
                self.drop.place()
            elif event.type() == QtCore.QEvent.LanguageChange:
                self.name_texts()
                self.timer.start()             # FreeCAD names its toolbars again right after this
            return False
        if event.type() in (QtCore.QEvent.ShowToParent, QtCore.QEvent.HideToParent,
                            QtCore.QEvent.ActionAdded, QtCore.QEvent.ActionRemoved):
            self.timer.start()
        return False

    @staticmethod
    def has_widgets(tb):
        """Toolbars holding fields or custom buttons (the Draft tray) can't be mirrored: keep them."""
        return tb.objectName() not in IGNORED and any(
            isinstance(a, QtWidgets.QWidgetAction) and a.isVisible() for a in tb.actions())

    @staticmethod
    def entries(tb):
        found = []
        for a in tb.actions():
            w = tb.widgetForAction(a)
            if a.isSeparator() or not a.isVisible() or not isinstance(w, QtWidgets.QToolButton):
                continue
            found.append((a, w.menu()))
        return found

    def refresh(self):
        """Show what FreeCAD's toolbars have now."""
        if not self.bar:
            return
        workbench = getattr(Gui.activeWorkbench(), "MenuText", "")
        bars = self.native()
        self.release_early(bars)
        self.squeeze(bars)
        shown = {tb.objectName(): tb for tb in bars if not tb.isHidden() and not self.has_widgets(tb)}
        self.fill_quick(shown)
        specs = self.specs(shown, workbench)
        self.place_groups()
        self.groups.fill(specs)
        if _form == TABS:
            self.fit_drop()
        self.fill_tabs()
        self.open_awaited()

    def release_early(self, bars):
        """Give those their size back that were squeezed too early."""
        for tb in self.early:                  # the user keeps this one at another edge, or it floats
            if tb not in bars:
                try:
                    tb.setMaximumSize(UNLIMITED, UNLIMITED)
                except RuntimeError:
                    pass
        self.early = []

    def squeeze(self, bars):
        """Leave no room to the toolbars that the ribbon shows, and watch them."""
        for tb in bars:
            if tb not in self.watched:
                tb.installEventFilter(self)
                self.watched.append(tb)
            size = UNLIMITED if self.has_widgets(tb) else 0
            if tb.maximumHeight() != size:
                tb.setMaximumSize(size, size)

    def fill_quick(self, shown):
        """The small buttons left of the tabs."""
        while self.quick.count():
            w = self.quick.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for key in QUICK:
            if key in shown:
                for action, menu in self.entries(shown[key]):
                    self.quick.addWidget(CommandButton(action, menu, False, self.bar, toolbar_size()))

    def specs(self, shown, workbench):
        """(title, entries) of each group, from left to right."""
        order = [k for k in shown if k not in QUICK + IGNORED + LAST] + [k for k in LAST if k in shown]
        found = [(group_title(key, shown[key].windowTitle(), workbench, texts.group_name),
                  self.in_order(self.entries(shown[key]))) for key in order]
        return [(title, entries) for title, entries in found if entries]

    @staticmethod
    def in_order(entries):
        """The first of a group get the large buttons. FreeCAD lists all that adds material first, so that Pocket, as
        much in use as Pad, would never have one.
        """
        return put_behind(entries, lambda entry: entry[0].data(), "PartDesign_Pocket", "PartDesign_Pad")

    def fit_drop(self):
        """The groups are new, so the drop-down needs another size, and each button has to close it."""
        self.drop.place()
        for b in self.groups.findChildren(QtWidgets.QToolButton):
            b.triggered.connect(self.drop.shut)    # from its menu
            if isinstance(b, CommandButton):
                b.clicked.connect(self.drop.shut)

    def open_awaited(self):
        """Open the groups of a workbench that was chosen with a click on its tab, now that they are there."""
        if self.opening and self.opening == Gui.activeWorkbench().name():
            self.opening = None
            if _form == TABS:
                self.drop.open()

    def fill_tabs(self):
        names = workbenches()
        active = Gui.activeWorkbench().name()
        keys = [k for k in prefs.names("Tabs") if k in names]
        if active in names and active not in keys:
            keys.append(active)
        if keys != [self.tabs.tabData(i) for i in range(self.tabs.count())]:
            while self.tabs.count():
                self.tabs.removeTab(0)
            for k in keys:
                self.tabs.setTabData(self.tabs.addTab(names[k]), k)
        if active in keys:
            self.tabs.setCurrentIndex(keys.index(active))

    def fill_more(self):
        self.more_menu.clear()
        for key, text in sorted(workbenches().items(), key=lambda i: i[1].lower()):
            self.more_menu.addAction(text).triggered.connect(lambda *_, k=key: Gui.activateWorkbench(k))

    def open_tab(self, index):
        if index >= 0:
            key = self.tabs.tabData(index)
            if _form == TABS:
                if key == Gui.activeWorkbench().name():
                    return self.drop.shut() if self.drop.isVisible() else self.drop.open()
                self.opening = key
            QtCore.QTimer.singleShot(0, lambda: self.activate(key))

    def activate(self, key):
        try:
            Gui.activateWorkbench(key)
        finally:
            if Gui.activeWorkbench().name() != key:
                self.opening = None            # it could not be loaded


_ribbon = None
_titles = None
_form = FULL


def dropped():
    """Whether the groups are open over the view."""
    return bool(_ribbon and _ribbon.bar and _ribbon.drop.isVisible())


def shut_groups():
    if dropped():
        _ribbon.drop.shut()


def place_document_tabs():
    """Keep them where the ribbon has them, if it is shown."""
    if _ribbon and _ribbon.bar:
        _ribbon.place_document_tabs()


def set_form(form):
    """How much of the ribbon to show: FULL, ROW or TABS. compact.py decides when."""
    global _form
    if form != _form:
        _form = form
        if _ribbon:
            _ribbon.refresh()


def update():
    """Show the ribbon when it is wanted and a Blueslate theme is active."""
    global _ribbon
    on = prefs.themed() and prefs.read("Ribbon")
    if _ribbon is None and on:
        _ribbon = Ribbon()
    if _ribbon:
        _ribbon.set_active(on)


def changed():
    """The switch or the tabs were changed."""
    update()
    if _ribbon and _ribbon.bar:
        _ribbon.fill_tabs()
