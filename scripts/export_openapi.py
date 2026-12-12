"""Export/check the backend-owned OpenAPI contract without starting a server."""

import argparse
import json
from pathlib import Path

from datapulse.core.config import Settings
from datapulse.main import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if the committed schema has drifted"
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = root / "apps/frontend/src/lib/api/openapi.json"
    app = create_app(Settings(environment="test", docs_enabled=True))
    content = json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not output.exists() or output.read_text() != content:
            raise SystemExit(
                "OpenAPI contract has drifted. Run npm run api:generate in apps/frontend."
            )
        print("OpenAPI contract matches the backend.")
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(content)
        print("Exported apps/frontend/src/lib/api/openapi.json")


if __name__ == "__main__":
    main()
