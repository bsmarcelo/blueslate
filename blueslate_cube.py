# SPDX-License-Identifier: LGPL-2.1-or-later
"""Give the user's own navigation cube back when they leave the Blueslate themes.

A theme's .cfg sets the cube's colours and opacity, and FreeCAD leaves them there under a theme that doesn't set them.
FreeCAD runs the theme's pre.FCMacro just before it applies the .cfg, which is the moment to save what was there.
"""
import blueslate_prefs as prefs

CUBE = prefs.group("NaviCube")
SAVED = prefs.PARAM
KEYS = {"BaseColor": "Unsigned", "EmphaseColor": "Unsigned", "HiliteColor": "Unsigned", "InactiveOpacity": "Int"}


def value(group, name, kind):
    """What is set, or None. FreeCAD chooses the text colour itself while none is set."""
    get = getattr(group, "Get" + kind)
    found = get(name, 0)
    return None if found == 0 and get(name, 1) == 1 else found


def put(group, name, kind, new):
    if new is None:
        getattr(group, "Rem" + kind)(name)
    else:
        getattr(group, "Set" + kind)(name, new)


def save():
    """Remember the cube, unless a Blueslate theme has set it already. Called by pre.FCMacro."""
    if SAVED.GetBool("CubeSaved", False):
        return
    for key, kind in KEYS.items():
        put(SAVED, "CubePrevious" + key, kind, value(CUBE, key, kind))
    SAVED.SetBool("CubeSaved", True)


def update():
    """After a change of theme: note what Blueslate set, or give back what was there before."""
    if not SAVED.GetBool("CubeSaved", False):
        return
    for key, kind in KEYS.items():
        now = value(CUBE, key, kind)
        if prefs.themed():
            put(SAVED, "CubeTheme" + key, kind, now)
            continue
        previous = value(SAVED, "CubePrevious" + key, kind)
        # without an own value, keep what the new theme has set
        if previous is not None or now == value(SAVED, "CubeTheme" + key, kind):
            put(CUBE, key, kind, previous)
        put(SAVED, "CubePrevious" + key, kind, None)
        put(SAVED, "CubeTheme" + key, kind, None)
    if not prefs.themed():
        SAVED.RemBool("CubeSaved")


def register():
    if not prefs.themed():                           # FreeCAD closed right after the change of theme
        update()
