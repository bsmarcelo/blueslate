# SPDX-License-Identifier: LGPL-2.1-or-later
"""Write the icons and stylesheets of both themes from FreeCAD's source.

python3 tools/build.py           regenerate Blueslate.qss and icons/ in both theme folders
python3 tools/build.py --check   compare them with a fresh build and change nothing
"""
import argparse
import pathlib
import re
import subprocess
import sys
import tempfile
import xml.parsers.expat

sys.dont_write_bytecode = True

import fetch_freecad  # noqa: E402
import icons  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
THEMES = ("Dark", "Light")
ICONS = 1483                                   # per theme; a different number means the sources changed
FROM_FREECAD = {"ThemeAccentColor1", "BackgroundColor"}


class BuildError(Exception):
    pass


def stylesheet(freecad):
    """FreeCAD's stylesheet, one newline, then Blueslate's part."""
    theirs = (freecad / "src" / "Gui" / "Stylesheets" / "FreeCAD.qss").read_text(encoding="utf-8")
    ours = (ROOT / "tools" / "overrides.qss").read_text(encoding="utf-8")
    return theirs + "\n" + ours


def check_parameters(qss):
    used = set(re.findall(r"@([A-Za-z0-9]+)", qss)) - FROM_FREECAD
    for theme in THEMES:
        name = f"Blueslate {theme}"
        text = (ROOT / name / "parameters" / f"{name}.yaml").read_text(encoding="utf-8")
        missing = sorted(used - set(re.findall(r"^([A-Za-z0-9]+):", text, re.M)))
        if missing:
            raise BuildError(f"{name}.yaml does not define: {', '.join(missing)}")


def check_xml(text, path):
    try:
        xml.parsers.expat.ParserCreate().Parse(text.encode("utf-8"), True)
    except xml.parsers.expat.ExpatError as error:
        raise BuildError(f"{path} is not well formed: {error}") from None


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def build(freecad, out):
    """Write the generated files of both themes below `out`."""
    qss = stylesheet(freecad)
    check_parameters(qss)
    found, ambiguous = icons.generate(freecad / "src")
    if len(found) != ICONS:
        raise BuildError(f"Expected {ICONS} icons per theme, found {len(found)}")
    for theme in THEMES:
        folder = out / f"Blueslate {theme}"
        (folder / "icons").mkdir(parents=True)
        write(folder / "Blueslate.qss", qss)
        for name, stem, source in found:
            text = icons.convert(source, theme == "Dark", stem)
            check_xml(text, f"Blueslate {theme}/icons/{name}")
            write(folder / "icons" / name, text)
    print(f"{len(found)} icons per theme, {len(ambiguous)} ambiguous names skipped")


def generated(base):
    """The generated files that exist below `base`, as relative POSIX paths."""
    found = set()
    for theme in THEMES:
        folder = base / f"Blueslate {theme}"
        files = [folder / "Blueslate.qss", *(folder / "icons").rglob("*")]
        found.update(f.relative_to(base).as_posix() for f in files if f.is_file())
    return found


def compare(out):
    """Return (missing, extra, different) between the fresh build and the repository."""
    new, old = generated(out), generated(ROOT)
    different = [p for p in new & old if (out / p).read_bytes() != (ROOT / p).read_bytes()]
    return sorted(new - old), sorted(old - new), sorted(different)


def install(out):
    missing, extra, different = compare(out)
    for path in extra:
        (ROOT / path).unlink()
    for path in missing + different:
        (ROOT / path).parent.mkdir(parents=True, exist_ok=True)
        (ROOT / path).write_bytes((out / path).read_bytes())
    print(f"{len(missing)} added, {len(different)} changed, {len(extra)} removed")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only report what differs from a fresh build")
    parser.add_argument("--freecad", type=pathlib.Path, help="use this FreeCAD checkout instead of fetching one")
    args = parser.parse_args()
    try:
        freecad = args.freecad or fetch_freecad.fetch()
        if not (freecad / "src" / "Gui" / "Stylesheets" / "FreeCAD.qss").is_file():
            raise BuildError(f"{freecad} is not a FreeCAD checkout")
        with tempfile.TemporaryDirectory() as temp:
            out = pathlib.Path(temp)
            build(freecad, out)
            if not args.check:
                return install(out)
            report = compare(out)
    except (BuildError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Build failed: {error}")
    for label, paths in zip(("missing", "extra", "different"), report, strict=True):
        for path in paths:
            print(f"{label}: {path}")
    if any(report):
        sys.exit(1)
    print("The generated files are up to date.")


if __name__ == "__main__":
    main()
