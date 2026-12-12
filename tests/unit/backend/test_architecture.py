"""Enforce foundation import direction as modules are introduced."""

import ast
from pathlib import Path


def test_domain_modules_do_not_import_api_or_composition_root() -> None:
    package = Path(__file__).resolve().parents[3] / "apps/backend/src/datapulse"
    for path in (package / "modules").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            elif isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            for name in names:
                assert not name.startswith(("datapulse.api", "datapulse.main")), (
                    path,
                    name,
                )
