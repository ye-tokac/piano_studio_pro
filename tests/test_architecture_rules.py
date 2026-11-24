"""Mimari sınırları ve god-code mandal (ratchet) kurallarını denetleyen testler."""

import ast
import json
import pathlib
import re
import unittest

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
BASELINE_PATH = pathlib.Path(__file__).resolve().parent / "architecture_baseline.json"
FORBIDDEN_AUDIO_IMPORTS = ("PyQt6", "PySide6", "tkinter")
FORBIDDEN_WIDGET_IMPORTS = ("sounddevice", "rtmidi", "subprocess")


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
    """AGENTS.md mimari sınırlarını baseline/ratchet mekanizmasıyla doğrular."""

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
                f"{path.relative_to(ROOT_DIR)} yasaklı GUI importu içeriyor: {forbidden}",
            )

    def test_presentational_widgets_have_no_audio_or_subprocess_imports(self) -> None:
        widgets_dir = ROOT_DIR / "src" / "ui" / "widgets"
        for path in sorted(widgets_dir.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            imports = _iter_imported_roots(tree)
            forbidden = imports.intersection(FORBIDDEN_WIDGET_IMPORTS)
            self.assertFalse(
                forbidden,
                f"{path.relative_to(ROOT_DIR)} yasaklı ses/IO importu içeriyor: {forbidden}",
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
                    f"Legacy dosya büyüdü: {rel} ({line_count} > {limits['max_lines']})",
                )
                self.assertLessEqual(
                    except_pass_count,
                    limits["max_except_pass"],
                    f"Legacy dosyada except: pass arttı: {rel} ({except_pass_count} > {limits['max_except_pass']})",
                )
                self.assertLessEqual(
                    studio_ref_count,
                    limits["max_studio_refs"],
                    f"Legacy dosyada self.studio.* erişimi arttı: {rel} ({studio_ref_count} > {limits['max_studio_refs']})",
                )
            else:
                self.assertLessEqual(
                    line_count,
                    self.max_lines,
                    f"Modül sert satır sınırını aştı: {rel} ({line_count} > {self.max_lines})",
                )
                self.assertEqual(
                    except_pass_count,
                    0,
                    f"Yeni/temiz modülde sessiz except: pass yasak: {rel} ({except_pass_count})",
                )
                self.assertEqual(
                    studio_ref_count,
                    0,
                    f"Alt modülde self.studio.* ters bağımlılığı yasak: {rel} ({studio_ref_count})",
                )

    def test_no_root_backup_or_patch_scripts(self) -> None:
        for entry in ROOT_DIR.iterdir():
            if not entry.is_file():
                continue
            self.assertFalse(
                ".bak" in entry.name,
                f"Kök dizinde manuel yedek dosyası yasak: {entry.name}",
            )
            self.assertFalse(
                entry.name.startswith(("install_", "apply_")) and entry.suffix == ".py",
                f"Kök dizinde tek seferlik yama scripti yasak: {entry.name}",
            )


if __name__ == "__main__":
    unittest.main()
