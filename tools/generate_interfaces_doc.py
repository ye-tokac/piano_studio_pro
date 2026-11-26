#!/usr/bin/env python3
"""AST tabanlı otomatik INTERFACES.md üreteci.

Kullanım:
    .venv/bin/python tools/generate_interfaces_doc.py
    .venv/bin/python tools/generate_interfaces_doc.py --check
"""

from __future__ import annotations

import argparse
import ast
import pathlib
import sys
from typing import Iterable

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT_DIR / "INTERFACES.md"

LAYER_ORDER: list[tuple[str, str]] = [
    ("root", "Giriş Noktası, Bootstrap ve Cepheler"),
    ("src/utils", "1. Yardımcılar, Sabitler ve UI Şemaları (`src/utils/`)"),
    ("src/storage", "2. Kalıcılık ve Profil Depoları (`src/storage/`)"),
    ("src/audio", "3. Ses ve DSP Motorları (`src/audio/`)"),
    ("src/midi", "4. MIDI, Klavye Köprüsü ve Parça Ayrıştırıcı (`src/midi/`)"),
    ("src/education", "5. Başsız Eğitim ve Şelale Motorları (`src/education/`)"),
    ("src/ui/widgets", "6. Saf Görsel Bileşenler (`src/ui/widgets/`)"),
    ("src/ui/views", "7. Görünümler ve `pyqtSignal` Sözleşmeleri (`src/ui/views/`)"),
    ("src/ui/controllers", "8. Alan Denetleyicileri (`src/ui/controllers/`)"),
    ("src/ui", "9. Ana Pencere, Chrome, Kablolama ve Oturum (`src/ui/`)"),
]


def _classify_layer(rel_posix: str) -> str:
    if rel_posix in ("piano_studio_pro.py", "src/bootstrap.py"):
        return "root"
    for prefix in (
        "src/ui/widgets/",
        "src/ui/views/",
        "src/ui/controllers/",
        "src/ui/",
        "src/utils/",
        "src/storage/",
        "src/audio/",
        "src/midi/",
        "src/education/",
    ):
        if rel_posix.startswith(prefix):
            return prefix.rstrip("/")
    return "root"


def _unparse(node: ast.AST | None) -> str:
    if node is None:
        return ""
    return ast.unparse(node)


def _format_args(args: ast.arguments, drop_self: bool = False) -> str:
    parts: list[str] = []
    pos_args = list(args.posonlyargs) + list(args.args)
    if drop_self and pos_args and pos_args[0].arg in ("self", "cls"):
        pos_args = pos_args[1:]

    defaults = [None] * (len(pos_args) - len(args.defaults)) + list(args.defaults)
    for arg, default in zip(pos_args, defaults):
        s = arg.arg
        if arg.annotation is not None:
            s += f": {_unparse(arg.annotation)}"
        if default is not None:
            s += f" = {_unparse(default)}"
        parts.append(s)

    if args.vararg is not None:
        s = f"*{args.vararg.arg}"
        if args.vararg.annotation is not None:
            s += f": {_unparse(args.vararg.annotation)}"
        parts.append(s)
    elif args.kwonlyargs:
        parts.append("*")

    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        s = arg.arg
        if arg.annotation is not None:
            s += f": {_unparse(arg.annotation)}"
        if default is not None:
            s += f" = {_unparse(default)}"
        parts.append(s)

    if args.kwarg is not None:
        s = f"**{args.kwarg.arg}"
        if args.kwarg.annotation is not None:
            s += f": {_unparse(args.kwarg.annotation)}"
        parts.append(s)

    return ", ".join(parts)


def _format_func_sig(node: ast.FunctionDef | ast.AsyncFunctionDef, drop_self: bool = False) -> str:
    prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
    arg_str = _format_args(node.args, drop_self=drop_self)
    ret = f" -> {_unparse(node.returns)}" if node.returns is not None else ""
    return f"{prefix}{node.name}({arg_str}){ret}"


def _is_dataclass(cls_node: ast.ClassDef) -> bool:
    for dec in cls_node.decorator_list:
        txt = _unparse(dec)
        if txt == "dataclass" or txt.startswith("dataclass(") or txt.endswith(".dataclass"):
            return True
    return False


def _extract_class_section(cls_node: ast.ClassDef) -> list[str]:
    bases = ", ".join(_unparse(b) for b in cls_node.bases)
    header = f"#### `class {cls_node.name}({bases})`" if bases else f"#### `class {cls_node.name}`"
    lines: list[str] = [header]

    doc = ast.get_docstring(cls_node)
    if doc:
        lines.append(f"*{doc.splitlines()[0].strip()}*")

    signals: list[str] = []
    dc_fields: list[str] = []
    methods: list[str] = []
    is_dc = _is_dataclass(cls_node)

    for item in cls_node.body:
        if isinstance(item, ast.Assign) and isinstance(item.value, ast.Call):
            fn_name = _unparse(item.value.func)
            if fn_name.endswith("pyqtSignal"):
                sig_args = ", ".join(_unparse(a) for a in item.value.args)
                for target in item.targets:
                    if isinstance(target, ast.Name) and not target.id.startswith("_"):
                        signals.append(f"`{target.id}({sig_args})`")
        elif is_dc and isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
            if not item.target.id.startswith("_"):
                ann = _unparse(item.annotation)
                dc_fields.append(f"`{item.target.id}: {ann}`")
        elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if item.name == "__init__" or not item.name.startswith("_"):
                methods.append(f"`{_format_func_sig(item, drop_self=True)}`")

    if signals:
        lines.append(f"- **Signals:** {', '.join(signals)}")
    if dc_fields:
        lines.append(f"- **Fields:** {', '.join(dc_fields)}")
    if methods:
        lines.append("- **Methods:**")
        for m in methods:
            lines.append(f"  - {m}")
    lines.append("")
    return lines


