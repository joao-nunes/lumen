"""Spec 012 AC-12b: only the gateway may import the hosted client, so every hosted call goes
through local-only mode, redaction and the audit log."""

import ast
from pathlib import Path

import lumen

HOSTED_CLIENT = "lumen.privacy.openai"
GATEWAY = "lumen.privacy.hosted"
SOURCE = Path(lumen.__file__).parent


def _module(path: Path) -> str:
    return ".".join(("lumen", *path.relative_to(SOURCE).with_suffix("").parts))


def _imports(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def test_ac12b_only_the_gateway_imports_the_hosted_client() -> None:
    importers = {
        _module(path)
        for path in SOURCE.rglob("*.py")
        if any(
            name == HOSTED_CLIENT or name.startswith(HOSTED_CLIENT + ".")
            for name in _imports(ast.parse(path.read_text()))
        )
    }
    assert importers <= {GATEWAY}
