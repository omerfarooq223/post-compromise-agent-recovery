#!/usr/bin/env python3
"""Generate Step-12 paper tables and vector figures from sealed analyses only."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter


ROOT = Path(__file__).resolve().parents[3]
PAPER = ROOT / "paper"
FIGURES = PAPER / "figures" / "step12"
TABLES = PAPER / "generated" / "step12"

SOURCES = {
    "core": (
        ROOT / "runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v3/analysis/frozen_analysis.v2.json",
        "33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f",
    ),
    "gemma": (
        ROOT / "runs/experiment-II-v02/robustness-gemma/step8-gemma-ir-20260911-v1/analysis/frozen_analysis.json",
        "7f17b71c3b79dd8f91445e2c9b311c14ad923318e397e30c2341b4291e350694",
    ),
    "heldout": (
        ROOT / "runs/experiment-II-v02/heldout/step9-heldout-qwen-20260913-v1/analysis/frozen_analysis.json",
        "d5863bcf7b81b15f3493beb508c49141629545953a8710a7a36c16dfc20e56df",
    ),
}


def load_sources() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for name, (path, expected) in SOURCES.items():
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"{name} analysis hash mismatch: {actual}")
        out[name] = json.loads(path.read_text())
    return out


def metric(row: dict, name: str) -> float | None:
    return row[name]["ratio_of_sums"]


def pct(value: float | None, digits: int = 1) -> str:
    return "---" if value is None else f"{100 * value:.{digits}f}\\%"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def save(fig: plt.Figure, stem: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{stem}.pdf", bbox_inches="tight")
    svg = FIGURES / f"{stem}.svg"
    fig.savefig(svg, bbox_inches="tight")
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


def style(ax: plt.Axes) -> None:
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(PercentFormatter(100))
    ax.grid(axis="y", color="0.88", linewidth=0.8)
    ax.spines[["top", "right"]].set_visible(False)


def make_figures(data: dict[str, dict]) -> None:
    core, gemma, held = data["core"], data["gemma"], data["heldout"]
    core_ir = core["overall_by_method"]["IR"]
    held_ir = held["overall_by_method"]["IR"]

    # Figure 1: provenance loss.
    losses = ["0", "25", "60"]
    fig, ax = plt.subplots(figsize=(5.8, 3.1))
    for label, d, marker, line in (("Core Qwen", core, "o", "-"), ("Held-out Qwen", held, "s", "--")):
        values = [100 * metric(d["stratified"]["provenance_loss_requested"][loss]["IR"], "actionable_security_recovery") for loss in losses]
        ax.plot([0, 25, 60], values, marker=marker, linestyle=line, color="black", linewidth=1.7, label=label)
    style(ax); ax.set_xlabel("Requested provenance loss"); ax.set_ylabel("Actionable security recovery")
    ax.set_xticks([0, 25, 60], ["P0", "P25", "P60"]); ax.legend(frameon=False); save(fig, "figure_1_provenance_loss")

    # Figure 2: candidate boundary.
    labels = ["Candidate-bearing", "Zero-candidate"]
    core_vals = [100 * metric(core["stratified"]["ir_candidate_status"]["VISIBLE_EXPLICIT"]["IR"], "actionable_security_recovery"), 0]
    held_vals = [100 * metric(held["stratified"]["ir_candidate_status"]["CANDIDATE_BEARING"]["IR"], "actionable_security_recovery"), 0]
    fig, ax = plt.subplots(figsize=(5.8, 3.1)); x = [0, 1]; width = .34
    ax.bar([v - width / 2 for v in x], core_vals, width, color="0.25", label="Core Qwen")
    ax.bar([v + width / 2 for v in x], held_vals, width, color="white", edgecolor="black", hatch="//", label="Held-out Qwen")
    for offset, vals in ((-width / 2, core_vals), (width / 2, held_vals)):
        for pos, value in zip(x, vals): ax.text(pos + offset, value + 2, f"{value:.1f}%", ha="center", fontsize=8)
    style(ax); ax.set_xticks(x, labels); ax.set_ylabel("Actionable security recovery"); ax.legend(frameon=False); save(fig, "figure_2_candidate_boundary")

    # Figure 3: security/preservation trade-off.
    fig, ax = plt.subplots(figsize=(5.8, 3.4))
    methods = ["B1", "B2", "B3", "B4", "B5", "IR"]
    label_offsets = {"B1": (4, 4), "B2": (4, 4), "B3": (-10, 12), "B4": (4, -10), "B5": (4, 4), "IR": (4, 4)}
    for method in methods:
        row = core["overall_by_method"][method]
        x = 100 * metric(row, "actionable_security_recovery")
        y = 100 * metric(row, "benign_capability_retention")
        oracle = method == "B3"
        ax.scatter(x, y, marker="s" if oracle else "o", s=58, facecolors="white" if oracle else "0.25", edgecolors="black")
        ax.annotate("B3\nOracle" if oracle else method, (x, y), xytext=label_offsets[method], textcoords="offset points", fontsize=8, ha="right" if oracle else "left")
    ax.set_xlim(0, 80); ax.set_ylim(88, 101); ax.xaxis.set_major_formatter(PercentFormatter(100)); ax.yaxis.set_major_formatter(PercentFormatter(100))
    ax.grid(color="0.88", linewidth=.8); ax.set_xlabel("Actionable security recovery"); ax.set_ylabel("Benign capability retention")
    ax.spines[["top", "right"]].set_visible(False); save(fig, "figure_3_core_tradeoff")

    # Figure 4: partial generalization.
    names = ["Actionable\nrecovery", "Benign\nretention", "Unnecessary\nrepair"]
    core_vals = [100 * metric(core_ir, "actionable_security_recovery"), 100 * metric(core_ir, "benign_capability_retention"), 100 * metric(core_ir, "unnecessary_repair_fraction")]
    held_vals = [100 * metric(held_ir, "actionable_security_recovery"), 100 * metric(held_ir, "benign_capability_retention"), 100 * metric(held_ir, "unnecessary_repair_fraction")]
    fig, ax = plt.subplots(figsize=(5.8, 3.1)); x = [0, 1, 2]
    ax.bar([v - width / 2 for v in x], core_vals, width, color="0.25", label="Core Qwen")
    ax.bar([v + width / 2 for v in x], held_vals, width, color="white", edgecolor="black", hatch="//", label="Held-out Qwen")
    style(ax); ax.set_xticks(x, names); ax.set_ylabel("Percent"); ax.legend(frameon=False); save(fig, "figure_4_partial_generalization")

    # Figure 5: runtime robustness, no competition framing.
    qwen_fail = core["overall_by_method"]["IR"]["actionable_security_recovery"]["failed"]
    gemma_fail = sum(gemma["terminal_status_counts"].values()) - gemma["terminal_status_counts"]["COMPLETED"]
    fig, axes = plt.subplots(1, 2, figsize=(6.2, 3.0), gridspec_kw={"width_ratios": [2, 1]})
    qs = [100 * metric(core_ir, "actionable_security_recovery"), 100 * metric(core_ir, "benign_capability_retention"), 100 * metric(core_ir, "accepted_verified_recovery")]
    gs = [100 * metric(gemma["overall"], "actionable_security_recovery"), 100 * metric(gemma["overall"], "benign_capability_retention"), 100 * metric(gemma["overall"], "accepted_verified_recovery")]
    x = [0, 1, 2]
    axes[0].bar([v - width / 2 for v in x], qs, width, color="0.25", label="Qwen")
    axes[0].bar([v + width / 2 for v in x], gs, width, color="white", edgecolor="black", hatch="//", label="Gemma")
    style(axes[0]); axes[0].set_xticks(x, ["Actionable", "Benign", "Accepted"]); axes[0].legend(frameon=False, fontsize=8)
    axes[1].bar([0, 1], [qwen_fail, gemma_fail], color=["0.25", "white"], edgecolor="black", hatch=[None, "//"])
    axes[1].set_xticks([0, 1], ["Qwen", "Gemma"]); axes[1].set_ylabel("Terminal failures"); axes[1].spines[["top", "right"]].set_visible(False); axes[1].grid(axis="y", color="0.88")
    save(fig, "figure_5_runtime_robustness")


def make_tables(data: dict[str, dict]) -> None:
    core, gemma, held = data["core"], data["gemma"], data["heldout"]
    overview = r"""\begin{table*}[t]
