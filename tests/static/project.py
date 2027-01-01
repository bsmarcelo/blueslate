# SPDX-License-Identifier: LGPL-2.1-or-later
"""What the static tests share."""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKIP = {".git", ".cache", "output", "__pycache__"}
THEMES = ("Blueslate Dark", "Blueslate Light")
PACKAGE = ROOT / "freecad" / "Blueslate"


def module(name):
    """A module of the add-on that needs no FreeCAD. Loaded from its file, because `import freecad` finds FreeCAD's own
    package where FreeCAD is installed for Python."""
    spec = importlib.util.spec_from_file_location(name, PACKAGE / f"{name}.py")
    sys.modules[name] = importlib.util.module_from_spec(spec)   # its classes look it up there
    spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


def files(*suffixes):
    """Every project file with one of these suffixes."""
    return sorted(p for p in ROOT.rglob("*")
                  if p.suffix in suffixes and p.is_file() and not SKIP & set(p.relative_to(ROOT).parts))


def name(path):
    return path.relative_to(ROOT).as_posix()


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")
