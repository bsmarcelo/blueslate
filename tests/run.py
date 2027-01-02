# SPDX-License-Identifier: LGPL-2.1-or-later
"""Run Blueslate's tests.

python3 tests/run.py static                  checks that need no FreeCAD
python3 tests/run.py integration             scenarios inside FreeCAD 26.3
python3 tests/run.py smoke                   the few of them that run on every pull request
python3 tests/run.py integration -k zoom     only the scenarios whose name contains "zoom"

Each scenario gets a new profile and its own FreeCAD process. Failed ones leave their log and
screenshots in tests/output/.
"""
import argparse
import collections
import io
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True

TESTS = pathlib.Path(__file__).resolve().parent
ROOT = TESTS.parent
OUTPUT = TESTS / "output"
SCREEN = "-screen 0 1400x1100x24"
TIMEOUT = 240                                  # seconds for one FreeCAD process
PARTS = ("InitGui.py", "package.xml", "freecad", "Blueslate Dark", "Blueslate Light", "resources",
         "translations")
PACKAGE = pathlib.Path("freecad", "Blueslate")

LAST_FLAT = "v0.0.19"                           # the last version without the package freecad.Blueslate
BROKEN = "broken by tests/run.py"               # the error that a scenario puts into one module

Scenario = collections.namedtuple("Scenario", "name script layout theme folder phases link move options")


def scenario(name, script=None, layout="default", theme="Blueslate Dark", folder="Blueslate", phases=1,
             link=False, move=None, **options):
    return Scenario(name, script or name.split("[")[0], layout, theme, folder, phases, link, move, options)


