"""Tests enforcing architectural boundaries and god-code ratchet rules."""

import ast
import json
import pathlib
import re
import unittest

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
BASELINE_PATH = pathlib.Path(__file__).resolve().parent / "architecture_baseline.json"
INTERFACES_PATH = ROOT_DIR / "INTERFACES.md"
FORBIDDEN_AUDIO_IMPORTS = ("PyQt6", "PySide6", "tkinter")
FORBIDDEN_WIDGET_IMPORTS = ("sounddevice", "rtmidi", "subprocess")
FORBIDDEN_UTILS_EXTERNAL_IMPORTS = ("PyQt6", "PySide6", "tkinter", "sounddevice", "rtmidi")

# Allowed internal layers that each layer may import outside itself (DAG)
ALLOWED_INTERNAL_LAYER_IMPORTS: dict[str, set[str]] = {
    "src/utils": set(),
    "src/storage": {"src/utils"},
    "src/audio": {"src/utils"},
    "src/education": {"src/utils"},
    "src/midi": {"src/utils", "src/storage", "src/education"},
    "src/ui/widgets": {"src/utils", "src/midi", "src/education"},
    "src/ui/views": {"src/utils", "src/education", "src/ui/widgets"},
    "src/ui/controllers": {
        "src/utils",
        "src/storage",
        "src/audio",
        "src/midi",
        "src/education",
        "src/ui/widgets",
        "src/ui/views",
    },
}

LAYER_PREFIXES: tuple[str, ...] = (
    "src/ui/widgets",
    "src/ui/views",
    "src/ui/controllers",
    "src/ui",
    "src/utils",
    "src/storage",
    "src/audio",
    "src/midi",
    "src/education",
)


def _classify_layer(rel_posix: str) -> str:
    for prefix in LAYER_PREFIXES:
        if rel_posix.startswith(prefix + "/"):
            return prefix
    return "root"


def _iter_imported_modules(tree: ast.AST) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def _load_baseline() -> dict:
    with BASELINE_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _iter_imported_roots(tree: ast.AST) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def _count_except_pass(tree: ast.AST) -> int:
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                count += 1
    return count


class TestArchitectureRules(unittest.TestCase):
    """Validates AGENTS.md architectural boundaries using a baseline/ratchet mechanism."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.baseline = _load_baseline()
        cls.max_lines = int(cls.baseline["max_module_lines"])
        cls.legacy = cls.baseline["legacy_files"]

    def _project_py_files(self) -> list[pathlib.Path]:
        files: list[pathlib.Path] = []
        for path in sorted(ROOT_DIR.rglob("*.py")):
            rel_parts = path.relative_to(ROOT_DIR).parts
            if ".venv" in rel_parts or "__pycache__" in rel_parts:
                continue
            if rel_parts[0] in ("tests", "tools"):
                continue
            files.append(path)
        return files

    def test_audio_modules_have_no_gui_imports(self) -> None:
        audio_dir = ROOT_DIR / "src" / "audio"
        for path in sorted(audio_dir.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            imports = _iter_imported_roots(tree)
            forbidden = imports.intersection(FORBIDDEN_AUDIO_IMPORTS)
            self.assertFalse(
                forbidden,
                f"{path.relative_to(ROOT_DIR)} contains forbidden GUI imports: {forbidden}",
            )

    def test_presentational_widgets_have_no_audio_or_subprocess_imports(self) -> None:
        widgets_dir = ROOT_DIR / "src" / "ui" / "widgets"
        for path in sorted(widgets_dir.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            imports = _iter_imported_roots(tree)
            forbidden = imports.intersection(FORBIDDEN_WIDGET_IMPORTS)
            self.assertFalse(
                forbidden,
                f"{path.relative_to(ROOT_DIR)} contains forbidden audio/IO imports: {forbidden}",
            )

    def test_module_size_except_pass_and_studio_coupling_ratchet(self) -> None:
        for path in self._project_py_files():
            rel = path.relative_to(ROOT_DIR).as_posix()
            text = path.read_text(encoding="utf-8")
            tree = ast.parse(text)
            line_count = len(text.splitlines())
            except_pass_count = _count_except_pass(tree)
            studio_ref_count = len(re.findall(r"\bself\.studio\.", text))

            if rel in self.legacy:
                limits = self.legacy[rel]
                self.assertLessEqual(
                    line_count,
                    limits["max_lines"],
                    f"Legacy file grew: {rel} ({line_count} > {limits['max_lines']})",
                )
                self.assertLessEqual(
                    except_pass_count,
                    limits["max_except_pass"],
                    f"except: pass increased in legacy file: {rel} ({except_pass_count} > {limits['max_except_pass']})",
                )
                self.assertLessEqual(
                    studio_ref_count,
                    limits["max_studio_refs"],
                    f"self.studio.* access increased in legacy file: {rel} ({studio_ref_count} > {limits['max_studio_refs']})",
                )
            else:
                self.assertLessEqual(
                    line_count,
                    self.max_lines,
                    f"Module exceeded hard line limit: {rel} ({line_count} > {self.max_lines})",
                )
                self.assertEqual(
                    except_pass_count,
                    0,
                    f"Silent except: pass is forbidden in new/clean modules: {rel} ({except_pass_count})",
                )
                self.assertEqual(
                    studio_ref_count,
                    0,
                    f"Reverse self.studio.* dependency is forbidden in submodules: {rel} ({studio_ref_count})",
                )

    def test_no_root_backup_or_patch_scripts(self) -> None:
        for entry in ROOT_DIR.iterdir():
            if not entry.is_file():
                continue
            self.assertFalse(
                ".bak" in entry.name,
                f"Manual backup files are forbidden in root directory: {entry.name}",
            )
            self.assertFalse(
                entry.name.startswith(("install_", "apply_")) and entry.suffix == ".py",
                f"One-off patch scripts are forbidden in root directory: {entry.name}",
            )

    def test_dag_layer_import_boundaries(self) -> None:
        violations: list[str] = []
        for path in sorted((ROOT_DIR / "src").rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            rel = path.relative_to(ROOT_DIR).as_posix()
            src_layer = _classify_layer(rel)
            tree = ast.parse(path.read_text(encoding="utf-8"))

            if src_layer == "src/utils":
                ext_forbidden = _iter_imported_roots(tree).intersection(FORBIDDEN_UTILS_EXTERNAL_IMPORTS)
                if ext_forbidden:
                    violations.append(f"{rel} contains forbidden external imports: {sorted(ext_forbidden)}")

            allowed = ALLOWED_INTERNAL_LAYER_IMPORTS.get(src_layer)
            if allowed is None:
                continue

            for mod in sorted(_iter_imported_modules(tree)):
                if not mod.startswith("src."):
                    continue
                dst_layer = _classify_layer(mod.replace(".", "/") + "/")
                if dst_layer != src_layer and dst_layer not in allowed:
                    violations.append(f"{rel} ({src_layer}) -> {mod} ({dst_layer})")

        self.assertFalse(
            violations,
            "Layer DAG violations detected:\n" + "\n".join(violations),
        )

    def test_interfaces_doc_is_up_to_date(self) -> None:
        from tools.generate_interfaces_doc import generate_interfaces_markdown

        self.assertTrue(INTERFACES_PATH.exists(), "INTERFACES.md not found.")
        expected = generate_interfaces_markdown()
        actual = INTERFACES_PATH.read_text(encoding="utf-8")
        self.assertEqual(
            actual,
            expected,
            "INTERFACES.md is out of date. To regenerate: "
            ".venv/bin/python tools/generate_interfaces_doc.py",
        )


if __name__ == "__main__":
    unittest.main()
