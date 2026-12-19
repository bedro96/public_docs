"""Helpers for the chapter 07 tests: put labs/ch07_rag on sys.path (its modules have generic names like `common`) and load numbered scripts."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

LABS = Path(__file__).resolve().parents[1]
CH07 = LABS / "ch07_rag"
MODULES = ("common", "loaders", "chunking", "hybrid", "generation", "index_sync")


def use_chapter_modules() -> None:
    """Make `import common` resolve to labs/ch07_rag/common.py even if another chapter loaded a module with that name."""
    for name in MODULES:
        loaded = sys.modules.get(name)
        if loaded is not None and Path(getattr(loaded, "__file__", "")).parent != CH07:
            del sys.modules[name]
    if str(CH07) not in sys.path:
        sys.path.insert(0, str(CH07))


def load_script(name: str):
    """Scripts are named like 04_embeddings.py, which `import` cannot reach: load them by path."""
    use_chapter_modules()
    path = CH07 / name
    module_name = "lab_ch07_" + path.stem
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


use_chapter_modules()
