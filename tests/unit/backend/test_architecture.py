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


def test_modules_only_import_public_interfaces_and_platform_is_independent() -> None:
    import importlib.util

    package = Path(__file__).resolve().parents[3] / "apps/backend/src/datapulse"
    for path in package.rglob("*.py"):
        parts = path.relative_to(package).parts
        owner = parts[1] if parts[0] == "modules" and len(parts) > 2 else None
        package_name = "datapulse." + ".".join(parts[:-1])
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.ImportFrom):
                name = node.module or ""
                if node.level:
                    name = importlib.util.resolve_name("." * node.level + name, package_name)
                names.append(name)
                if name in {"datapulse", "datapulse.modules"}:
                    names.extend(name + "." + alias.name for alias in node.names)
            elif isinstance(node, ast.Import):
                names.extend(alias.name for alias in node.names)
            for name in names:
                if parts[0] == "core":
                    assert not name.startswith("datapulse.modules"), (path, name)
                if owner and name.startswith("datapulse.modules."):
                    imported = name.split(".")
                    if imported[2] != owner:
                        assert len(imported) >= 4 and imported[3] == "public", (path, name)


def test_single_migration_head_and_runtime_revision_agree() -> None:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    from datapulse.core.database import SCHEMA_REVISION

    root = Path(__file__).resolve().parents[3]
    scripts = ScriptDirectory.from_config(Config(str(root / "apps/backend/alembic.ini")))
    assert scripts.get_heads() == [SCHEMA_REVISION]
