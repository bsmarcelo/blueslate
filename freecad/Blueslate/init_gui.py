# SPDX-License-Identifier: LGPL-2.1-or-later
"""Start Blueslate. FreeCAD imports this once the interface is there, after the InitGui.py of every add-on."""
import traceback

import FreeCAD as App

try:
    from . import blueslate_start
    blueslate_start.run()
except Exception:                              # FreeCAD says nothing at all if a module is missing
    App.Console.PrintError(f"Blueslate could not start.\n{traceback.format_exc()}")
