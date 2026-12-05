"""Spec 012 AC-12b: only the gateway may import the hosted client, so every hosted call goes
through local-only mode, redaction and the audit log."""

import ast
from pathlib import Path

import lumen

HOSTED_CLIENT = "lumen.privacy.openai"
GATEWAY = "lumen.privacy.hosted"
SOURCE = Path(lumen.__file__).parent


def _module(path: Path) -> str:
    parts = path.relative_to(SOURCE).with_suffix("").parts
    return ".".join(("lumen", *(parts[:-1] if parts[-1] == "__init__" else parts)))


def _imports(tree: ast.AST, module: str, is_package: bool) -> set[str]:
    """Every module a file imports, with relative imports resolved against its package."""
    package = module.split(".") if is_package else module.split(".")[:-1]
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            # `from .openai import X` and `from . import openai` name the module relatively.
            base = package[: len(package) - node.level + 1] if node.level else []
            parent = ".".join([*base, *(node.module.split(".") if node.module else [])])
            found.add(parent)
            found.update(f"{parent}.{alias.name}" for alias in node.names)
    return found


def test_ac12b_only_the_gateway_imports_the_hosted_client() -> None:
    importers = {
        _module(path)
        for path in SOURCE.rglob("*.py")
        if any(
            name == HOSTED_CLIENT or name.startswith(HOSTED_CLIENT + ".")
            for name in _imports(
                ast.parse(path.read_text()), _module(path), path.name == "__init__.py"
            )
        )
    }
    assert importers <= {GATEWAY}
