# SPDX-License-Identifier: LGPL-2.1-or-later
"""Every text can be translated, and each translation is complete and keeps the placeholders."""
import ast
import re
import sys
import unittest

from project import PACKAGE, ROOT, name, read

sys.path.insert(0, str(ROOT / "tools"))
import translations  # noqa: E402

# What puts a text on the screen. The first argument that is a plain text counts.
SHOWS = {"setText", "setToolTip", "setPlaceholderText", "setWindowTitle", "setStatusTip", "addAction", "addTab",
         "addMenu", "setTabText", "QLabel", "QToolBar", "QPushButton", "QGroupBox", "QCheckBox", "QStandardItem",
         "QMessageBox", "addRow", "openTransaction", "undo_step", "Refused", "Check", "note", "button", "add", "append",
         "PrintNotification"}
NAMES = {"Blueslate"}                          # not translated


def untranslated(source):
    """(line, text) of each plain text or f-string with words that goes straight to the screen."""
    found = []
    for call in ast.walk(ast.parse(source)):
        if not isinstance(call, ast.Call):
            continue
        function = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
        if function in SHOWS or isinstance(call.func, ast.Name) and function == "group":   # not prefs.group
            for argument in call.args:
                for node in [argument.body, argument.orelse] if isinstance(argument, ast.IfExp) else [argument]:
                    parts = node.values if isinstance(node, ast.JoinedStr) else [node]
                    text = "".join(p.value for p in parts if isinstance(p, ast.Constant) and isinstance(p.value, str))
                    if re.search(r"[A-Za-z]{2,}", text) and re.search(r"[A-Z ]", text) and text not in NAMES:
                        found.append((node.lineno, text))
    return found


def placeholders(text):
    return sorted(re.findall(r"\{\w*\}|%n", text))


class Translations(unittest.TestCase):
    def setUp(self):
        self.wanted = translations.texts()
        self.files = sorted((ROOT / "translations").glob("*.ts"))
        self.assertGreater(len(self.files), 0)

    def test_no_text_was_forgotten(self):
        found = [f"{name(p)}:{line}: {text}" for p in PACKAGE.glob("*.py")
                 for line, text in untranslated(read(p))]
        self.assertEqual(found, [])

    def test_up_to_date(self):
        for path in self.files:
            with self.subTest(path.name):
                language = path.stem.partition("_")[2]
                self.assertEqual(read(path), translations.write_ts(language, self.wanted, translations.read_ts(path)),
                                 "Run tools/translations.py")

    def test_complete(self):
        for path in self.files:
            missing = [key for key, forms in translations.read_ts(path).items() if not all(forms)]
            self.assertEqual(missing, [], path.name)

    def test_placeholders(self):
        """A wrong one would be an error when the text is shown."""
        for path in self.files:
            for (_, text), forms in translations.read_ts(path).items():
                for form in forms:
                    with self.subTest(path.name, text=text):
                        self.assertEqual(placeholders(form), placeholders(text))

    def test_compiled(self):
        """FreeCAD reads the .qm files, which lrelease makes from the .ts files."""
        for path in self.files:
            with self.subTest(path.name):
                compiled = translations.read_qm(path.with_suffix(".qm").read_bytes())
                self.assertEqual(compiled, translations.read_ts(path), "Run tools/translations.py with lrelease")

    def test_the_checks_find_something(self):
        code = 'a.setText("Some text")\nm.addAction("Hide" if x else "Show", f)\nraise Refused(f"{x} is gone")\n' \
               'b.setText(translate("Blueslate", "Fine"))\nc.setText("Blueslate")\n'
        self.assertEqual(untranslated(code), [(1, "Some text"), (2, "Hide"), (2, "Show"), (3, " is gone")])
        for wrong in ('translate("Blueslate", f"{n} rows")', 'translate("Blueslate", "a" + b)'):
            with self.assertRaises(ValueError):
                translations.texts_of(wrong)
        self.assertEqual(translations.texts_of('translate("A", "%n rows", "", n)\nQT_TRANSLATE_NOOP("B", "x")'),
                         {("A", "%n rows"): True, ("B", "x"): False})


if __name__ == "__main__":
    unittest.main()
