from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vcare_app.services import build_service_container


def main() -> None:
    container = build_service_container(app_root=ROOT)
    payload = container.exports.export_bundle()
    export_dir = ROOT / "exports"
    export_dir.mkdir(exist_ok=True)
    output_path = export_dir / "vcare-study-export.json"
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {output_path}")


if __name__ == "__main__":
    main()

