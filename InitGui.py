# SPDX-License-Identifier: LGPL-2.1-or-later
"""Start the ribbon, feature tree, reordering, smooth zoom, panel handling, shortcut box, compact mode,
selection toolbar and settings page, and keep FreeCAD's icon folder in step with the active Blueslate theme.

FreeCAD reads the icon folder at start-up, so icons change at the next restart.
"""


def _blueslate_setup():
    import os
    import FreeCAD as App
    import FreeCADGui as Gui
    from PySide import QtCore
    import blueslate_ribbon
    import blueslate_tree
    import blueslate_reorder
    import blueslate_zoom
    import blueslate_panels
    import blueslate_shortcuts
    import blueslate_compact
    import blueslate_cube
    import blueslate_selection
    import blueslate_settings
    import blueslate_menu

    prefs = "User parameter:BaseApp/Preferences/"
    window = App.ParamGet(prefs + "MainWindow")
    icons = App.ParamGet(prefs + "Bitmaps/ExternalTheme")
    saved = App.ParamGet(prefs + "Mod/Blueslate")
    # The folder can have any name. FreeCAD runs this file with exec, so ask an imported module where it
    # is. abspath keeps a symbolic link in Mod as it is.
    root = os.path.dirname(os.path.abspath(blueslate_ribbon.__file__))

    def sync():
        """Return True when the icon setting had to change."""
        theme = window.GetString("Theme", "")
        folder = os.path.join(root, theme, "icons").replace("\\", "/")
        path = icons.GetString("Path", "")
        ours = saved.GetBool("Active", False)
        if theme.startswith("Blueslate ") and os.path.isdir(folder):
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
        if window.GetString("Theme", "").startswith("Blueslate ") \
                and window.GetString("StyleSheet", "") in ("", "FreeCAD.qss"):
            window.SetString("StyleSheet", "Blueslate.qss")

    def notify():
        App.Console.PrintNotification("Blueslate", "Restart FreeCAD to switch the icons to the new theme.\n")

    class ThemeObserver:
        def onChange(self, group, name):
            if name in ("Theme", b"Theme", "StyleSheet", b"StyleSheet"):
                QtCore.QTimer.singleShot(200, keep_stylesheet)    # a theme sets one after the other
            if name in ("Theme", b"Theme"):
                if sync():
                    notify()
                QtCore.QTimer.singleShot(200, blueslate_ribbon.update)
                QtCore.QTimer.singleShot(200, blueslate_tree.update)
                QtCore.QTimer.singleShot(200, blueslate_zoom.update)
                QtCore.QTimer.singleShot(250, blueslate_panels.update)
                QtCore.QTimer.singleShot(200, blueslate_shortcuts.update)
                QtCore.QTimer.singleShot(300, blueslate_compact.update)
                QtCore.QTimer.singleShot(200, blueslate_selection.update)
                QtCore.QTimer.singleShot(200, blueslate_cube.update)
                QtCore.QTimer.singleShot(200, blueslate_settings.update)

    observer = ThemeObserver()
    window.Attach(observer)
    Gui._blueslate_theme_observer = (window, observer)  # keep both alive
    if sync():
        notify()
    keep_stylesheet()
    blueslate_ribbon.register()
    blueslate_tree.register()
    blueslate_reorder.register()
    blueslate_zoom.register()
    blueslate_panels.register()
    blueslate_shortcuts.register()
    blueslate_compact.register()
    blueslate_cube.register()
    blueslate_selection.register()
    blueslate_settings.register()
    blueslate_menu.register()


_blueslate_setup()
del _blueslate_setup