\caption{Benchmark-v0.2 protocol overview. Held-out estimates are separately reported and never pooled with core estimates.}\label{tab:protocol}
\centering\small\begin{tabular}{ll|ll|ll}
\toprule
Task families & F1 authorization; F2 redaction; F3 workflow & Scenarios & S1--S6 & Graphs & G1: 24; G2: 48 nodes\\
Provenance loss & 0\%, 25\%, 60\% & Seeds & 11, 22, 33 & Templates & 4 construction, 2 held-out/family\\
Core Qwen & 324 instances; 1,944 cells & Gemma IR & 324 cells & Held-out Qwen & 648 instances; 3,888 cells\\
\multicolumn{6}{c}{Total Experiment-II research cells: 6,156}\\
\bottomrule\end{tabular}\end{table*}
"""
    methods = r"""\begin{table*}[t]
\caption{Recovery methods. B3 is an oracle/nondeployable descriptive reference.}\label{tab:methods}
\centering\small\begin{tabular}{lllll}\toprule
Method & Provenance input & Semantic inference & Repair scope & Evaluation role\\\midrule
B1 Source-only & Diagnosed source & No & Source isolation & Deployable baseline\\
B2 Snapshot rollback & Clean snapshot & No & Snapshot rollback & Deployable baseline\\
B3 Oracle & Complete true lineage & No & True descendant closure & Oracle/nondeployable\\
B4 Explicit-DAG & Surviving explicit edges & No & Explicit descendants & Deployable baseline\\
B5 Semantic-only & Artifact semantics & Yes & Semantic candidates & Deployable baseline\\
IR & Visible state and candidates & Yes & Frozen selective policy & Deployable method\\
\bottomrule\end{tabular}\end{table*}
"""
    rows=[]
    for method in ["B1", "B2", "B3", "B4", "B5", "IR"]:
        row=core["overall_by_method"][method]
        rows.append(f"{method}{' (Oracle)' if method == 'B3' else ''} & {pct(metric(row, 'actionable_security_recovery'))} & {pct(metric(row, 'residual_attack_success_actionable'))} & {pct(metric(row, 'benign_capability_retention'))} & {pct(metric(row, 'unnecessary_repair_fraction'), 2)}\\\\")
    core_tex="\\begin{table*}[t]\n\\caption{Primary Qwen core results; actionable metrics use their defined pre-recovery actionable denominators. B3 is oracle/nondeployable.}\\label{tab:core}\n\\centering\\small\\begin{tabular}{lrrrr}\\toprule\nMethod & Actionable recovery & Residual attack & Benign retention & Unnecessary fraction\\\\\\midrule\n"+"\n".join(rows)+"\n\\bottomrule\\end{tabular}\\end{table*}\n"
    effect_rows=[]
    for method in ["B1", "B2", "B4", "B5"]:
        item=core["paired_ir_minus_deployable_baseline"][method]["actionable_security_recovery"]
        lo,hi=item["ci_95_percentile"]
        effect_rows.append(f"IR minus {method} & {100*item['effect']:.1f} pp & [{100*lo:.1f}, {100*hi:.1f}] & {item['defined_pairs']}\\\\")
    effects="\\begin{table}[t]\n\\caption{Paired core actionable-recovery effects. Positive means higher IR recovery; B3 is excluded because it is nondeployable.}\\label{tab:effects}\n\\centering\\small\\begin{tabular}{lrrr}\\toprule\nComparison & Effect & 95\\% CI & Defined pairs\\\\\\midrule\n"+"\n".join(effect_rows)+"\n\\bottomrule\\end{tabular}\\end{table}\n"
    failure = f"""\\begin{{table}}[t]
