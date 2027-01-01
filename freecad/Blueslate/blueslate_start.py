# SPDX-License-Identifier: LGPL-2.1-or-later
"""Start Blueslate, and keep FreeCAD's icon folder in step with the active theme.

The features are loaded only when a Blueslate theme is active or gets chosen, each one separately, so that one that
fails leaves the others working. Under a stock theme only the commands, the menu and what has to be cleaned up run.

FreeCAD reads the icon folder at start-up, so icons change at the next restart.
"""
import importlib
import os
import pathlib
import sys
import traceback

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore

from . import blueslate_prefs as prefs

translate = App.Qt.translate

# When update() of each feature runs, in ms after the start and after a change of theme. None is not at all.
# The panels wait for the feature tree, and compact mode for the ribbon and the panels.
FEATURES = {
    "blueslate_ribbon": (0, 200),
    "blueslate_tree": (0, 200),
    "blueslate_reorder": (None, None),
    "blueslate_zoom": (0, 200),
    "blueslate_panels": (50, 250),
    "blueslate_shortcuts": (0, 200),
    "blueslate_compact": (100, 300),
    "blueslate_selection": (0, 200),
    "blueslate_settings": (None, 200),
}
# What they note in Mod/Blueslate to give it back later, also after a crash or a change of theme in between
NOTES = {"blueslate_panels": ("HiddenPanels",),
         "blueslate_compact": ("CompactOverlayLeft", "CompactOverlayRight", "CollapsedOverlayLeft",
                               "CollapsedOverlayRight")}
# The add-on's folder can have any name. abspath keeps a symbolic link in Mod as it is.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_failed = set()                                # names of modules, each of which is reported once


# loading ---------------------------------------------------------------------
def load(name):
    """The module, or None if it or one that it needs can't be loaded."""
    if name in _failed:
        return None
    try:
        return importlib.import_module("." + name, __package__)
    except Exception as error:                 # a module can fail in any way, and the others must still work
        source = source_of(error) or name
        if source not in _failed:
            _failed.add(source)
            App.Console.PrintError(f"Blueslate: {source} could not be loaded.\n{traceback.format_exc()}")
        if source != name:
            _failed.add(name)
            App.Console.PrintError(f"Blueslate: {name} is off, because it needs {source}.\n")
        return None


def source_of(error):
    """The module of Blueslate that an import failed in. It can be one that the imported module needs."""
    files = [f.filename for f in traceback.extract_tb(error.__traceback__) if f.name == "<module>"]
    if isinstance(error, SyntaxError):         # its file has not started to run
        files.append(error.filename)
    names = [pathlib.Path(f).stem for f in files if f]
    return next((n for n in reversed(names) if n.startswith("blueslate_")), None)


def noted(name):
    """Whether a feature still has something to give back from an earlier session."""
    stored = {entry for _, entry, value in prefs.PARAM.GetContents() or [] if value}
    return any(key in stored for key in NOTES.get(name, ()))


def refresh(name):
    """Bring a feature in step with the theme. Under a stock theme, only one that runs or has something to give back."""
    module = load(name) if prefs.themed() or noted(name) else sys.modules.get(f"{__package__}.{name}")
    if module:
        module.update()


def refresh_all(change):
    """After the start, or after a change of theme."""
    for name, delays in FEATURES.items():
        if delays[change] is not None:
            QtCore.QTimer.singleShot(delays[change], lambda n=name: refresh(n))


# the theme -------------------------------------------------------------------
def sync_icons():
    """Return True when the icon setting had to change."""
    icons, saved = prefs.group("Bitmaps/ExternalTheme"), prefs.PARAM
    folder = os.path.join(ROOT, prefs.theme(), "icons").replace("\\", "/")
    path = icons.GetString("Path", "")
    ours = saved.GetBool("Active", False)
    if prefs.themed() and os.path.isdir(folder):
        if path == folder and icons.GetBool("Enabled", False):
            return False
        if not ours:
            saved.SetString("PreviousPath", path)
            saved.SetBool("PreviousEnabled", icons.GetBool("Enabled", False))
            saved.SetBool("PreviousPreferExternal", icons.GetBool("PreferExternal", True))
        saved.SetBool("Active", True)
        icons.SetString("Path", folder)
        icons.SetBool("PreferExternal", True)
        icons.SetBool("Enabled", True)
        return True
    if ours:
        icons.SetString("Path", saved.GetString("PreviousPath", ""))
        icons.SetBool("Enabled", saved.GetBool("PreviousEnabled", False))
        icons.SetBool("PreferExternal", saved.GetBool("PreviousPreferExternal", True))
        saved.SetBool("Active", False)
        return True
    return False


def keep_stylesheet():
    """A preference pack saved under one of FreeCAD's themes brings FreeCAD's stylesheet and leaves the theme on.
    Blueslate's is the same with the rules for the ribbon and the tree added, so put it back. A stylesheet of the
    user's own stays."""
    if prefs.themed() and prefs.WINDOW.GetString("StyleSheet", "") in ("", "FreeCAD.qss"):
        prefs.WINDOW.SetString("StyleSheet", "Blueslate.qss")


def notify():
    text = translate("Blueslate", "Restart FreeCAD to switch the icons to the new theme.")
    App.Console.PrintNotification("Blueslate", text + "\n")


class ThemeObserver:
    def onChange(self, group, name):
        if name in ("Theme", b"Theme", "StyleSheet", b"StyleSheet"):
            QtCore.QTimer.singleShot(200, keep_stylesheet)    # a theme sets one after the other
        if name in ("Theme", b"Theme"):
            if sync_icons():
                notify()
            refresh_all(1)
            QtCore.QTimer.singleShot(200, refresh_cube)


def refresh_cube():
    cube = load("blueslate_cube")              # needs nothing but the preferences, so load it under any theme
    if cube:
        cube.update()


# the start -------------------------------------------------------------------
def run():
    texts = load("blueslate_text")             # first, because FreeCAD translates each command when it is shown
    if texts:
        texts.start(ROOT)
    observer = ThemeObserver()
    prefs.WINDOW.Attach(observer)
    Gui._blueslate_theme_observer = (prefs.WINDOW, observer)  # keep both alive
    if sync_icons():
        notify()
    keep_stylesheet()
    for name in ("blueslate_commands", "blueslate_menu"):
        module = load(name)
        if module:
            module.register()
    if prefs.themed():
        for name in FEATURES:
            load(name)
    else:
        refresh_cube()                         # FreeCAD closed right after the change of theme
    refresh_all(0)
