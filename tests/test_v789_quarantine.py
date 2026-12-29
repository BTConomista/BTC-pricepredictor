"""Offline-only checks; never import the original data-driven modules."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
AUDIT = json.loads((ROOT / "analysis/forecast-maintenance/v7-v9-quarantine.json").read_text())
GUARD = "V7-V9 sospesi:"

def first(body):
    n = body[0]
    return body[1] if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str) else n

def walk(body, prefix=""):
    for n in body:
        if isinstance(n, ast.ClassDef):
            yield from walk(n.body, prefix+n.name+".")
        elif isinstance(n, ast.FunctionDef):
            yield prefix+n.name, n

class QuarantineTests(unittest.TestCase):
    def test_cli_before_dependencies(self):
        for p, item in AUDIT["modified_sources"].items():
            if not item["cli"]:
                continue
            with self.subTest(path=p):
                nodes = ast.parse((ROOT/p).read_text()).body
                executable = [n for n in nodes if not (isinstance(n, ast.ImportFrom) and n.module == "__future__") and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str))]
                g = executable[0]
                self.assertIsInstance(g, ast.If)
                self.assertEqual(ast.unparse(g.test), "__name__ == '__main__'")
                self.assertIsInstance(g.body[0], ast.Raise)
                self.assertIn(GUARD, g.body[0].exc.args[0].value)
                # The AST check above establishes that running the script cannot
                # reach any original imports, file reads, or network activity.
                result = subprocess.run([sys.executable, "-I", str(ROOT/p)], capture_output=True, text=True, timeout=5)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(GUARD, result.stderr)
                self.assertEqual(result.stdout, "")

    def test_direct_data_entry_points(self):
        for p,item in AUDIT["modified_sources"].items():
            if not item["direct"]:
                continue
            functions = dict(walk(ast.parse((ROOT/p).read_text()).body))
            for name in item["direct"]:
                with self.subTest(path=p, function=name):
                    n=first(functions[name].body)
                    self.assertIsInstance(n, ast.Raise)
                    self.assertEqual(n.exc.func.id,"RuntimeError")
                    self.assertIn(GUARD,n.exc.args[0].value)

    def test_archived_evidence_only(self):
        self.assertEqual(AUDIT["approval"], "owner_confirmed_external_finish")
        self.assertEqual(AUDIT["promotion"], "none")
        self.assertEqual(AUDIT["holdout_accessed"],False)
        self.assertEqual(AUDIT["existing_outputs_modified"],False)
        self.assertEqual(len(AUDIT["legacy_record_annotations"]),4)

if __name__ == "__main__":
    unittest.main()