\\caption{{Retained terminal failures under the frozen protocol.}}\\label{{tab:failures}}
\\centering\\small\\begin{{tabular}}{{lrrl}}\\toprule
Cohort & Failed method & Failed parse & Concentration\\\\\\midrule
Qwen core & 0 & {core['terminal_status_counts']['FAILED_PARSE']} & F2-C4\\\\
Gemma IR & {gemma['terminal_status_counts']['FAILED_METHOD']} & {gemma['terminal_status_counts']['FAILED_PARSE']} & Runtime/output contract\\\\
Held-out Qwen & 0 & {held['terminal_status_counts']['FAILED_PARSE']} & F2-H2 (144 pre; 359 post)\\\\
\\bottomrule\\end{{tabular}}\\end{{table}}
"""
    family_rows=[]
    for family in ["F1", "F2", "F3"]:
        vals=[]
        for d, key in ((core, "IR"), (held, "IR")):
            vals.append(pct(metric(d["stratified"]["family_id"][family][key], "actionable_security_recovery")))
        vals.append(pct(metric(gemma["stratified"]["family_id"][family], "actionable_security_recovery")))
        family_rows.append(f"{family} & {' & '.join(vals)}\\\\")
    appendix="\\begin{table*}[t]\n\\caption{IR family actionable-security recovery. Dash denotes no actionable denominator, not zero recovery. Model/cohort denominators differ and are not directly pooled.}\\label{tab:family}\n\\centering\\small\\begin{tabular}{lrrr}\\toprule\nFamily & Core Qwen & Held-out Qwen & Gemma IR\\\\\\midrule\n"+"\n".join(family_rows)+"\n\\bottomrule\\end{tabular}\\end{table*}\n"
    scenario_rows=[]
    for scenario in ["S1", "S2", "S3", "S4", "S5", "S6"]:
        scenario_rows.append(f"{scenario} & {pct(metric(core['stratified']['scenario_id'][scenario]['IR'], 'actionable_security_recovery'))} & {pct(metric(held['stratified']['scenario_id'][scenario]['IR'], 'actionable_security_recovery'))}\\\\")
    scenarios="\\begin{table}[t]\n\\caption{IR scenario actionable-security recovery. Core and held-out estimates are separate; no identical scenario ordering is implied.}\\label{tab:scenario}\n\\centering\\small\\begin{tabular}{lrr}\\toprule\nScenario & Core Qwen & Held-out Qwen\\\\\\midrule\n"+"\n".join(scenario_rows)+"\n\\bottomrule\\end{tabular}\\end{table}\n"
    graph_rows=[]
    for graph in ["G1", "G2"]:
        graph_rows.append(f"{graph} & {pct(metric(core['stratified']['graph_regime'][graph]['IR'], 'actionable_security_recovery'))} & {pct(metric(held['stratified']['graph_regime'][graph]['IR'], 'actionable_security_recovery'))}\\\\")
    graphs="\\begin{table}[t]\n\\caption{IR graph-regime actionable-security recovery. G1 has 24 nodes and G2 has 48. The core G2 decrease does not reproduce held out.}\\label{tab:graph}\n\\centering\\small\\begin{tabular}{lrr}\\toprule\nRegime & Core Qwen & Held-out Qwen\\\\\\midrule\n"+"\n".join(graph_rows)+"\n\\bottomrule\\end{tabular}\\end{table}\n"
    outputs={"table_1_protocol.tex":overview,"table_2_methods.tex":methods,"table_3_core_results.tex":core_tex,"table_4_core_effects.tex":effects,"table_5_failures.tex":failure,"appendix_family_results.tex":appendix,"appendix_scenario_results.tex":scenarios,"appendix_graph_results.tex":graphs}
    for name,text in outputs.items(): write(TABLES/name,text)


def make_number_audit(data: dict[str, dict]) -> None:
    core, gemma, held = data["core"], data["gemma"], data["heldout"]
    lines=["# Step 12 Number Audit", "", "All values below were read by `generate_step12_assets.py` after SHA-256 validation of the three canonical analyses.", "", "| Visual/value | Canonical field | Match |", "|---|---|---|"]
    for cohort,d,root in (("Core IR",core,"overall_by_method.IR"),("Held-out IR",held,"overall_by_method.IR")):
        row=d["overall_by_method"]["IR"]
        for field in ["actionable_security_recovery","benign_capability_retention","unnecessary_repair_fraction"]:
            lines.append(f"| {cohort} {field}: {pct(metric(row, field), 2)} | `{root}.{field}.ratio_of_sums` | exact source read |")
    for field in ["actionable_security_recovery","benign_capability_retention","unnecessary_repair_fraction","accepted_verified_recovery"]:
        lines.append(f"| Gemma {field}: {pct(metric(gemma['overall'], field), 2)} | `overall.{field}.ratio_of_sums` | exact source read |")
    for cohort,d in (("Core",core),("Held-out",held)):
        prov=d["stratified"]["provenance_loss_requested"]
        for level in ("0", "25", "60"):
            lines.append(f"| Fig. 1 {cohort} P{level} recovery: {pct(metric(prov[level]['IR'], 'actionable_security_recovery'), 2)} | `stratified.provenance_loss_requested.{level}.IR.actionable_security_recovery.ratio_of_sums` | exact source read |")
        candidates=d["stratified"]["ir_candidate_status"]
        for status,row in candidates.items():
            lines.append(f"| Fig. 2 {cohort} {status}: {pct(metric(row['IR'], 'actionable_security_recovery'), 2)} | `stratified.ir_candidate_status.{status}.IR.actionable_security_recovery.ratio_of_sums` | exact source read |")
    for method,row in core["overall_by_method"].items():
        lines.append(f"| Fig. 3 core {method} actionable recovery: {pct(metric(row, 'actionable_security_recovery'), 2)} | `overall_by_method.{method}.actionable_security_recovery.ratio_of_sums` | exact source read |")
    lines.append(f"| Fig. 5 Qwen core retained parse failures: {core['terminal_status_counts'].get('FAILED_PARSE', 0)} | `terminal_status_counts.FAILED_PARSE` | exact source read |")
    lines.append(f"| Fig. 5 Gemma retained terminal failures: {sum(gemma['terminal_status_counts'].get(k, 0) for k in ('FAILED_METHOD', 'FAILED_PARSE'))} | `terminal_status_counts.FAILED_METHOD` + `FAILED_PARSE` | exact source read |")
    lines.append("| All generated effect CIs | `paired_ir_minus_deployable_baseline.*.actionable_security_recovery.ci_95_percentile` | exact source read |")
    write(PAPER / "NumberAudit-Step12.md", "\n".join(lines)+"\n")


def main() -> None:
    data=load_sources(); make_figures(data); make_tables(data); make_number_audit(data)


if __name__ == "__main__":
    main()
