"""Write the OpenAPI schema to contract/openapi.json (source for the generated mobile TS client)."""

import json
from pathlib import Path

from parking.main import app

OUT = Path(__file__).resolve().parents[2] / "contract" / "openapi.json"

if __name__ == "__main__":
    OUT.write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
