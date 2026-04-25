# -*- coding: utf-8 -*-
"""
PATRON! teslim ZIP üreteci.

Kullanım:
    python scripts/build_zip.py
    python scripts/build_zip.py --include-tests
    python scripts/build_zip.py --output-dir dist

Üretilen ZIP `patron-<version>.zip` adıyla `dist/` (varsayılan) altında
yer alır. İçerik temizdir: __pycache__, *.pyc, .git, dist, runs çıkartılır.
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
import zipfile
from pathlib import Path

# Modül kökü = bu scriptin bir üst klasörü
MODULE_ROOT = Path(__file__).resolve().parent.parent

EXCLUDE_DIRS = {
    "__pycache__", ".git", ".github", ".idea", ".vscode",
    "node_modules", "dist", "build",
}
EXCLUDE_FILES_SUFFIX = (".pyc", ".pyo", ".swp", ".swo", ".log")
EXCLUDE_FILES_NAMES = {".DS_Store", "Thumbs.db", "_smoke_chart.py", "_smoke_export.py"}
# eval/runs/ üretilen JSONL'ler hariç tutulur (büyük olabilir)
EXCLUDE_PATH_PARTS = {("project_docs", "eval", "runs")}


def read_version() -> str:
    manifest = MODULE_ROOT / "__manifest__.py"
    text = manifest.read_text(encoding="utf-8")
    # AST ile güvenli okuma
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and k.value == "version" and isinstance(v, ast.Constant):
                    return str(v.value)
    raise SystemExit("__manifest__.py içinde 'version' bulunamadı.")


def should_skip(rel: Path, include_tests: bool) -> bool:
    parts = rel.parts
    for part in parts:
        if part in EXCLUDE_DIRS:
            return True
    for excl_path in EXCLUDE_PATH_PARTS:
        if len(parts) >= len(excl_path) and parts[: len(excl_path)] == excl_path:
            return True
    name = rel.name
    if name in EXCLUDE_FILES_NAMES:
        return True
    if rel.suffix in EXCLUDE_FILES_SUFFIX:
        return True
    if not include_tests and len(parts) >= 1 and parts[0] == "tests":
        return True
    return False


def collect_files(include_tests: bool) -> list[Path]:
    out: list[Path] = []
    for path in MODULE_ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(MODULE_ROOT)
        if should_skip(rel, include_tests):
            continue
        out.append(rel)
    out.sort()
    return out


def build_zip(version: str, files: list[Path], output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_version = re.sub(r"[^0-9A-Za-z._-]", "_", version)
    zip_path = output_dir / f"patron-{safe_version}.zip"
    if zip_path.exists():
        zip_path.unlink()

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for rel in files:
            arc = Path("patron") / rel
            z.write(MODULE_ROOT / rel, arc.as_posix())
    return zip_path


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--output-dir", default="dist", help="ZIP'in yazılacağı klasör")
    p.add_argument("--include-tests", action="store_true", help="tests/ klasörünü de paketle")
    args = p.parse_args()

    version = read_version()
    files = collect_files(include_tests=args.include_tests)
    if not files:
        print("Paketlenecek dosya bulunamadı.", file=sys.stderr)
        return 1

    output_dir = (MODULE_ROOT.parent.parent / args.output_dir
                  if not Path(args.output_dir).is_absolute()
                  else Path(args.output_dir))

    zip_path = build_zip(version, files, output_dir)
    size_kb = zip_path.stat().st_size / 1024
    print(f"Sürüm:    {version}")
    print(f"Dosya:    {len(files)}")
    print(f"Çıktı:    {zip_path}")
    print(f"Boyut:    {size_kb:,.1f} KB")
    print(f"Test dahil: {args.include_tests}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
