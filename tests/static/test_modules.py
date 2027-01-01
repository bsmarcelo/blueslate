# SPDX-License-Identifier: LGPL-2.1-or-later
"""The modules use only each other's public names, and never import in a circle."""
import ast
import unittest

from project import ROOT, read

# They find features by name, because a feature is loaded only when it is needed
BY_NAME = {"blueslate_start", "blueslate_commands"}


def ours(name):
    return (name or "").startswith("blueslate_")


def imports(tree):
    """The modules of Blueslate that this code imports, at any depth, and the private names that it uses of them."""
    found, aliases, private = set(), {}, []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if ours(a.name):
                    found.add(a.name)
                    aliases[a.asname or a.name] = a.name
        elif isinstance(node, ast.ImportFrom) and ours(node.module):
            found.add(node.module)
            private += [f"{node.module}.{a.name}" for a in node.names if a.name.startswith("_")]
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
        self.trees = {p.stem: ast.parse(read(p)) for p in ROOT.glob("blueslate_*.py")}
        self.assertGreater(len(self.trees), 10)

    def test_no_private_names_of_another_module(self):
        found = {name: private for name, tree in self.trees.items() if (private := imports(tree)[1])}
        self.assertEqual(found, {})

    def test_no_import_cycle(self):
        self.assertIsNone(circle({name: imports(tree)[0] for name, tree in self.trees.items()}))

    def test_no_way_around_the_imports(self):
        found = [name for name, tree in self.trees.items() if name not in BY_NAME for node in ast.walk(tree)
                 if isinstance(node, ast.Attribute) and ast.unparse(node) == "sys.modules"
                 or isinstance(node, (ast.Import, ast.ImportFrom)) and "importlib" in ast.unparse(node)]
        self.assertEqual(found, [])

    def test_the_checks_find_something(self):
        code = "import blueslate_a\nimport blueslate_b as b\ndef f():\n    from blueslate_c import _x, y\n" \
               "blueslate_a._one.two\nb._three\nself._four\nb.five\n"
        found, private = imports(ast.parse(code))
        self.assertEqual(found, {"blueslate_a", "blueslate_b", "blueslate_c"})
        self.assertEqual(sorted(private), ["blueslate_a._one", "blueslate_b._three", "blueslate_c._x"])
        self.assertEqual(circle({"a": {"b"}, "b": {"c"}, "c": {"b"}}), ["b", "c", "b"])
        self.assertIsNone(circle({"a": {"b", "c"}, "b": {"c"}, "c": set()}))


if __name__ == "__main__":
    unittest.main()
