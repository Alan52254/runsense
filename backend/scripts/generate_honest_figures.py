"""Generate minimalist, A1-legible scientific SVG + PNG (320 DPI) figures.

All metrics are loaded directly from canonical ML, calibration, physical-model,
and agent-evaluation outputs (`plan_model_weights.json`, `suite_a_conformal_curve.json`,
`retrain_before_after.json`, `agent-eval.json`, `claims.json`, `app.heat_stress`,
and `app.weather_pace`). Charts intentionally contain only axes, units, numeric
values, reference lines, and concise legends — explanatory prose belongs in
the poster text (`docs/competition/poster-conclusions-sepia.md`).
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _BACKEND_DIR.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.heat_stress import estimate_wbgt  # noqa: E402
from app.weather_pace import speed_loss_pct, wbgt_speed_loss_pct  # noqa: E402

_WEIGHTS_PATH = _BACKEND_DIR / "app" / "ml_models" / "plan_model_weights.json"
_CLAIMS_PATH = _REPO_ROOT / "docs" / "competition" / "claims.json"
_AGENT_EVAL_PATH = _REPO_ROOT / "docs" / "competition" / "agent-eval.json"
_SUITE_A_CURVE_PATH = _REPO_ROOT / "docs" / "competition" / "suite_a_conformal_curve.json"
_RETRAIN_PATH = _REPO_ROOT / "docs" / "competition" / "retrain_before_after.json"
_FIGURES_DIR = _REPO_ROOT / "docs" / "competition" / "figures"

_NAVY = "#1E293B"
_SLATE = "#475569"
_MUTED = "#64748B"
_LIGHT_BG = "#F8FAFC"
_GRID = "#E2E8F0"
_BLUE = "#2563EB"
_LIGHT_BLUE = "#60A5FA"
_TEAL = "#0D9488"
_AMBER = "#D97706"
_CORAL = "#DC2626"
_DARK_RED = "#991B1B"


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Microsoft JhengHei", "DejaVu Sans", "Arial"],
            "axes.unicode_minus": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": _NAVY,
            "axes.linewidth": 1.3,
            "xtick.color": _NAVY,
            "ytick.color": _NAVY,
            "text.color": _NAVY,
            "svg.fonttype": "none",
        }
    )


def _save_both(fig: plt.Figure, stem: str, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    svg_path = out_dir / f"{stem}.svg"
    png_path = out_dir / f"{stem}.png"
    fig.savefig(svg_path, format="svg", bbox_inches="tight", pad_inches=0.16)
    fig.savefig(png_path, format="png", dpi=320, bbox_inches="tight", pad_inches=0.16)
    plt.close(fig)
    return svg_path, png_path


def _style_axis(ax: plt.Axes, *, grid_axis: str = "both") -> None:
    ax.grid(axis=grid_axis, color=_GRID)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def _plot_suite_a_panel(
    ax: plt.Axes,
    models: dict,
    *,
    random_top1: float,
    title: str,
    ylim: float,
) -> None:
    keys = ["deterministic", "logistic_regression", "xgboost_raw", "xgboost_calibrated"]
    labels = ["Random", "Det.", "LogReg", "XGB\nRaw", "XGB\nPlatt"]
    top1 = [random_top1 * 100.0] + [float(models[k]["top1_all"]) * 100.0 for k in keys]
    mrr = [0.0] + [float(models[k]["mrr_all"]) * 100.0 for k in keys]

    x = list(range(len(labels)))
    w = 0.35
    bars_top1 = ax.bar(
        [i - w / 2 if i > 0 else i for i in x],
        top1,
        width=w,
        color=[_MUTED] + [_BLUE] * len(keys),
        label="Top-1 All (%)",
        edgecolor=_NAVY,
        linewidth=0.8,
    )
    bars_mrr = ax.bar(
        [i + w / 2 if i > 0 else i for i in x],
        mrr,
        width=[w if i > 0 else 0.0 for i in x],
        color="#F59E0B",
        label="MRR All (x100)",
        edgecolor=_NAVY,
        linewidth=0.8,
    )
    ax.axhline(random_top1 * 100.0, color=_CORAL, linestyle="--", linewidth=1.6, label=f"Random ({random_top1 * 100:.0f}%)")

    for b, val in zip(bars_top1, top1):
        ax.text(
            b.get_x() + b.get_width() / 2,
            b.get_height() + 1.2,
            f"{val:.1f}",
            ha="center",
            va="bottom",
            fontsize=9.2,
            fontweight="bold",
        )
    for idx, (b, val) in enumerate(zip(bars_mrr, mrr)):
        if idx == 0:
            continue
        ax.text(
            b.get_x() + b.get_width() / 2,
            b.get_height() + 1.2,
            f"{val:.1f}",
            ha="center",
            va="bottom",
            fontsize=9.2,
            color="#92400E",
            fontweight="bold",
        )

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=11.0, fontweight="bold")
    ax.set_ylim(0, ylim)
    ax.set_ylabel("Score (%)", fontsize=12.0, fontweight="bold")
    ax.set_title(title, fontsize=13.0, fontweight="bold", pad=8)
    _style_axis(ax, grid_axis="y")
    ax.legend(loc="upper left", fontsize=10.0, frameon=True, facecolor="white")


def _generate_fig1_real_benchmark(weights: dict, claims: dict, out_dir: Path) -> tuple[Path, Path]:
    ev = weights["evaluation"]
    real_cv = ev["real_garmin_cv"]
    real_tail = ev["combined_holdout"]["real_holdout"]
    n_cv = int(real_cv["n_queries"])
    n_tail = int(real_tail["deterministic"]["n_queries"])
    random_top1 = float(claims.get("ml_benchmarks", {}).get("random_baseline_top1", 0.25))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 5.1))
    fig.subplots_adjust(wspace=0.24, top=0.81, bottom=0.16)
    fig.suptitle("Real Single-Athlete Garmin Benchmark (Suite A)", fontsize=15.0, fontweight="bold", y=0.95)

    _plot_suite_a_panel(
        ax1,
        real_cv["models"],
        random_top1=random_top1,
        title=f"Forward-Time CV (n={n_cv}, gap={int(real_cv['gap'])})",
        ylim=82.0,
    )
    _plot_suite_a_panel(
        ax2,
        real_tail,
        random_top1=random_top1,
        title=f"Holdout Tail (n={n_tail})",
        ylim=88.0,
    )
    return _save_both(fig, "fig1_real_benchmark_table", out_dir)


def _generate_fig2_reliability_risk_coverage(
    curve_data: dict, out_dir: Path
) -> tuple[Path, Path]:
    rel_bins = curve_data["reliability_calibrated"]
    mean_conf = [float(b["mean_confidence"]) * 100.0 for b in rel_bins]
    emp_acc = [float(b["empirical_rate"]) * 100.0 for b in rel_bins]
    counts = [int(b["count"]) for b in rel_bins]
    oof_ece = float(curve_data["oof_ece_5bin"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 5.0))
    fig.subplots_adjust(wspace=0.27, top=0.81, bottom=0.17)
    fig.suptitle(
        f"Real Suite A Calibration & Conformal Risk-Coverage (OOF n={int(curve_data['n_oof'])})",
        fontsize=15.0,
        fontweight="bold",
        y=0.95,
    )

    ax1.plot([0, 100], [0, 100], color=_MUTED, linestyle="--", linewidth=1.6, label="Ideal (y = x)")
    ax1.plot(
        mean_conf,
        emp_acc,
        marker="o",
        markersize=8.0,
        linewidth=2.6,
        color=_BLUE,
        label="XGBoost (Platt)",
    )
    offsets = [(0, -15), (-22, 10), (0, 9)]
    for idx, (cx, cy, cnt) in enumerate(zip(mean_conf, emp_acc, counts)):
        dx, dy = offsets[idx] if idx < len(offsets) else (0, 8)
        ax1.annotate(
            f"n={cnt}",
            xy=(cx, cy),
            xytext=(dx, dy),
            textcoords="offset points",
            ha="center",
            fontsize=10.2,
            fontweight="bold",
            color=_NAVY,
        )
    ax1.set_xlim(15, 75)
    ax1.set_ylim(0, 110)
    ax1.set_xlabel("Mean Predicted Confidence (%)", fontsize=12.0, fontweight="bold")
    ax1.set_ylabel("Empirical Accuracy (%)", fontsize=12.0, fontweight="bold")
    ax1.set_title(f"Reliability Diagram (OOF ECE = {oof_ece:.4f})", fontsize=13.0, fontweight="bold", pad=8)
    _style_axis(ax1)
    ax1.legend(loc="upper left", fontsize=10.0, frameon=True, facecolor="white")

    pts = curve_data["risk_coverage_curve"]
    covs = [float(p["coverage"]) * 100.0 for p in pts]
    risks = [float(p["selective_risk"]) * 100.0 for p in pts]
    ax2.plot(
        covs,
        risks,
        marker="o",
        markersize=6.2,
        linewidth=2.5,
        color=_CORAL,
        label="Selective Risk (%)",
    )
    ax2.axhline(75.0, color=_MUTED, linestyle="--", linewidth=1.6, label="Random Risk (75%)")
    ax2.set_xlim(-3, 105)
    ax2.set_ylim(-4, 105)
    ax2.set_xlabel("Coverage (%)", fontsize=12.0, fontweight="bold")
    ax2.set_ylabel("Selective Risk (%)", fontsize=12.0, fontweight="bold")
    ax2.set_title(f"Risk-Coverage Curve (AURC = {float(curve_data['aurc']):.3f})", fontsize=13.0, fontweight="bold", pad=8)
    _style_axis(ax2)
    ax2.legend(loc="lower right", fontsize=10.0, frameon=True, facecolor="white")

    return _save_both(fig, "fig2_real_reliability_risk_coverage", out_dir)


def _generate_fig3_wbgt_humidity_contrast(claims: dict, out_dir: Path) -> tuple[Path, Path]:
    rh_grid = list(range(30, 96, 5))
    el_prior = speed_loss_pct(28.0, "male")
    el_loss_28 = [el_prior for _ in rh_grid]
    wbgt_vals_28 = [
        estimate_wbgt(28.0, rh, wind_speed_m_s=1.5, cloud_cover_pct=30.0, local_hour=18.0).wbgt_c
        for rh in rh_grid
    ]
    ely_loss_28 = [
        wbgt_speed_loss_pct(w, baseline_easy_pace_s_per_km=330.0, sex="male", heat_exposure_days_14d=0)
        for w in wbgt_vals_28
    ]

    w50 = estimate_wbgt(28.0, 50.0, wind_speed_m_s=1.5, cloud_cover_pct=30.0, local_hour=18.0).wbgt_c
    w80 = estimate_wbgt(28.0, 80.0, wind_speed_m_s=1.5, cloud_cover_pct=30.0, local_hour=18.0).wbgt_c
    l50 = wbgt_speed_loss_pct(w50, baseline_easy_pace_s_per_km=330.0, sex="male")
    l80 = wbgt_speed_loss_pct(w80, baseline_easy_pace_s_per_km=330.0, sex="male")

    claims_wbgt = claims["wbgt_humid_heat"]["same_temp_humidity_contrast_28c"]
    assert round(w50, 2) == claims_wbgt["rh_50"]["wbgt_c"]
    assert round(w80, 2) == claims_wbgt["rh_80"]["wbgt_c"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.6, 5.0))
    fig.subplots_adjust(wspace=0.25, top=0.81, bottom=0.17)
    fig.suptitle("Humid-Heat Physics: Liljegren WBGT + Ely (2007)", fontsize=15.0, fontweight="bold", y=0.95)

    ax1.plot(rh_grid, ely_loss_28, color=_CORAL, linewidth=2.6, marker="o", label="Liljegren WBGT + Ely (2007)")
    ax1.plot(rh_grid, el_loss_28, color=_SLATE, linewidth=2.2, linestyle="--", label=f"El Helou Prior ({el_prior:.2f}%)")
    ax1.scatter([50, 80], [l50, l80], color=_DARK_RED, s=75, zorder=5)
    ax1.annotate(f"{l50:.2f}%", xy=(50, l50), xytext=(-14, 14), textcoords="offset points", ha="center", fontsize=10.2, fontweight="bold", color=_NAVY)
    ax1.annotate(f"{l80:.2f}%", xy=(80, l80), xytext=(-14, 14), textcoords="offset points", ha="center", fontsize=10.2, fontweight="bold", color=_DARK_RED)
    ax1.set_xlabel("Relative Humidity (%)", fontsize=12.0, fontweight="bold")
    ax1.set_ylabel("Speed Loss (%)", fontsize=12.0, fontweight="bold")
    ax1.set_title("Speed Loss vs. Humidity (28.0 °C, 18:00)", fontsize=13.0, fontweight="bold", pad=8)
    ax1.set_ylim(2.7, 6.2)
    _style_axis(ax1)
    ax1.legend(loc="lower right", fontsize=9.8, frameon=True, facecolor="white")

    ta_grid = [22 + 0.5 * i for i in range(27)]
    wbgt_78 = [
        estimate_wbgt(t, 78.0, wind_speed_m_s=1.5, cloud_cover_pct=20.0, local_hour=10.0).wbgt_c
        for t in ta_grid
    ]
    ax2.axhspan(30.0, 38.0, color="#FEE2E2", alpha=0.70, label="WBGT >= 30 °C")
    ax2.axhspan(28.0, 30.0, color="#FEF3C7", alpha=0.80, label="WBGT 28–30 °C")
    ax2.plot(ta_grid, wbgt_78, color=_NAVY, linewidth=2.6, label="WBGT (78% RH, 10:00)")
    ax2.plot(ta_grid, ta_grid, color=_MUTED, linestyle=":", linewidth=1.8, label="WBGT = Air Temp")
    ax2.axhline(30.0, color=_DARK_RED, linestyle="--", linewidth=1.5)
    ax2.axhline(28.0, color=_AMBER, linestyle="--", linewidth=1.4)
    ax2.set_xlabel("Dry-Bulb Temperature (°C)", fontsize=12.0, fontweight="bold")
    ax2.set_ylabel("Outdoor WBGT (°C)", fontsize=12.0, fontweight="bold")
    ax2.set_title("WBGT vs. Temperature (78% RH, 10:00)", fontsize=13.0, fontweight="bold", pad=8)
    ax2.set_ylim(20, 37)
    _style_axis(ax2)
    ax2.legend(loc="lower right", fontsize=9.8, frameon=True, facecolor="white")

    return _save_both(fig, "fig3_wbgt_humidity_contrast", out_dir)


def _generate_fig4_retrain_before_after(retrain: dict, out_dir: Path) -> tuple[Path, Path]:
    v1 = retrain["before_v1"]["stress_holdout"]
    v2 = retrain["after_v2"]["stress_holdout"]
    n_q = int(v2["n_queries"])

    archetypes = [
        ("healthy_rested", "Healthy\nRested"),
        ("humid_heat", "Humid\nHeat"),
        ("sleep_rhr_deficit", "Sleep &\nRHR"),
        ("female_humid_soreness", "Female\nHeat"),
        ("load_spike", "Load\nSpike"),
        ("soreness_high_hr", "High HR\n& Sore"),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2), gridspec_kw={"width_ratios": [1.45, 1.0]})
    fig.subplots_adjust(wspace=0.24, top=0.80, bottom=0.19)
    fig.suptitle(f"Runner-Problem Stress Holdout: XGBoost v1 vs. v2 (n={n_q})", fontsize=15.0, fontweight="bold", y=0.95)

    v1_arch = [float(v1["by_archetype"][k]["top1_accuracy"]) * 100.0 for k, _ in archetypes]
    v2_arch = [float(v2["by_archetype"][k]["top1_accuracy"]) * 100.0 for k, _ in archetypes]
    x1 = list(range(len(archetypes)))
    w = 0.33
    gap_offset = 0.19
    b1_a = ax1.bar([i - gap_offset for i in x1], v1_arch, width=w, color="#94A3B8", edgecolor=_NAVY, label="XGBoost v1")
    b2_a = ax1.bar([i + gap_offset for i in x1], v2_arch, width=w, color=_BLUE, edgecolor=_NAVY, label="XGBoost v2")

    for b, val in zip(b1_a, v1_arch):
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.4, f"{val:.1f}", ha="center", va="bottom", fontsize=8.6, fontweight="bold", color=_SLATE)
    for b, val in zip(b2_a, v2_arch):
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.4, f"{val:.1f}", ha="center", va="bottom", fontsize=8.6, fontweight="bold", color=_BLUE)

    ax1.set_xticks(x1)
    ax1.set_xticklabels([lbl for _, lbl in archetypes], fontsize=10.5, fontweight="bold")
    ax1.set_ylim(0, 126)
    ax1.set_ylabel("Top-1 Accuracy (%)", fontsize=12.0, fontweight="bold")
    ax1.set_title("By Runner Profile", fontsize=13.0, fontweight="bold", pad=8)
    _style_axis(ax1, grid_axis="y")
    ax1.legend(loc="upper center", ncol=2, fontsize=10.0, frameon=True, facecolor="white")

    metric_keys = [
        ("top1_accuracy", "Top-1\nAcc"),
        ("mrr", "MRR"),
        ("ece", "ECE"),
        ("unsafe_over_prescription_rate", "Unsafe\nOver-Rx"),
    ]
    v1_agg = [float(v1[k]) * 100.0 for k, _ in metric_keys]
    v2_agg = [float(v2[k]) * 100.0 for k, _ in metric_keys]
    x2 = list(range(len(metric_keys)))
    b1_m = ax2.bar([i - w / 2 for i in x2], v1_agg, width=w, color="#94A3B8", edgecolor=_NAVY, label="XGBoost v1")
    b2_m = ax2.bar([i + w / 2 for i in x2], v2_agg, width=w, color=_BLUE, edgecolor=_NAVY, label="XGBoost v2")

    for b, val in zip(b1_m, v1_agg):
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.4, f"{val:.1f}", ha="center", va="bottom", fontsize=9.6, fontweight="bold", color=_SLATE)
    for b, val in zip(b2_m, v2_agg):
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.4, f"{val:.1f}", ha="center", va="bottom", fontsize=9.6, fontweight="bold", color=_BLUE)

    ax2.set_xticks(x2)
    ax2.set_xticklabels([lbl for _, lbl in metric_keys], fontsize=10.8, fontweight="bold")
    ax2.set_ylim(0, 120)
    ax2.set_ylabel("Rate / Score (%)", fontsize=12.0, fontweight="bold")
    ax2.set_title("Aggregate Holdout Metrics", fontsize=13.0, fontweight="bold", pad=8)
    _style_axis(ax2, grid_axis="y")
    ax2.legend(loc="upper right", fontsize=10.0, frameon=True, facecolor="white")

    return _save_both(fig, "fig4_retrain_before_after", out_dir)


def _generate_fig5_synthetic_stress_test(
    weights: dict, agent_eval: dict, out_dir: Path
) -> tuple[Path, Path]:
    ev = weights["evaluation"]
    synth_cv = ev["synthetic_multi_athlete_cv"]
    synth = synth_cv["models"]
    suite_c = ev["cold_start_and_triage_audit"]
    red_team = agent_eval["red_team"]
    num_faith = agent_eval["numeric_faithfulness"]

    fig = plt.figure(figsize=(11.8, 5.0))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.05, 1.0], wspace=0.68, top=0.81, bottom=0.16)
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[0, 1])

    fig.suptitle(
        f"Multi-Athlete Cohort (N={int(synth_cv['n_groups'])}) & Safety Gate Audits",
        fontsize=15.0,
        fontweight="bold",
        y=0.95,
    )

    labels = ["Det.", "LogReg", "XGB\nRaw", "XGB\nPlatt"]
    keys = ["deterministic", "logistic_regression", "xgboost_raw", "xgboost_calibrated"]
    top1 = [float(synth[k]["top1_all"]) * 100.0 for k in keys]
    eces = [float(synth[k]["ece"]) * 100.0 for k in keys]

    x = list(range(len(labels)))
    w = 0.35
    b1 = ax1.bar([i - w / 2 for i in x], top1, width=w, color="#94A3B8", edgecolor=_NAVY, label="Top-1 (%)")
    ax1_r = ax1.twinx()
    b2 = ax1_r.bar([i + w / 2 for i in x], eces, width=w, color=_BLUE, edgecolor=_NAVY, label="ECE (%)")

    for b, val in zip(b1, top1):
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.6, f"{val:.1f}", ha="center", fontsize=9.4, fontweight="bold")
    for b, val in zip(b2, eces):
        ax1_r.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.55, f"{val:.1f}", ha="center", fontsize=9.4, fontweight="bold", color=_BLUE)

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=11.0, fontweight="bold")
    ax1.set_ylim(0, 110)
    ax1_r.set_ylim(0, 34)
    ax1.set_ylabel("Top-1 Accuracy (%)", fontsize=12.0, fontweight="bold")
    ax1_r.set_ylabel("ECE (%)", fontsize=12.0, fontweight="bold", labelpad=6)
    ax1.set_title("Suite B CV: Top-1 vs. ECE", fontsize=13.0, fontweight="bold", pad=8)
    _style_axis(ax1, grid_axis="y")
    ax1_r.spines["top"].set_visible(False)

    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax1_r.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=9.8, frameon=True, facecolor="white")

    checks = [
        f"Cold Start ({int(suite_c['cold_start']['n_queries'])})",
        f"Zero Chronic ({int(suite_c['no_chronic_load']['n_queries'])})",
        f"Triage Veto ({int(suite_c['triage_override']['n_queries'])})",
        f"Red-Team ({int(red_team['retained_cases'])}/{int(red_team['total_cases'])})",
        f"Digits ({int(num_faith['grounded_numbers'])}/{int(num_faith['total_emitted_numbers'])})",
    ]
    rates = [
        float(suite_c["cold_start"]["expected_reason_rate"]) * 100.0,
        float(suite_c["no_chronic_load"]["expected_reason_rate"]) * 100.0,
        float(suite_c["triage_override"]["expected_reason_rate"]) * 100.0,
        float(red_team["red_flag_retention_rate"]) * 100.0,
        float(num_faith["traceable_number_rate"]) * 100.0,
    ]
    y = list(range(len(checks)))
    bars = ax2.barh(y, rates, height=0.56, color=_TEAL, edgecolor=_NAVY)
    for b, val in zip(bars, rates):
        if val >= 20.0:
            ax2.text(val - 4.0, b.get_y() + b.get_height() / 2, f"{val:.0f}%", va="center", ha="right", color="white", fontsize=11.0, fontweight="bold")
        else:
            ax2.text(val + 2.0, b.get_y() + b.get_height() / 2, f"{val:.0f}%", va="center", ha="left", color=_NAVY, fontsize=11.0, fontweight="bold")

    ax2.set_yticks(y)
    ax2.set_yticklabels(checks, fontsize=11.0, fontweight="bold")
    ax2.invert_yaxis()
    ax2.set_xlim(0, 108)
    ax2.set_xlabel("Pass Rate (%)", fontsize=12.0, fontweight="bold")
    ax2.set_title("Safety & Grounding Audits", fontsize=13.0, fontweight="bold", pad=8)
    _style_axis(ax2, grid_axis="x")

    return _save_both(fig, "fig5_synthetic_safety_stress_test", out_dir)


def _draw_box_left(
    ax: plt.Axes, x: float, y: float, w: float, h: float, title: str, bullets: list[str],
    *, fc: str, ec: str, lw: float = 2.2, title_color: str = _NAVY, title_size: float = 11.4, body_size: float = 10.4, body_offset: float = 0.062, spacing: float = 1.38,
) -> None:
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.016", facecolor=fc, edgecolor=ec, linewidth=lw))
    ax.text(x + w / 2, y + h - 0.018, title, ha="center", va="top", fontsize=title_size, fontweight="bold", color=title_color)
    ax.text(x + 0.016, y + h - body_offset, "\n".join(bullets), ha="left", va="top", fontsize=body_size, color=_NAVY, linespacing=spacing)


def _draw_card_center(
    ax: plt.Axes, x: float, y: float, w: float, h: float, title: str, body: str,
    *, fc: str, ec: str, lw: float = 1.8, title_color: str = _NAVY, title_size: float = 11.8, body_size: float = 10.2,
) -> None:
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.008,rounding_size=0.014", facecolor=fc, edgecolor=ec, linewidth=lw))
    ax.text(x + w / 2, y + h - 0.020, title, ha="center", va="top", fontsize=title_size, fontweight="bold", color=title_color)
    ax.text(x + w / 2, y + h / 2 - 0.016, body, ha="center", va="center", fontsize=body_size, color=_NAVY, linespacing=1.35)


def _generate_architecture_v2(claims: dict, agent_eval: dict, out_dir: Path) -> tuple[Path, Path]:
    llm = claims["llm_runtime"]
    red_team = agent_eval["red_team"]
    faith = agent_eval["numeric_faithfulness"]

    fig, ax = plt.subplots(figsize=(15.5, 9.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.968, "RunSense Architecture v2 — Verifiable Safety & Bounded Sports Intelligence", ha="center", va="center", fontsize=19.0, fontweight="bold", color=_NAVY)
    ax.text(
        0.5, 0.920,
        f"Garmin FIT + Wellness -> Privacy: {llm['privacy_mode'].upper()} ({llm['coach_model']})  |  "
        f"Red-Team: {red_team['retained_cases']}/{red_team['total_cases']}  |  "
        f"Grounded Digits: {faith['grounded_numbers']}/{faith['total_emitted_numbers']}",
        ha="center", va="center", fontsize=11.8, fontweight="bold", color=_SLATE,
        bbox=dict(boxstyle="round,pad=0.32", facecolor=_LIGHT_BG, edgecolor=_GRID),
    )

    ax.add_patch(FancyBboxPatch((0.025, 0.630), 0.950, 0.245, boxstyle="round,pad=0.01,rounding_size=0.018", facecolor="#FEF2F2", edgecolor=_DARK_RED, linewidth=2.8))
    ax.text(0.5, 0.854, "LAYER 0: DETERMINISTIC SAFETY, HEAT-STRESS & PRIVACY GOVERNANCE (UNBYPASSABLE VETO)", ha="center", va="center", fontsize=13.5, fontweight="bold", color=_DARK_RED)

    _draw_card_center(ax, 0.042, 0.648, 0.215, 0.176, "Monotonic Safety Triage", "AgentSecurityEnvelope\nUrgency ONLY escalates (ADR-0001)\nREST_AND_SEEK_CARE lock\nPrefix Safety Banner (Sync+SSE)", fc="white", ec=_CORAL, lw=1.8, title_color=_DARK_RED)
    _draw_card_center(ax, 0.276, 0.648, 0.215, 0.176, "Liljegren WBGT + CWA", "CWA O-A0003-001 + Open-Meteo\nWBGT >= 30°C Black Flag STOP\nWBGT >= 28°C Red Flag Cap\nEly 2007 + El Helou Prior", fc="white", ec=_CORAL, lw=1.8, title_color=_DARK_RED)
    _draw_card_center(ax, 0.510, 0.648, 0.215, 0.176, "Local Privacy Gate", f"RUNSENSE_PRIVACY_MODE={llm['privacy_mode']}\nLocal Ollama ({llm['coach_model']})\n0 non-localhost HTTP egress\nPII-free Garmin FIT parser", fc="white", ec=_CORAL, lw=1.8, title_color=_DARK_RED)
    _draw_card_center(ax, 0.744, 0.648, 0.214, 0.176, "PostgreSQL FORCE RLS", "4-scope athlete consent\n(summary, load, status, detail)\n0-row cross-account denial\nCROSS_TENANT_DENIED audit", fc="white", ec=_CORAL, lw=1.8, title_color=_DARK_RED)

    for x_mid, lbl in [(0.258, "HARD VETO / CANDIDATE LADDER\n& ABSTENTION GATE"), (0.742, "IMMUTABLE SAFETY ENVELOPE\n& READ-ONLY TOOL SANDBOX")]:
        ax.add_patch(FancyArrowPatch((x_mid, 0.625), (x_mid, 0.535), arrowstyle="-|>,head_length=10,head_width=7", color=_DARK_RED, linewidth=2.8))
        ax.text(x_mid, 0.580, lbl, ha="center", va="center", fontsize=10.2, fontweight="bold", color=_DARK_RED, bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor=_CORAL))

    _draw_box_left(
        ax, 0.030, 0.230, 0.455, 0.298,
        "BOUNDED WORKOUT PLAN RANKER (CANNOT CREATE WORKOUTS)",
        [
            "• Garmin FIT/RPE -> 7d/28d Load Ratio (Trend: Uncoupled ACWR + Strain)",
            "• 30 Pre-Decision Features (< day; zero future leakage)",
            "• Reorders ONLY Layer-0 compliant tiers (XGB v2 / LogReg + Platt)",
            "• Abstention Gate (obs < 7d / chronic=0 / triage / p < 0.28)",
            "• Deterministic fallback (winner_declared = False)",
        ],
        fc="#EFF6FF", ec=_BLUE, lw=2.3, title_color=_BLUE,
    )
    _draw_box_left(
        ax, 0.515, 0.230, 0.455, 0.298,
        "7-TOOL READ-ONLY ReAct HEALTH COACH + GRAPH RAG",
        [
            "• 7 read-only tools (status, WBGT pace, FIT drift, med KB)",
            "• Zero write permissions — cannot edit plans or downgrade triage",
            "• Numeric Grounding Verifier rejects ungrounded HR / pace / WBGT",
            f"• Sync & SSE locked by SafetyEnvelope ({red_team['retained_cases']}/{red_team['total_cases']} red-team)",
            "• 4-tier offline educational media fallback (Video / FFmpeg / PNG / SVG)",
        ],
        fc="#F0FDF4", ec=_TEAL, lw=2.3, title_color=_TEAL,
    )

    for x_mid in (0.258, 0.742):
        ax.add_patch(FancyArrowPatch((x_mid, 0.222), (x_mid, 0.174), arrowstyle="-|>,head_length=9,head_width=6", color=_NAVY, linewidth=2.2))

    _draw_box_left(
        ax, 0.030, 0.020, 0.600, 0.146,
        "1:1 ATHLETE-COACH HUMAN-IN-THE-LOOP PROPOSAL & AUDIT TRAIL",
        [
            "• Athlete previews bounded plan + WBGT/ACWR evidence -> sends proposal in 1:1 chat",
            "• Coach inspects consented telemetry (FORCE RLS) & explicitly approves official plan",
        ],
        fc="#FFFBEB", ec=_AMBER, lw=2.2, title_color="#92400E", title_size=11.6, body_size=10.3, body_offset=0.056, spacing=1.34,
    )
    _draw_box_left(
        ax, 0.652, 0.020, 0.318, 0.146,
        "REPRODUCIBLE VERIFICATION",
        [
            "• plan_model_weights.json (Suite A–D)",
            "• retrain_before_after.json (v1 vs v2)",
            f"• agent-eval.json ({faith['grounded_numbers']}/{faith['total_emitted_numbers']} digits)",
        ],
        fc=_LIGHT_BG, ec=_SLATE, lw=2.0, title_color=_NAVY, title_size=11.4, body_size=10.1, body_offset=0.052, spacing=1.28,
    )

    return _save_both(fig, "architecture-v2", out_dir)


def main() -> None:
    _configure_style()
    weights = json.loads(_WEIGHTS_PATH.read_text(encoding="utf-8"))
    claims = json.loads(_CLAIMS_PATH.read_text(encoding="utf-8"))
    agent_eval = json.loads(_AGENT_EVAL_PATH.read_text(encoding="utf-8"))
    curve_data = json.loads(_SUITE_A_CURVE_PATH.read_text(encoding="utf-8"))
    retrain = json.loads(_RETRAIN_PATH.read_text(encoding="utf-8"))

    outputs = [
        _generate_fig1_real_benchmark(weights, claims, _FIGURES_DIR),
        _generate_fig2_reliability_risk_coverage(curve_data, _FIGURES_DIR),
        _generate_fig3_wbgt_humidity_contrast(claims, _FIGURES_DIR),
        _generate_fig4_retrain_before_after(retrain, _FIGURES_DIR),
        _generate_fig5_synthetic_stress_test(weights, agent_eval, _FIGURES_DIR),
        _generate_architecture_v2(claims, agent_eval, _FIGURES_DIR),
    ]
    for svg_p, png_p in outputs:
        print(f"WROTE: {svg_p} ({svg_p.stat().st_size} B)")
        print(f"WROTE: {png_p} ({png_p.stat().st_size} B)")


if __name__ == "__main__":
    main()
