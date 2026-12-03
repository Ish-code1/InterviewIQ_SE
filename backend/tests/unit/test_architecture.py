"""AST-based architecture and code-hygiene enforcement tests."""

import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2] / "app"


def _iter_py_files() -> list[Path]:
    return [p for p in APP_ROOT.rglob("*.py") if "__pycache__" not in p.parts]


def _extract_imports(tree: ast.AST) -> list[str]:
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    return imports


def _module_name(path: Path) -> str | None:
    rel = path.relative_to(APP_ROOT)
    if len(rel.parts) >= 2 and rel.parts[0] == "modules":
        return rel.parts[1]
    return None


def test_routers_do_not_import_persistence_or_infrastructure() -> None:
    """Routers must only talk to services and schemas."""
    for path in _iter_py_files():
        if path.name != "router.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for mod in _extract_imports(tree):
            assert not mod.startswith("app.persistence"), f"{path} imports {mod}"
            assert not mod.startswith("app.infrastructure"), f"{path} imports {mod}"
            assert not mod.startswith("sqlalchemy"), f"{path} imports {mod}"


def test_services_do_not_import_infra_or_sqlalchemy() -> None:
    """Services must depend on domain ports, never SQLAlchemy or concrete infra."""
    for path in _iter_py_files():
        if path.name != "service.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for mod in _extract_imports(tree):
            assert not mod.startswith("app.persistence"), f"{path} imports {mod}"
            assert not mod.startswith("app.infrastructure"), f"{path} imports {mod}"
            assert not mod.startswith("sqlalchemy"), f"{path} imports {mod}"


def test_sdks_only_in_infrastructure_llm() -> None:
    """External LLM SDK imports are restricted to infrastructure/llm."""
    for path in _iter_py_files():
        rel = path.relative_to(APP_ROOT)
        if rel.parts[:2] == ("infrastructure", "llm"):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for mod in _extract_imports(tree):
            assert not mod.startswith("google.genai"), f"{path} imports {mod}"
            assert not mod.startswith("google"), f"{path} imports {mod}"


def test_no_cross_module_internal_imports() -> None:
    """Modules may only import another module's service or schemas, never internals."""
    for path in _iter_py_files():
        own_mod = _module_name(path)
        if own_mod is None:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for mod in _extract_imports(tree):
            if not mod.startswith("app.modules."):
                continue
            parts = mod.split(".")
            if len(parts) < 3:
                continue
            target_mod = parts[2]
            if target_mod == own_mod:
                continue
            allowed = {f"app.modules.{target_mod}.service", f"app.modules.{target_mod}.schemas"}
            assert mod in allowed, f"{path} imports internal module {mod}"


def test_file_and_function_size_limits() -> None:
    """Enforce max 300 lines per file and max 40 lines per function."""
    for path in _iter_py_files():
        lines = path.read_text(encoding="utf-8").splitlines()
        assert len(lines) <= 300, f"{path} has {len(lines)} lines (>300)"
        tree = ast.parse("\n".join(lines))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.end_lineno:
                length = node.end_lineno - node.lineno + 1
                assert length <= 40, f"{path}:{node.name} has {length} lines (>40)"
