# SPDX-License-Identifier: LGPL-2.1-or-later
"""The modules use only each other's public names, and never import in a circle."""
import ast
import unittest

from project import PACKAGE, ROOT, read

# They find features by name, because a feature is loaded only when it is needed
BY_NAME = {"blueslate_start", "blueslate_commands"}


def imports(tree):
    """The modules of Blueslate that this code imports, at any depth, and the private names that it uses of them."""
    found, aliases, private = set(), {}, []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or not node.level:
            continue
        if node.module:                        # from .module import name
            found.add(node.module)
            private += [f"{node.module}.{a.name}" for a in node.names if a.name.startswith("_")]
        else:                                  # from . import module
            found |= {a.name for a in node.names}
            aliases |= {a.asname or a.name: a.name for a in node.names}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases \
                and node.attr.startswith("_"):
            private.append(f"{aliases[node.value.id]}.{node.attr}")
    return found, private


def circle(graph):
    """Modules that import each other, from the first to itself again, or None."""
    def follow(path):
        for name in sorted(graph.get(path[-1], ())):
            if name in path:
                return [*path[path.index(name):], name]
            found = follow([*path, name])
            if found:
                return found
        return None
    return next(filter(None, (follow([name]) for name in sorted(graph))), None)


class Modules(unittest.TestCase):
    def setUp(self):
        self.trees = {p.stem: ast.parse(read(p)) for p in PACKAGE.glob("*.py")}
        self.assertGreater(len(self.trees), 10)

    def test_no_private_names_of_another_module(self):
        found = {name: private for name, tree in self.trees.items() if (private := imports(tree)[1])}
        self.assertEqual(found, {})

    def test_no_import_cycle(self):
        self.assertIsNone(circle({name: imports(tree)[0] for name, tree in self.trees.items()}))

    def test_relative_imports_only(self):
        """An absolute import could take a module of an old version, or of another add-on, with the same name."""
        names = {"freecad", *self.trees}
        found = [f"{name}: {ast.unparse(node)}" for name, tree in self.trees.items() for node in ast.walk(tree)
                 if isinstance(node, ast.Import) and names & {a.name.split(".")[0] for a in node.names}
                 or isinstance(node, ast.ImportFrom) and not node.level and node.module.split(".")[0] in names]
        self.assertEqual(found, [])

    def test_freecad_folder_is_shared(self):
        """Every add-on has a part of the package `freecad`. An __init__.py in ours could hide the others."""
        self.assertEqual([p.name for p in (ROOT / "freecad").iterdir() if p.name != "__pycache__"], ["Blueslate"])

    def test_no_way_around_the_imports(self):
        found = [name for name, tree in self.trees.items() if name not in BY_NAME for node in ast.walk(tree)
                 if isinstance(node, ast.Attribute) and ast.unparse(node) == "sys.modules"
                 or isinstance(node, (ast.Import, ast.ImportFrom)) and "importlib" in ast.unparse(node)]
        self.assertEqual(found, [])

    def test_the_checks_find_something(self):
        code = "from . import one\nfrom . import two as b\ndef f():\n    from .three import _x, y\n" \
               "import os\none._one.two\nb._three\nself._four\nb.five\nos._exit\n"
        found, private = imports(ast.parse(code))
        self.assertEqual(found, {"one", "two", "three"})
        self.assertEqual(sorted(private), ["one._one", "three._x", "two._three"])
        self.assertEqual(circle({"a": {"b"}, "b": {"c"}, "c": {"b"}}), ["b", "c", "b"])
        self.assertIsNone(circle({"a": {"b", "c"}, "b": {"c"}, "c": set()}))


if __name__ == "__main__":
    unittest.main()
