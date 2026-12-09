"""Run every example script as a subprocess and check it exits 0."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = sorted(p for p in (ROOT / "examples").rglob("*.py") if not p.name.startswith("_"))
TIMEOUT = 120


def _needs_faiss(path: Path) -> bool:
    return "import faiss" in path.read_text(encoding="utf-8")


def _has_faiss() -> bool:
    try:
        import faiss  # noqa: F401
    except ImportError:
        return False
    return True


def test_examples_exist():
    assert len(EXAMPLES) >= 30


@pytest.mark.parametrize("script", EXAMPLES, ids=[str(p.relative_to(ROOT / "examples")) for p in EXAMPLES])
def test_example_runs(script: Path):
    if _needs_faiss(script) and not _has_faiss():
        pytest.skip("faiss-cpu not installed")
    env = dict(os.environ, PYTHONHASHSEED="0")
    proc = subprocess.run([sys.executable, str(script)], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=TIMEOUT)
    assert proc.returncode == 0, f"{script} exited {proc.returncode}\n{proc.stdout[-2000:]}\n{proc.stderr[-4000:]}"


@pytest.mark.parametrize("script", EXAMPLES, ids=[str(p.relative_to(ROOT / "examples")) for p in EXAMPLES])
def test_example_has_header_docstring(script: Path):
    text = script.read_text(encoding="utf-8").lstrip()
    if text.startswith("#!"):
        text = text.split("\n", 1)[1].lstrip()
    assert text.startswith(('"""', "'''")), f"{script} has no header docstring"
    assert "book/chapters/" in text.split('"""')[1] or "book/chapters/" in text[:2000]
