# SPDX-License-Identifier: LGPL-2.1-or-later
"""The header of the feature tree: the names of its tabs, the search field with its count, and the buttons.

It only shows them. The panel decides what a click does.
"""
import FreeCAD as App
from PySide import QtCore, QtWidgets

Qt = QtCore.Qt
translate = App.Qt.translate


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


class Header(QtWidgets.QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.filter = Search(self)
        self.filter.setClearButtonEnabled(True)
        self.filter.hide()
        self.tabs = QtWidgets.QTabBar(self)
        self.tabs.setObjectName("FeatureTreeTabs")
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.addTab("")
        self.tabs.addTab("")
        self.tabs.setElideMode(Qt.ElideRight)
        self.tabs.setUsesScrollButtons(False)
        self.tabs.hide()
        self.title = QtWidgets.QLabel(self)
        self.title.setObjectName("FeatureTreeTitle")
        self.search = self.header_button("Search", checkable=True)
        self.more = self.header_button("More")
        self.arrow = self.header_button("Arrow", checkable=True)
        self.count = QtWidgets.QLabel(self)
        self.count.setObjectName("FeatureTreeCount")
        self.count.hide()
        self.name_texts()
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.tabs)
        row.addWidget(self.title)
        row.addWidget(self.filter, 1000)
        row.addWidget(self.count)
        row.addStretch(1)
        for b in (self.search, self.more, self.arrow):
            row.addWidget(b)

    def header_button(self, name, checkable=False):
        b = QtWidgets.QToolButton(self)
        b.setObjectName("FeatureTree" + name)
        b.setCheckable(checkable)
        b.setAutoRaise(True)
        b.setFocusPolicy(Qt.NoFocus)
        b.setFixedSize(24, 24)
        return b

    def name_texts(self):
        self.filter.setPlaceholderText(translate("Blueslate", "Filter"))
        self.tabs.setTabText(0, translate("Blueslate", "Features"))
        self.tabs.setTabText(1, translate("Blueslate", "Properties"))
        self.title.setText(translate("Blueslate", "Features"))
        self.search.setToolTip(translate("Blueslate", "Find a feature by its name"))
        self.more.setToolTip(translate("Blueslate", "More"))
        self.name_arrow()

    def name_arrow(self):
        self.arrow.setToolTip(translate("Blueslate", "Expand") if self.arrow.isChecked()
                              else translate("Blueslate", "Collapse"))

    def fit(self, has_tabs, width):
        """The search field takes the place of the names.

        In a narrow panel the names matter more: search and the arrow move into the More menu.
        """
        searching = self.search.isChecked()
        names = self.tabs if has_tabs else self.title
        self.tabs.setVisible(names is self.tabs and not searching)
        self.title.setVisible(names is self.title and not searching)
        self.count.setVisible(searching and bool(self.filter.text()))
        # the tree stays in its place when the field replaces the names
        self.setFixedHeight(max(26, self.tabs.sizeHint().height(), self.filter.sizeHint().height()))
        room = width - 12 - names.sizeHint().width()
        for b in (self.search, self.arrow):
            b.setVisible(room >= 72)

    def add_hidden_buttons(self, menu):
        """The entries for the buttons that a narrow panel has no room for."""
        if self.search.isHidden():
            menu.addAction(translate("Blueslate", "Close Search") if self.search.isChecked()
                           else translate("Blueslate", "Search"), self.search.toggle)
            menu.addAction(translate("Blueslate", "Expand Panel") if self.arrow.isChecked()
                           else translate("Blueslate", "Collapse Panel"), self.arrow.toggle)
            menu.addSeparator()

    def show_found(self, found, width, filtering):
        """How many rows the filter has found."""
        text = translate("Blueslate", "%n found", "", found)
        self.count.setText(str(found) if width < 260 else text)
        self.count.setToolTip(text)
        self.count.setVisible(self.search.isChecked() and filtering)
