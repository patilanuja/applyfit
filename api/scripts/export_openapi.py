"""Write the API's OpenAPI spec as JSON; the web app generates its client from it.

Run from api/: uv run python -m scripts.export_openapi ../web/lib/api/openapi.json
"""

import json
import sys
from pathlib import Path

from app.main import app


def main() -> None:
    # The spec doesn't depend on any setting. It's built before the file is
    # opened, so a failure leaves the old file in place.
    spec = json.dumps(app.openapi(), indent=2) + "\n"
    Path(sys.argv[1]).write_text(spec)


if __name__ == "__main__":
    main()
