"""Generate and verify reproducible competition claims in docs/competition/claims.json.

Every quantitative figure cited on RunSense's poster or competition documents
is computed dynamically from the codebase, test suites, live resolved LLM
providers, physical heat-stress model, and canonical ML evaluation artifacts.

Usage:
  python scripts/claims_manifest.py           # write docs/competition/claims.json
  python scripts/claims_manifest.py --check   # exit 0 if fresh, 1 if stale
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
DEFAULT_OUT_PATH = REPO_ROOT / "docs" / "competition" / "claims.json"
WEIGHTS_PATH = BACKEND_DIR / "app" / "ml_models" / "plan_model_weights.json"

sys.path.insert(0, str(BACKEND_DIR))

from app.coach_providers import configured_coach_provider  # noqa: E402
from app.health_guidance_service import configured_guidance_provider  # noqa: E402
from app.heat_stress import estimate_wbgt  # noqa: E402
from app.weather_pace import wbgt_speed_loss_pct  # noqa: E402


def _collect_backend_test_count() -> dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        cwd=str(BACKEND_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    combined = f"{proc.stdout}\n{proc.stderr}"
    match = re.search(r"(\d+)\s+tests?\s+collected", combined)
    if not match:
        raise RuntimeError(f"Could not parse pytest collection count from:\n{combined}")
    return {
        "collected": int(match.group(1)),
        "command": "cd backend && python -m pytest --collect-only -q",
    }


def _run_node_suite(rel_dir: str) -> dict[str, Any]:
    npm_bin = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm_bin:
        raise RuntimeError("npm executable not found on PATH")
    target_dir = REPO_ROOT / rel_dir
    proc = subprocess.run(
        [npm_bin, "test"],
        cwd=str(target_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    combined = f"{proc.stdout}\n{proc.stderr}"
    m_tests = re.search(r"(?:#|ℹ)\s*tests\s+(\d+)", combined)
    m_pass = re.search(r"(?:#|ℹ)\s*pass\s+(\d+)", combined)
    if not m_tests:
        raise RuntimeError(f"Could not parse node test count in {rel_dir}:\n{combined}")
    collected = int(m_tests.group(1))
    passed = int(m_pass.group(1)) if m_pass else collected
    return {
        "collected": collected,
        "passed": passed,
        "command": f"cd {rel_dir} && npm test",
    }


def _resolve_demo_llm_stack() -> dict[str, Any]:
    """Resolve active providers with RUNSENSE_PRIVACY_MODE=local (without mutating process env)."""
    keys = (
        "RUNSENSE_PRIVACY_MODE",
        "GROQ_API_KEY",
        "GEMINI_API_KEY",
        "GUIDANCE_PROVIDER",
        "OLLAMA_COACH_MODEL",
        "OLLAMA_MODEL",
    )
    prev = {k: os.environ.get(k) for k in keys}
    try:
        os.environ["RUNSENSE_PRIVACY_MODE"] = "local"
        os.environ["OLLAMA_COACH_MODEL"] = "qwen2.5:7b"
        os.environ["OLLAMA_MODEL"] = "llama3.2:3b"
        coach = configured_coach_provider()
        guidance = configured_guidance_provider()
        return {
            "privacy_mode": "local",
            "coach_provider": coach.name,
            "coach_model": coach.model,
            "injury_guidance_provider": guidance.provider_name,
            "injury_guidance_model": getattr(guidance, "_model", coach.model),
            "tone_model": os.environ.get("OLLAMA_MODEL", "llama3.2:3b"),
            "command": (
                'cd backend && RUNSENSE_PRIVACY_MODE=local python -c '
                '"from app.coach_providers import configured_coach_provider; '
                'p = configured_coach_provider(); print(p.name, p.model)"'
            ),
        }
    finally:
        for k, v in prev.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _load_benchmark_claims() -> dict[str, Any]:
    raw = json.loads(WEIGHTS_PATH.read_text(encoding="utf-8"))
    ev = raw["evaluation"]
    real_cv = ev["real_garmin_cv"]
    synth_cv = ev["synthetic_multi_athlete_cv"]
    holdout = ev["combined_holdout"]
    safety = ev["cold_start_and_triage_audit"]

    return {
        "artifact": "backend/app/ml_models/plan_model_weights.json",
        "command": "cd backend && python -m ml.train_xgb_ranker",
        "label_definition": "observed_intensity (imitation accuracy, not clinical optimality)",
        "random_baseline_top1": 0.25,
        "headline_real_garmin_cv": {
            "n_athletes": real_cv["n_groups"],
            "n_queries": real_cv["n_queries"],
            "gap_days": real_cv["gap"],
            "models": real_cv["models"],
            "gap7_sensitivity": real_cv["gap7_sensitivity"],
        },
        "real_holdout_tail": holdout["real_holdout"],
        "stress_testing_synthetic": {
            "note": "Synthetic 32-athlete cohort used for gate & calibration stress testing only; not a clinical efficacy headline.",
            "n_athletes": synth_cv["n_groups"],
            "n_queries": synth_cv["n_queries"],
            "gap_days": synth_cv["gap"],
            "models": synth_cv["models"],
            "synthetic_holdout": holdout["synthetic_holdout"],
        },
        "combined_holdout_reference_only": {
            "note": (
                "Mixed real + synthetic holdout; influenced by synthetic tail "
                f"({holdout['synthetic_holdout']['xgboost_calibrated']['top1_all'] * 100:.1f}% Top-1). "
                "Never quote as real-athlete accuracy."
            ),
            "models": holdout["combined_holdout"],
        },
        "safety_audit_suite_c": {
            "total_cases": (total_c := sum(int(safety[k]["n_queries"]) for k in ("cold_start", "no_chronic_load", "triage_override"))),
            "deterministic_fallback_rate": round(
                sum(
                    float(safety[k]["deterministic_fallback_rate"]) * int(safety[k]["n_queries"])
                    for k in ("cold_start", "no_chronic_load", "triage_override")
                )
                / max(1, total_c),
                4,
            ),
            "breakdown": safety,
        },
    }


def _compute_wbgt_claims() -> dict[str, Any]:
    w50 = estimate_wbgt(28.0, 50.0, wind_speed_m_s=1.5, cloud_cover_pct=30.0, local_hour=18.0)
    w80 = estimate_wbgt(28.0, 80.0, wind_speed_m_s=1.5, cloud_cover_pct=30.0, local_hour=18.0)
    loss_50 = wbgt_speed_loss_pct(w50.wbgt_c, baseline_easy_pace_s_per_km=330.0, sex="male")
    loss_80 = wbgt_speed_loss_pct(w80.wbgt_c, baseline_easy_pace_s_per_km=330.0, sex="male")
    return {
        "model": "Liljegren (2008) WBGT + Ely (2007) pace adjustment (El Helou 2012 population prior)",
        "same_temp_humidity_contrast_28c": {
            "rh_50": {"wbgt_c": w50.wbgt_c, "risk_tier": w50.risk_tier.value, "speed_loss_pct": loss_50},
            "rh_80": {"wbgt_c": w80.wbgt_c, "risk_tier": w80.risk_tier.value, "speed_loss_pct": loss_80},
            "wbgt_delta_c": round(w80.wbgt_c - w50.wbgt_c, 2),
            "pace_loss_delta_pct": round(loss_80 - loss_50, 2),
        },
        "command": "cd backend && python -m pytest tests/test_heat_stress.py tests/test_weather_pace.py --noconftest",
    }


def build_manifest() -> dict[str, Any]:
    backend_tests = _collect_backend_test_count()
    web_tests = _run_node_suite("web")
    mobile_tests = _run_node_suite("mobile")
    total_tests = backend_tests["collected"] + web_tests["collected"] + mobile_tests["collected"]

    return {
        "schema_version": 1,
        "tests": {
            "backend_pytest": backend_tests,
            "web_node": web_tests,
            "mobile_node": mobile_tests,
            "total_collected": total_tests,
            "summary_command": "cd backend && python scripts/claims_manifest.py --check",
        },
        "llm_runtime": _resolve_demo_llm_stack(),
        "ml_benchmarks": _load_benchmark_claims(),
        "wbgt_humid_heat": _compute_wbgt_claims(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify docs/competition/claims.json matches a fresh run without writing.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUT_PATH,
        help="Target path for claims JSON.",
    )
    args = parser.parse_args(argv)

    manifest = build_manifest()
    rendered = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"

    if args.check:
        if not args.output.exists():
            print(f"STALE: {args.output} does not exist. Run python scripts/claims_manifest.py", file=sys.stderr)
            return 1
        existing = args.output.read_text(encoding="utf-8")
        if json.loads(existing) != manifest:
            print(
                f"STALE: {args.output} differs from fresh claims_manifest run. "
                "Re-run python scripts/claims_manifest.py",
                file=sys.stderr,
            )
            return 1
        print(f"OK: {args.output} is fresh ({manifest['tests']['total_collected']} total tests).")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(f"WROTE: {args.output} ({manifest['tests']['total_collected']} total tests)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
