"""
Export the OpenAPI schema for the Job Application Tracker.

    uv run python -m scripts.export_openapi
"""

import json
from pathlib import Path

from app.main import app

schema = app.openapi()

out_dir = Path("contracts")
out_dir.mkdir(exist_ok=True)
out_path = out_dir / "openapi.json"
out_path.write_text(json.dumps(schema, indent=2))

print(f"Exported OpenAPI schema → {out_path}")
print(f"  Title:     {schema['info']['title']}")
print(f"  Version:   {schema['info']['version']}")
print(f"  Endpoints: {len(schema['paths'])}")
