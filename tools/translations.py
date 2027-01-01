# SPDX-License-Identifier: LGPL-2.1-or-later
"""Collect the texts that Blueslate shows, and turn the translations into the files that FreeCAD loads.

python3 tools/translations.py                 bring the .ts files up to date, and make the .qm files from them
python3 tools/translations.py --add pt-BR     start a language. The code is the one FreeCAD uses for it

A translator fills in the .ts files in translations/, with Qt Linguist or a text editor. The .qm files need Qt's
`lrelease`, which also comes with PySide6 as `pyside6-lrelease`. tests/static/test_translations.py checks the result.
"""
import argparse
import ast
import pathlib
import shutil
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "freecad" / "Blueslate"
FOLDER = ROOT / "translations"
MARKS = ("translate", "QT_TRANSLATE_NOOP")
QM_MAGIC = bytes.fromhex("3cb86418caef9c95cd211cbf60a1bddd")


# the texts in the code -------------------------------------------------------
def texts_of(source, name="<text>"):
    """{(context, text): whether it depends on a number} of Python code, in its order."""
    calls = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)
             and (getattr(n.func, "id", None) or getattr(n.func, "attr", None)) in MARKS and len(n.args) > 1]
    found = {}
    for call in sorted(calls, key=lambda c: (c.lineno, c.col_offset)):
        context, text = call.args[:2]
        if isinstance(text, ast.Name):         # marked elsewhere with QT_TRANSLATE_NOOP
            continue
        if not all(isinstance(a, ast.Constant) and isinstance(a.value, str) for a in (context, text)):
            raise ValueError(f"{name}:{call.lineno}: a text to translate must be a plain string, with {{placeholders}}")
        key = context.value, text.value
        found[key] = found.get(key, False) or len(call.args) > 3
    return found


def texts():
    found = {}
    for path in sorted(PACKAGE.glob("*.py")):
        for key, plural in texts_of(path.read_text(encoding="utf-8"), path.name).items():
            found[key] = found.get(key, False) or plural
    return found


# .ts ----------------------------------------------------------------------------
def read_ts(path):
    """{(context, text): [translation, one for each plural form]}, with "" for what is missing or not finished."""
    found = {}
    for context in ET.parse(path).getroot().iter("context"):
        for message in context.iter("message"):
            node = message.find("translation")
            forms = [f.text or "" for f in node.findall("numerusform")] or [node.text or ""]
            done = node.get("type") != "unfinished"
            found[context.findtext("name"), message.findtext("source")] = forms if done else [""] * len(forms)
    return found


def write_ts(language, wanted, translations):
    """The text of a .ts file with just the wanted texts."""
    forms = next((len(f) for f in translations.values() if len(f) > 1), 2)
    lines = ['<?xml version="1.0" encoding="utf-8"?>', "<!DOCTYPE TS>",
             f'<TS version="2.1" language="{language.replace("-", "_")}" sourcelanguage="en">']
    for context in sorted({c for c, _ in wanted}):
        lines += ["<context>", f"    <name>{escape(context)}</name>"]
        for (where, text), plural in wanted.items():
            if where != context:
                continue
            count = forms if plural else 1
            done = (translations.get((where, text), []) + [""] * count)[:count]
            lines += ['    <message numerus="yes">' if plural else "    <message>",
                      f"        <source>{escape(text)}</source>"]
            inside = "".join(f"<numerusform>{escape(f)}</numerusform>" for f in done) if plural else escape(done[0])
            start = "<translation>" if all(done) else '<translation type="unfinished">'
            lines += [f"        {start}{inside}</translation>", "    </message>"]
        lines += ["</context>"]
    return "\n".join([*lines, "</TS>", ""])


# .qm ----------------------------------------------------------------------------
def read_qm(data):
    """{(context, text): [translation, ...]} of a .qm file that lrelease made."""
    if not data.startswith(QM_MAGIC):
        raise ValueError("This is no .qm file")
    at, messages = len(QM_MAGIC), b""
    while at < len(data):
        tag, size = struct.unpack_from(">BI", data, at)
        if tag == 0x69:
            messages = data[at + 5:at + 5 + size]
        at += 5 + size
    found, at, forms, names = {}, 0, [], {}
    while at < len(messages):
        tag = messages[at]
        at += 1
        if tag == 1:                           # the end of one message
            found[names.get(7), names.get(6)] = forms
            forms, names = [], {}
            continue
        size, = struct.unpack_from(">I", messages, at)
        value = messages[at + 4:at + 4 + size]
        at += 4 + size
        if tag == 3:
            forms.append(value.decode("utf-16-be"))
        else:                                  # 6 the source text, 7 the context, 8 a comment
            names[tag] = value.decode()
    return found


def release(program, path):
    subprocess.run([program, "-silent", str(path), "-qm", str(path.with_suffix(".qm"))], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--add", metavar="LANGUAGE", help="start a new translation, such as pt-BR")
    parser.add_argument("--lrelease", help="Qt's lrelease program (default: the one on PATH)")
    args = parser.parse_args()
    program = args.lrelease or shutil.which("lrelease") or shutil.which("pyside6-lrelease")
    wanted = texts()
    FOLDER.mkdir(exist_ok=True)
    paths = set(FOLDER.glob("Blueslate_*.ts"))
    if args.add:
        paths.add(FOLDER / f"Blueslate_{args.add}.ts")
    for path in sorted(paths):
        before = read_ts(path) if path.exists() else {}
        after = write_ts(path.stem.partition("_")[2], wanted, before)
        path.write_text(after, encoding="utf-8", newline="\n")
        missing = sum(not all(forms) for forms in read_ts(path).values())
        print(f"{path.name}: {len(wanted)} texts, {missing} without a translation, {len(before.keys() - wanted)} gone")
        if program:
            release(program, path)
    if not program:
        sys.exit("The .qm files are as before: lrelease was not found. It comes with Qt, and with PySide6 as "
                 "pyside6-lrelease.")


if __name__ == "__main__":
    main()