def _extract_module_summary(path: pathlib.Path) -> str | None:
    rel = path.relative_to(ROOT_DIR).as_posix()
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=rel)

    has_public = any(
        isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_")
        for n in tree.body
    )
    if not has_public:
        return None

    doc = ast.get_docstring(tree)
    summary = doc.splitlines()[0].strip() if doc else "—"
    return f"- `{rel}`: {summary}"


def _extract_module_section(path: pathlib.Path) -> list[str]:
    rel = path.relative_to(ROOT_DIR).as_posix()
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=rel)

    classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]
    funcs = [
        n
        for n in tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_")
    ]
    if not classes and not funcs:
        return []

    lines: list[str] = [f"### `{rel}`"]
    doc = ast.get_docstring(tree)
    if doc:
        lines.append(f"> {doc.splitlines()[0].strip()}")
        lines.append("")

    for cls_node in classes:
        lines.extend(_extract_class_section(cls_node))

    if funcs:
        lines.append("**Public Functions:**")
        for fn in funcs:
            lines.append(f"- `{_format_func_sig(fn, drop_self=False)}`")
        lines.append("")

    return lines


def _collect_project_files() -> Iterable[pathlib.Path]:
    for path in sorted(ROOT_DIR.rglob("*.py")):
        rel_parts = path.relative_to(ROOT_DIR).parts
        if ".venv" in rel_parts or "__pycache__" in rel_parts:
            continue
        if rel_parts[0] in ("tests", "tools"):
            continue
        if path.name == "__init__.py":
            continue
        yield path


def generate_interfaces_markdown() -> str:
    """Tüm proje modüllerini AST ile tarayıp INTERFACES.md içeriğini üretir."""
    grouped: dict[str, list[pathlib.Path]] = {key: [] for key, _ in LAYER_ORDER}
    for path in _collect_project_files():
        rel = path.relative_to(ROOT_DIR).as_posix()
        grouped[_classify_layer(rel)].append(path)

    out: list[str] = [
        "# Piano Studio Pro — Modül ve Arayüz Sözleşmeleri (`INTERFACES.md`)",
        "",
        "> Bu dosya [`tools/generate_interfaces_doc.py`](tools/generate_interfaces_doc.py) tarafından AST ile otomatik üretilmiştir. Elle düzenlemeyin.",
        ">",
        "> Yeniden üretmek için: `.venv/bin/python tools/generate_interfaces_doc.py`",
        "",
        "## Katman Bağımlılık Akışı (DAG)",
        "",
        "`src/utils/` → `src/storage/` · `src/audio/` · `src/midi/` → `src/education/` → `src/ui/widgets/` → `src/ui/views/` → `src/ui/controllers/` → `src/ui/main_window.py`",
        "",
        "## Modül Haritası (Hızlı İndeks)",
        "",
    ]

    for layer_key, layer_title in LAYER_ORDER:
        summaries = [
            item
            for path in sorted(grouped.get(layer_key, []))
            if (item := _extract_module_summary(path)) is not None
        ]
        if summaries:
            out.append(f"**{layer_title}**")
            out.extend(summaries)
            out.append("")

    for layer_key, layer_title in LAYER_ORDER:
        files = grouped.get(layer_key, [])
        section_lines: list[str] = []
        for path in sorted(files):
            section_lines.extend(_extract_module_section(path))
        if section_lines:
            out.append(f"## {layer_title}")
            out.append("")
            out.extend(section_lines)

    return "\n".join(out).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AST ile INTERFACES.md üretir veya güncelliğini denetler.")
    parser.add_argument("--output", type=pathlib.Path, default=DEFAULT_OUTPUT, help="Çıktı Markdown dosya yolu")
    parser.add_argument("--check", action="store_true", help="Dosya güncel değilse sıfır olmayan çıkış kodu döner")
    args = parser.parse_args(argv)

    rendered = generate_interfaces_markdown()
    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.exists() else ""
        if current != rendered:
            print(f"[!] {args.output.name} güncel değil. Yeniden üretmek için: .venv/bin/python tools/generate_interfaces_doc.py")
            return 1
        print(f"[OK] {args.output.name} güncel.")
        return 0

    args.output.write_text(rendered, encoding="utf-8")
    print(f"[OK] {args.output.relative_to(ROOT_DIR)} üretildi ({len(rendered.splitlines())} satır).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
