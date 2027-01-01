# SPDX-License-Identifier: LGPL-2.1-or-later
"""The version numbers and limits agree, and links between documents lead somewhere."""
import ast
import io
import re
import subprocess
import tarfile
import unittest
import urllib.parse
import xml.etree.ElementTree as ET

from project import PACKAGE, ROOT, THEMES, files, name, read

NS = "{https://wiki.freecad.org/Package_Metadata}"


class Versions(unittest.TestCase):
    def test_package_and_changelog_agree(self):
        package = ET.parse(ROOT / "package.xml").getroot()
        versions = [v.text for v in package.iter(NS + "version")]
        self.assertEqual(len(versions), 3)
        released = re.findall(r"^## \[(\d+\.\d+\.\d+)\]", read("CHANGELOG.md"), re.M)
        newest = max(released, key=lambda v: tuple(map(int, v.split("."))))
        self.assertEqual(versions, [newest] * 3)

    def test_package_and_packs_have_the_same_limits(self):
        """FreeCAD checks only the package's own limit before it starts the add-on."""
        package = ET.parse(ROOT / "package.xml").getroot()
        least = package.findtext(NS + "freecadmin")
        self.assertRegex(least or "", r"^\d+\.\d+\.\d+$")
        self.assertRegex(package.findtext(NS + "pythonmin") or "", r"^\d+\.\d+$")
        packs = package.findall(f"{NS}content/{NS}preferencepack")
        self.assertEqual([p.findtext(NS + "freecadmin") for p in packs], [least] * len(THEMES))

    def test_files_named_in_the_package_exist(self):
        package = ET.parse(ROOT / "package.xml").getroot()
        licences = [e.get("file") for e in package.iter(NS + "license")]
        self.assertEqual(set(licences), {p.name for p in ROOT.glob("LICENSE*")})
        icons = [e.text for e in package.iter(NS + "icon")]
        self.assertEqual([f for f in licences + icons if not (ROOT / f).is_file()], [])


class Release(unittest.TestCase):
    def test_old_entry_point_does_nothing(self):
        """It is there to replace the one of 0.0.19 and older. Anything in it would run next to init_gui.py."""
        code = ast.parse(read("InitGui.py")).body
        self.assertEqual([type(node) for node in code], [ast.Expr], "More than its docstring")

    def test_zip_has_what_users_need(self):
        """The release is a `git archive`. .gitattributes says what it leaves out."""
        archive = subprocess.run(["git", "-C", str(ROOT), "archive", "--worktree-attributes", "HEAD"],
                                 capture_output=True)
        if archive.returncode:
            self.skipTest("This is not a Git checkout")
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as files:
            packed = {m.name for m in files.getmembers() if m.isfile()}
        modules = {name(p) for p in PACKAGE.glob("*.py")}
        self.assertEqual({p for p in packed if p.startswith("freecad/")}, modules)
        needed = {"InitGui.py", "package.xml", "README.md", *(p.name for p in ROOT.glob("LICENSE*")),
                  *(name(p) for p in (ROOT / "translations").glob("*.qm"))}
        for theme in THEMES:
            needed |= {f"{theme}/{theme}.cfg", f"{theme}/Blueslate.qss", f"{theme}/pre.FCMacro",
                       f"{theme}/icons/PartDesign_Pad.svg"}
        self.assertEqual(needed - packed, set())
        self.assertEqual({p.split("/")[0] for p in packed} & {"tests", "tools", ".github", "AGENTS.md"}, set())


class Links(unittest.TestCase):
    def test_relative_links_exist(self):
        broken = []
        for path in files(".md"):
            text = re.sub(r"```.*?```|`[^`\n]*`", "", read(path), flags=re.S)
            for link in re.findall(r"\]\(\s*<?([^)>\s]+)", text) + re.findall(r"^\[[^\]]+\]:\s*(\S+)", text, re.M):
                if re.match(r"[a-z][a-z0-9+.-]*:|#", link, re.I):
                    continue
                target = urllib.parse.unquote(link.split("#")[0])
                if not (path.parent / target).exists():
                    broken.append(f"{name(path)}: {link}")
        self.assertEqual(broken, [])


if __name__ == "__main__":
    unittest.main()