LAYOUTS = ("floating-combined", "floating-separate", "docked-combined", "docked-separate")
SCENARIOS = [
    scenario("theme", theme=None, phases=3),
    scenario("folder[Blueslate]", theme=None, phases=2),
    scenario("folder[Blueslate-0.0.2]", theme=None, folder="Blueslate-0.0.2", phases=2),
    scenario("folder[my theme]", theme=None, folder="my theme", phases=2),
    scenario("folder[symlink]", theme=None, link=True, phases=2),
    scenario("folder_moved", script="folder", theme=None, phases=3, move="Blueslate-0.0.2", moved=True),
    scenario("upgrade", theme=None, phases=4, versions=(LAST_FLAT, None, LAST_FLAT, None)),
    scenario("upgrade[my theme]", theme=None, folder="my theme", phases=4, versions=(LAST_FLAT, None, LAST_FLAT, None)),
    scenario("start_twice", folder="newer", other=LAST_FLAT),
    scenario("start_missing", missing="prefs.py"),
    scenario("ribbon"),
    scenario("ribbon_labels", layout="docked-combined"),
    scenario("ribbon_labels[large]", layout="floating-separate", theme="Blueslate Light", dpi=125),
    scenario("search_switch"),
    scenario("search_choice"),
    scenario("search_groups"),
    scenario("search_focus", layout="docked-combined"),
    scenario("search_focus[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("search_no_match", layout="docked-combined"),
    scenario("search_no_match[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("sketch_label", layout="docked-combined"),
    scenario("sketch_label[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("group_names", layout="docked-combined"),
    scenario("group_names[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("group_names[pt-BR]", layout="docked-combined", language="Portuguese (Brazilian)"),
    scenario("group_names[German]", layout="docked-combined", language="German"),
    scenario("translated", layout="docked-combined", language="Portuguese (Brazilian)"),
    scenario("translated[light]", layout="floating-separate", theme="Blueslate Light", width=300,
             language="Portuguese (Brazilian)"),
    scenario("icon_size", layout="docked-combined"),
    scenario("document_tabs", layout="docked-combined"),
    scenario("view_menu", phases=3),
    scenario("start_stock", layout="docked-combined", theme=None),
    scenario("start_broken[selection]", layout="docked-combined", broken={"selection.py": "1 / 0"}),
    scenario("start_broken[panels]", layout="floating-separate", theme="Blueslate Light",
             broken={"panels.py": "def broken(:"}),
    scenario("preference_pack", layout="docked-combined", theme=None, phases=2),
    scenario("settings"),
    scenario("settings[light]", theme="Blueslate Light"),
    scenario("switches", layout="docked-combined"),
    scenario("switches[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("settings_key", layout="docked-combined"),
    scenario("settings_key[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("settings_enter"),
    scenario("settings_enter[light]", layout="docked-combined", theme="Blueslate Light"),
    scenario("list_arrows", layout="docked-combined"),
    scenario("list_arrows[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("toolbar_flash", layout="docked-combined"),
    scenario("kept_toolbar", layout="floating-separate", phases=3),
    scenario("kept_toolbar[light]", layout="docked-combined", theme="Blueslate Light", phases=3),
    *(scenario(f"workbench_tabs[{wb}]", workbench=wb + "Workbench") for wb in ("CAM", "Sketcher", "PartDesign")),
    scenario("whole_tabs", layout="docked-combined"),
    scenario("whole_tabs[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("tab_wheel", layout="docked-combined"),
    scenario("tab_wheel[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("command_titles", layout="docked-combined"),
    scenario("tree_structure"),
    scenario("tree_references"),
    scenario("tree_menu", layout="docked-combined"),
    *(scenario(f"tree_switch[{x}]", layout=x) for x in ("docked-separate", "docked-combined")),
    scenario("tree_delete", layout="docked-combined"),
    scenario("tree_delete[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("tree_space", layout="docked-combined"),
    scenario("tree_space[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("tree_unfold", layout="floating-separate"),
    scenario("tree_unfold[light]", layout="docked-combined", theme="Blueslate Light"),
    scenario("tree_failures", layout="floating-combined"),
    scenario("tree_failures[light]", layout="docked-separate", theme="Blueslate Light"),
    scenario("rollback_drop", layout="docked-combined"),
    scenario("tree_tooltips", layout="docked-combined"),
    scenario("tree_actions", layout="floating-combined"),
    scenario("tree_transactions", layout="docked-combined"),
    scenario("tree_documents", layout="docked-combined"),
    scenario("tree_rebuilds", layout="docked-combined"),
    scenario("tree_rebuilds[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("tree_shared", layout="docked-combined"),
    scenario("tree_errors", layout="docked-combined"),
    scenario("tree_rename", layout="docked-combined"),
    scenario("tree_rename[light]", layout="floating-separate", theme="Blueslate Light"),
    *(scenario(f"panel_card[{x}]", layout=x, width=300) for x in ("floating-combined", "docked-combined")),
    scenario("panel_card[narrow]", layout="floating-separate", theme="Blueslate Light", width=210),
    scenario("tree_details", layout="floating-combined", width=300),
    scenario("tree_details[light]", layout="docked-separate", theme="Blueslate Light"),
    scenario("tree_details[narrow]", layout="floating-separate", theme="Blueslate Light", width=210),
    scenario("panel_card[light]", layout="docked-separate", theme="Blueslate Light"),
    *(scenario(f"tree_layouts[{x}]", layout=x) for x in LAYOUTS),
    scenario("zoom_amount", layout="docked-combined"),
    scenario("zoom_drift", layout="docked-combined"),
    scenario("zoom_safety", layout="docked-combined"),
    scenario("closed_views", layout="docked-combined"),
    scenario("preview_colours", layout="docked-combined"),
    scenario("preview_colours[light]", layout="docked-combined", theme="Blueslate Light"),
    scenario("cube", layout="docked-combined", theme=None, phases=2),
    scenario("window_docks[docked]", layout="docked-separate"),
    scenario("window_docks[floating]", layout="floating-combined", theme="Blueslate Light"),
    scenario("fit_panels", layout="floating-combined"),
    scenario("fit_panels[light]", layout="floating-combined", theme="Blueslate Light"),
    *(scenario(f"one_panel[{x}]", layout=x) for x in LAYOUTS),
    *(scenario(f"document_tab[{x}]", layout=x, theme=theme)
      for x, theme in zip(LAYOUTS, ("Blueslate Dark", "Blueslate Light") * 2, strict=True)),
    scenario("shortcut_box", layout="floating-combined", workbench="TechDrawWorkbench"),
    scenario("shortcut_box[light]", layout="docked-separate", theme="Blueslate Light",
             workbench="TechDrawWorkbench"),
    scenario("shortcut_keys", layout="docked-combined"),
    scenario("compact", layout="floating-combined", width=568),
    scenario("compact[light]", layout="floating-separate", theme="Blueslate Light", width=568),
    scenario("compact_sides", layout="floating-combined", right="Tasks,", width=400),
    scenario("compact_ribbon", layout="docked-combined"),
    scenario("low_window", layout="docked-combined"),
    scenario("low_window[light]", layout="floating-separate", theme="Blueslate Light", width=300),
    scenario("compact_restart", layout="floating-combined", phases=4, width=568),
    *(scenario(f"{name}[{x}]", layout=x, theme=theme, width=300) for name in ("collapse", "collapse_tools")
      for x, theme in zip(LAYOUTS, ("Blueslate Dark", "Blueslate Light") * 2, strict=True)),
    *(scenario(f"{name}[right]", layout="floating-combined", width=300, right="Model,Tasks,", plain=True)
      for name in ("collapse", "collapse_tools")),
    scenario("collapse_restart[floating]", layout="floating-combined", phases=4, width=300),
    scenario("collapse_restart[docked]", layout="docked-separate", theme="Blueslate Light", phases=4),
    scenario("hidden_restart", layout="docked-combined", phases=2),
    scenario("hidden_restart[light]", layout="docked-separate", theme="Blueslate Light", phases=2),
    scenario("collapse_sides[floating]", layout="floating-separate", right="Property view,", width=300, plain=True),
    scenario("collapse_sides[docked]", layout="docked-separate", theme="Blueslate Light"),
    scenario("selection_commands[solids]", layout="docked-combined", part="solids"),
    scenario("selection_commands[sketches]", layout="docked-combined", part="sketches"),
    scenario("selection_toolbar", layout="floating-combined"),
    scenario("selection_toolbar[light]", layout="docked-separate", theme="Blueslate Light"),
    scenario("reorder_moves", layout="docked-combined"),
    scenario("reorder_drag", layout="docked-combined"),
    scenario("reorder_drag[light]", layout="floating-separate", theme="Blueslate Light"),
    scenario("reorder_file", layout="docked-combined", phases=2),
    scenario("reorder_rest", layout="docked-combined"),
    scenario("reversible[floating-combined]", layout="floating-combined", theme=None),
    scenario("reversible[docked-separate]", layout="docked-separate", theme=None),
]

# Each covers much of Blueslate. Together they take about 7 minutes.
SMOKE = ("theme", "tree_structure", "tree_references", "tree_documents", "tree_transactions", "reorder_moves",
         "one_panel", "reversible", "start_stock")


# the profile ---------------------------------------------------------------
def group(parent, path):
    for name in path.split("/"):
        found = next((g for g in parent.findall("FCParamGroup") if g.get("Name") == name), None)
        parent = found if found is not None else ET.SubElement(parent, "FCParamGroup", Name=name)
    return parent


def put(root, path, name, value):
    kind = {bool: "FCBool", int: "FCInt", float: "FCFloat", str: "FCText"}[type(value)]
    node = ET.SubElement(group(root, path), kind, Name=name)
    if kind == "FCText":
        node.text = value
    else:
        node.set("Value", str(int(value) if kind == "FCBool" else value))


def merge(into, source):
    """Copy a theme's preferences in, as applying it in Preferences would."""
    for node in source:
        if node.tag == "FCParamGroup":
            merge(group(into, node.get("Name")), node)
        else:
            into.append(node)


def write_profile(profile, case):
    top = ET.Element("FCParameters")
    root = ET.SubElement(top, "FCParamGroup", Name="Root")
    prefs = "BaseApp/Preferences/"
    if case.theme:
        merge(root, ET.parse(ROOT / case.theme / f"{case.theme}.cfg").getroot().find("FCParamGroup"))
    put(root, prefs + "General", "AutoloadModule", case.options.get("workbench", "PartDesignWorkbench"))
    put(root, prefs + "General", "ShowSplasher", False)
    if "language" in case.options:
        put(root, prefs + "General", "Language", case.options["language"])
    put(root, prefs + "Mod/BIM", "FirstTime", False)
    put(root, prefs + "Mod/Start", "ShowOnStartup", False)
    put(root, prefs + "Document", "AutoSaveEnabled", False)
    if case.layout != "default":
        where, panels = case.layout.split("-")
        combined = panels == "combined"
        put(root, prefs + "DockWindows/ComboView", "Enabled", combined)
        put(root, prefs + "DockWindows/TreeView", "Enabled", not combined)
        put(root, prefs + "DockWindows/PropertyView", "Enabled", not combined)
        names = ("Model,Tasks," if combined else "Tree view,Property view,Tasks,") if where == "floating" else ""
        right = case.options.get("right", "")
        for side, widgets in (("OverlayLeft", names.replace(right, "") if right else names), ("OverlayRight", right)):
            path = "BaseApp/MainWindow/DockWindows/" + side
            put(root, path, "Widgets", widgets)
            put(root, path, "Width", case.options.get("width", 320))
            put(root, path, "Sizes", ",".join(["300"] * widgets.count(",")))
            if case.options.get("plain"):      # at the right FreeCAD hides panels while no tool is open
                put(root, path, "TaskShow", False)
                put(root, path, "Transparent", False)
    ET.ElementTree(top).write(profile / "user.cfg", encoding="UTF-8", xml_declaration=True)


def unpack(folder, version, addon):
    """Put the tested copy, or a released version, into a folder. As with a zip, a file that is there already stays
    unless there is a new one with the same name."""
    if version:
        folder.mkdir(parents=True, exist_ok=True)
        archive = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", version], stdout=subprocess.PIPE)
        if archive.returncode:
            sys.exit(f"{version} is missing. Get it with: git fetch origin tag {version}")
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as files:
            files.extractall(folder, filter="data")
        return
    for name in PARTS:
        source = addon / name
        if source.is_dir():
            shutil.copytree(source, folder / name, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
        elif source.is_file():
            shutil.copy2(source, folder / name)


def install(profile, case, addon):
    """Put the add-on into the profile's Mod folder and return where it really is."""
    target = profile / "Mod" / case.folder
    real = profile / "clone" if case.link else target
    real.mkdir(parents=True)
    unpack(real, case.options.get("versions", [None])[0], addon)
    if "other" in case.options:                # a second copy, in a folder of its own
        unpack(profile / "Mod" / "Blueslate", case.options["other"], addon)
    if "missing" in case.options:
        (real / PACKAGE / case.options["missing"]).unlink()
    for name, line in case.options.get("broken", {}).items():
        with open(real / PACKAGE / name, "a", encoding="utf-8") as module:
            module.write(f"\n{line}  # {BROKEN}\n")
    if case.link:
        target.parent.mkdir(exist_ok=True)
        target.symlink_to(real, target_is_directory=True)
    return real


# running -------------------------------------------------------------------
def command(args, script):
    line = [args.freecad, str(script)]
    if args.headless or not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        if not shutil.which("xvfb-run"):
            sys.exit("There is no display and xvfb-run was not found.")
        line = ["xvfb-run", "-a", "-s", SCREEN, *line]
    return line


def environment(args, profile, extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_CONFIG", "XDG_DATA", "XDG_CACHE"))}
    if args.headless:
        env.pop("WAYLAND_DISPLAY", None)
    env.update(FREECAD_USER_HOME=str(profile), HOME=str(profile), LIBGL_ALWAYS_SOFTWARE="1", QT_QPA_PLATFORM="xcb",
               FREECAD_QT_QPA_PLATFORM="xcb",  # the AppImage ignores QT_QPA_PLATFORM
               **extra)
    return env


def tracebacks(text):
    """Python errors in FreeCAD's output, except the Addon Manager's in the conda package."""
    return [block for block in text.split("Traceback")[1:] if "defusedxml" not in block[:1500]]


def run_phase(args, case, profile, addon, phase):
    """Run one FreeCAD process. Return why it failed, or None."""
    result, log = profile / f"result{phase}.json", profile / f"log{phase}.txt"
    result.unlink(missing_ok=True)
    extra = dict(BLUESLATE_TESTS=str(TESTS / "integration"), BLUESLATE_RESULT=str(result),
                 BLUESLATE_SHOTS=str(profile / "shots"), BLUESLATE_PHASE=str(phase), BLUESLATE_ADDON=str(addon),
                 BLUESLATE_OPTIONS=json.dumps(dict(case.options, layout=case.layout, theme=case.theme)))
    if "dpi" in case.options:                  # larger text, as in the system's settings
        extra["QT_FONT_DPI"] = str(case.options["dpi"])
    with open(log, "wb") as out:
        process = subprocess.Popen(command(args, TESTS / "integration" / f"{case.script}.py"),
                                   env=environment(args, profile, extra), stdout=out, stderr=subprocess.STDOUT,
                                   cwd=profile, start_new_session=True)
        try:
            code = process.wait(TIMEOUT)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            if process.poll() is None:         # xvfb-run, its server and FreeCAD
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    output = log.read_text(errors="replace")
    if code is None:
        return f"no end after {TIMEOUT} s"
    if not result.is_file():
        return f"no result; FreeCAD exited with {code}"
    data = json.loads(result.read_text(encoding="utf-8"))
    if data["error"]:
        return data["error"]
    if code:
        return f"FreeCAD exited with {code}"
    found = tracebacks(output) + tracebacks(data["console"])
    if "broken" in case.options:               # this one is expected, and any other is still a failure
        found = [block for block in found if BROKEN not in block]
    if "missing" in case.options:
        module = pathlib.Path(case.options["missing"]).stem
        found = [block for block in found if f"cannot import name '{module}'" not in block]
    if found:
        return "Traceback in FreeCAD's output:" + found[0][:2000]
    return None


def run_scenario(args, case):
    """Return why it failed, or None."""
    with tempfile.TemporaryDirectory(prefix="blueslate-", ignore_cleanup_errors=True) as temp:
        profile = pathlib.Path(temp)
        (profile / "shots").mkdir()
        write_profile(profile, case)
        addon = install(profile, case, args.addon)
        error = None
        for phase in range(1, case.phases + 1):
            if phase == 2 and case.move:       # the user renames the folder between two sessions
                addon = addon.rename(addon.with_name(case.move))
            if phase > 1 and "versions" in case.options:    # another version is unzipped over the one before
                unpack(addon, case.options["versions"][phase - 1], args.addon)
            error = run_phase(args, case, profile, addon, phase)
            if error:
                error = f"phase {phase}: {error}" if case.phases > 1 else error
                break
        if error or args.keep:
            keep = OUTPUT / case.name
            shutil.rmtree(keep, ignore_errors=True)
            keep.mkdir(parents=True)
            for f in [*profile.glob("log*.txt"), *profile.glob("result*.json"), profile / "user.cfg",
                      *(profile / "shots").glob("*.png")]:
                if f.is_file():
                    shutil.copy2(f, keep / f.name)
        return error


def integration(args):
    args.freecad = args.freecad or os.environ.get("FREECAD") or shutil.which("freecad") or shutil.which("FreeCAD")
    if not args.freecad:
        sys.exit("FreeCAD was not found. Pass --freecad PATH or set the FREECAD variable.")
    cases = [c for c in SCENARIOS if (not args.k or args.k in c.name) and (args.group != "smoke" or c.script in SMOKE)]
    if not cases:
        sys.exit(f"No scenario contains {args.k!r}")
    failed = []
    for case in cases:
        start = time.monotonic()
        error = run_scenario(args, case)
        print(f"{'FAIL' if error else 'ok':4}  {case.name}  ({time.monotonic() - start:.0f} s)", flush=True)
        if error:
            failed.append(case.name)
            print("      " + error.strip().replace("\n", "\n      "), flush=True)
    print(f"\n{len(cases) - len(failed)} of {len(cases)} scenarios passed")
    if failed:
        print(f"Logs and screenshots are in {OUTPUT}")
    return not failed


def static():
    suite = unittest.defaultTestLoader.discover(str(TESTS / "static"), top_level_dir=str(TESTS / "static"))
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("group", choices=("static", "integration", "smoke"))
    parser.add_argument("-k", help="only scenarios whose name contains this")
    parser.add_argument("--freecad", help="the FreeCAD program (default: the FREECAD variable, then PATH)")
    parser.add_argument("--addon", type=pathlib.Path, default=ROOT, help="test this copy of the add-on")
    parser.add_argument("--headless", action="store_true", help="use xvfb-run even when there is a display")
    parser.add_argument("--keep", action="store_true", help="keep logs and screenshots of passing scenarios too")
    args = parser.parse_args()
    sys.exit(0 if (static() if args.group == "static" else integration(args)) else 1)


if __name__ == "__main__":
    main()
