# SPDX-License-Identifier: LGPL-2.1-or-later
"""Blueslate's commands, for the View menu, the command search and the user's own keys.

They exist under any theme, so that the menu and the keys stay the same, but work only under a Blueslate theme. The
features may not be loaded, so nothing here imports them.
"""
import sys

import FreeCAD as App
import FreeCADGui as Gui

from . import blueslate_prefs as prefs

# It only marks the texts: FreeCAD translates those of a command itself, and looks them up by the command's name
QT_TRANSLATE_NOOP = App.Qt.QT_TRANSLATE_NOOP


def run(module, function):
    """Returns what calls a function of a feature."""
    def call():
        found = sys.modules.get(f"{__package__}.{module}")
        if found:
            getattr(found, function)()
        else:
            App.Console.PrintWarning(f"Blueslate: this does nothing now, because {module} is not loaded.\n")
    return call


class Toggle:
    def __init__(self, text, tip, key, effect=None):
        self.text, self.tip, self.key, self.effect = text, tip, key, effect

    def GetResources(self):
        return {"MenuText": self.text, "ToolTip": self.tip, "Checkable": prefs.read(self.key)}

    def IsActive(self):
        return prefs.themed()                  # under a stock theme the change would show only after the next theme

    def Activated(self, state=0):
        prefs.write(self.key, bool(state))
        if self.effect:
            self.effect()


def tick(command, on):
    """Set the tick of a switch after its setting was changed elsewhere."""
    for action in Gui.Command.get("Blueslate_" + command).getAction():
        action.blockSignals(True)              # or FreeCAD runs the command, which stores the value again
        action.setChecked(on)
        action.blockSignals(False)


class CompactMode:
    """A submenu with the three choices."""

    def GetResources(self):
        return {"MenuText": QT_TRANSLATE_NOOP("Blueslate_CompactMode", "Compact Mode"),
                "ToolTip": QT_TRANSLATE_NOOP("Blueslate_CompactMode", "Narrows the ribbon and the floating panels")}

    def GetCommands(self):
        return tuple("Blueslate_Compact" + m for m in prefs.CHOICES["CompactMode"])


class Choice:
    """One of them. Its name is the stored value, and only what it shows is translated."""
    TEXTS = {
        "Automatic": (
            QT_TRANSLATE_NOOP("Blueslate_CompactAutomatic", "Automatic"),
            QT_TRANSLATE_NOOP("Blueslate_CompactAutomatic",
                              "Compact mode in windows narrower than 1,100 or lower than 600 pixels")),
        "Always": (
            QT_TRANSLATE_NOOP("Blueslate_CompactAlways", "Always"),
            QT_TRANSLATE_NOOP("Blueslate_CompactAlways", "Compact mode in any window")),
        "Never": (
            QT_TRANSLATE_NOOP("Blueslate_CompactNever", "Never"),
            QT_TRANSLATE_NOOP("Blueslate_CompactNever", "No compact mode")),
    }

    def __init__(self, name):
        self.name = name

    def GetResources(self):
        text, tip = self.TEXTS[self.name]
        return {"MenuText": text, "ToolTip": tip,
                "Checkable": prefs.read("CompactMode") == self.name}

    def IsActive(self):
        return prefs.themed()

    def Activated(self, *_):
        prefs.write("CompactMode", self.name)
        run("blueslate_compact", "changed")()


class Settings:
    def GetResources(self):
        return {"MenuText": QT_TRANSLATE_NOOP("Blueslate_Settings", "Settings…"),
                "ToolTip": QT_TRANSLATE_NOOP("Blueslate_Settings", "All settings of the Blueslate interface")}

    def IsActive(self):
        return prefs.themed()

    def Activated(self, *_):
        run("blueslate_settings", "show")()


COMMANDS = {
    "ToggleRibbon": Toggle(
        QT_TRANSLATE_NOOP("Blueslate_ToggleRibbon", "Ribbon"),
        QT_TRANSLATE_NOOP("Blueslate_ToggleRibbon", "Shows the Blueslate ribbon instead of the toolbars"),
        "Ribbon", run("blueslate_ribbon", "update")),
    "ToggleFeatureTree": Toggle(
        QT_TRANSLATE_NOOP("Blueslate_ToggleFeatureTree", "Feature Tree"),
        QT_TRANSLATE_NOOP("Blueslate_ToggleFeatureTree", "Shows the Blueslate feature tree instead of FreeCAD's own"),
        "FeatureTree", run("blueslate_tree", "changed")),
    "ToggleReorder": Toggle(
        QT_TRANSLATE_NOOP("Blueslate_ToggleReorder", "Reorder by Dragging"),
        QT_TRANSLATE_NOOP("Blueslate_ToggleReorder", "Lets you drag features to another place in the feature tree"),
        "ReorderFeatures"),
    "OnePanel": Toggle(
        QT_TRANSLATE_NOOP("Blueslate_OnePanel", "One Panel at a Time"),
        QT_TRANSLATE_NOOP("Blueslate_OnePanel",
                          "Shows a tool's Tasks panel in place of the tree, and properties as a tab"),
        "OnePanel", run("blueslate_panels", "changed")),
    "FitFree": Toggle(
        QT_TRANSLATE_NOOP("Blueslate_FitFree", "Fit Beside Panels"),
        QT_TRANSLATE_NOOP("Blueslate_FitFree",
                          "Fits and keeps the model in the part of the view that panels leave free"),
        "FitFree"),
    "ToggleShortcutBox": Toggle(
        QT_TRANSLATE_NOOP("Blueslate_ToggleShortcutBox", "Shortcut Box"),
        QT_TRANSLATE_NOOP("Blueslate_ToggleShortcutBox",
                          "Opens common commands at the pointer with a key, Shift+S by default"),
        "ShortcutBox", run("blueslate_shortcuts", "update")),
    **{"Compact" + name: Choice(name) for name in prefs.CHOICES["CompactMode"]},
    "CompactMode": CompactMode(),              # after its members
    "CollapsePanels": Toggle(
        QT_TRANSLATE_NOOP("Blueslate_CollapsePanels", "Collapse Panels"),
        QT_TRANSLATE_NOOP("Blueslate_CollapsePanels",
                          "In compact mode, collapses side panels into a button when they leave too little room"),
        "CollapsePanels", run("blueslate_compact", "changed")),
    "ToggleSelectionToolbar": Toggle(
        QT_TRANSLATE_NOOP("Blueslate_ToggleSelectionToolbar", "Selection Toolbar"),
        QT_TRANSLATE_NOOP("Blueslate_ToggleSelectionToolbar",
                          "Shows common commands beside a clicked face, edge, plane or sketch"),
        "SelectionToolbar", run("blueslate_selection", "update")),
    "Settings": Settings(),
}


def register():
    for name, command in COMMANDS.items():
        Gui.addCommand("Blueslate_" + name, command)
