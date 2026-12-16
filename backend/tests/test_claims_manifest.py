"""CI freshness guard for docs/competition/claims.json (Ticket 01)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
CLAIMS_PATH = REPO_ROOT / "docs" / "competition" / "claims.json"

sys.path.insert(0, str(BACKEND_DIR))

from scripts.claims_manifest import build_manifest  # noqa: E402


def test_competition_claims_manifest_exists_and_is_fresh() -> None:
    assert CLAIMS_PATH.exists(), "docs/competition/claims.json missing; run python scripts/claims_manifest.py"
    recorded = json.loads(CLAIMS_PATH.read_text(encoding="utf-8"))
    fresh = build_manifest()
    assert recorded == fresh, "docs/competition/claims.json is stale; re-run python scripts/claims_manifest.py"
