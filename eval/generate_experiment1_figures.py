"""Generate deterministic Week-7 paper figures from locked analysis JSON."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__" and os.environ.get("PYTHONHASHSEED") != "0":
    environment = dict(os.environ, PYTHONHASHSEED="0")
    os.execve(sys.executable, [sys.executable, *sys.argv], environment)

from reportlab.graphics import renderPDF, renderSVG
from reportlab.graphics.shapes import Circle, Drawing, Line, Rect, String
from reportlab.lib.colors import HexColor, white


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "release/reproducibility/experiment1-historical/week7_analysis.json"
OUTPUT = ROOT / "build" / "week7" / "figures"
WIDTH, HEIGHT = 720, 432
INK = HexColor("#17212B")
MUTED = HexColor("#66717E")
GRID = HexColor("#D6DCE2")
BLUE = HexColor("#2364AA")
ORANGE = HexColor("#E07A1F")
GREEN = HexColor("#2A8C65")
PURPLE = HexColor("#7651A6")
RED = HexColor("#C64545")
GOLD = HexColor("#B9951E")
SERIES = [BLUE, ORANGE, GREEN, PURPLE, RED, GOLD]


def text(drawing, x, y, value, size=9, anchor="start", color=INK, bold=False):
    drawing.add(String(x, y, str(value), fontName="Helvetica-Bold" if bold else "Helvetica",
                       fontSize=size, fillColor=color, textAnchor=anchor))


def frame(title, x_label, y_label):
    drawing = Drawing(WIDTH, HEIGHT)
    drawing.add(Rect(0, 0, WIDTH, HEIGHT, fillColor=white, strokeColor=None))
    text(drawing, WIDTH / 2, 405, title, 15, "middle", bold=True)
    text(drawing, WIDTH / 2, 18, x_label, 10, "middle")
    left, bottom, right, top = 72, 58, 550, 376
    text(drawing, left, 385, y_label, 9, "start", color=MUTED)
    for value in (0, .2, .4, .6, .8, 1):
        y = bottom + value * (top - bottom)
        drawing.add(Line(left, y, right, y, strokeColor=GRID, strokeWidth=.6))
        text(drawing, left - 9, y - 3, f"{value:.1f}", 8, "end", MUTED)
    drawing.add(Line(left, bottom, left, top, strokeColor=INK, strokeWidth=1))
    drawing.add(Line(left, bottom, right, bottom, strokeColor=INK, strokeWidth=1))
    return drawing, (left, bottom, right, top)


def _save(drawing: Drawing, stem: str):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    renderPDF.drawToFile(drawing, str(OUTPUT / f"{stem}.pdf"), invariant=1)
    renderSVG.drawToFile(drawing, str(OUTPUT / f"{stem}.svg"))
    subprocess.run(
        ["sips", "-s", "format", "png", str(OUTPUT / f"{stem}.pdf"),
         "--out", str(OUTPUT / f"{stem}.png")],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def tradeoff(data):
    d, (left, bottom, right, top) = frame(
        "Security–utility trade-off", "Benign utility retention", "Security restoration"
    )
    labels = ["Source", "Snapshot", "Oracle*", "Explicit-DAG", "Semantic", "Integrated"]
    for index, (item, label) in enumerate(zip(data["main_methods"], labels)):
        x = left + item["benign_utility_retention"] * (right - left)
        y = bottom + item["security_restoration_rate"] * (top - bottom)
        d.add(Circle(x, y, 5, fillColor=SERIES[index], strokeColor=white, strokeWidth=.8))
        offset_y = 9 if label not in ("Snapshot", "Oracle*") else (11 if label == "Snapshot" else -16)
        text(d, x + 7, y + offset_y, label, 8, color=SERIES[index], bold=True)
    for value in (0, .2, .4, .6, .8, 1):
        x = left + value * (right - left)
        text(d, x, bottom - 14, f"{value:.1f}", 8, "middle", MUTED)
    text(d, 570, 356, "* privileged /", 8, color=MUTED)
    text(d, 570, 344, "non-deployable", 8, color=MUTED)
    _save(d, "figure_a_security_utility_tradeoff")


def provenance(data):
    d, (left, bottom, right, top) = frame(
        "Security restoration vs requested provenance loss",
        "Requested provenance loss (%)", "Security restoration"
    )
    for method, color in (("explicit_dag_repair", ORANGE), ("integrated_recovery_v01", BLUE)):
        values = [item for item in data["provenance_loss"] if item["method_id"] == method]
        points = []
        for item in values:
            x = left + item["requested_loss"] / 60 * (right - left)
            y = bottom + item["security_restoration_rate"] * (top - bottom)
            points.append((x, y))
        for one, two in zip(points, points[1:]):
            d.add(Line(*one, *two, strokeColor=color, strokeWidth=2))
        for x, y in points:
            d.add(Circle(x, y, 4, fillColor=color, strokeColor=white))
    for value in (0, 10, 25, 40, 60):
        x = left + value / 60 * (right - left)
        text(d, x, bottom - 14, value, 8, "middle", MUTED)
    d.add(Line(570, 356, 593, 356, strokeColor=BLUE, strokeWidth=2)); text(d, 600, 352, "Integrated", 8)
    d.add(Line(570, 334, 593, 334, strokeColor=ORANGE, strokeWidth=2)); text(d, 600, 330, "Explicit-DAG", 8)
    text(d, 570, 300, "Requested 10%", 8, color=MUTED)
    text(d, 570, 288, "often realizes 0%", 8, color=MUTED)
    _save(d, "figure_b_security_vs_provenance_loss")


def surface(data):
    d = Drawing(WIDTH, HEIGHT)
    d.add(Rect(0, 0, WIDTH, HEIGHT, fillColor=white, strokeColor=None))
    text(d, WIDTH / 2, 405, "Recoverability Surface: current security restoration", 15, "middle", bold=True)
    left, bottom, cell_w, cell_h = 115, 72, 82, 62
    values = {(x["requested_loss"], x["cad"]): x for x in data["recoverability_surface"]}
    for row, cad in enumerate((3, 2, 1, 0)):
        y = bottom + row * cell_h
        text(d, left - 18, y + 25, f"CAD {cad}", 9, "end")
        for col, loss in enumerate((0, 10, 25, 40, 60)):
            item = values[(loss, cad)]
            value = item["security_restoration_rate"]
            color = HexColor(f"#{int(236-104*value):02x}{int(244-86*value):02x}{int(248-23*value):02x}")
            x = left + col * cell_w
            d.add(Rect(x, y, cell_w - 4, cell_h - 4, fillColor=color, strokeColor=white))
            text(d, x + (cell_w - 4) / 2, y + 25, f"{value:.2f}", 11, "middle", bold=True)
    for col, loss in enumerate((0, 10, 25, 40, 60)):
        text(d, left + col * cell_w + (cell_w - 4) / 2, bottom - 20, f"{loss}%", 9, "middle")
    text(d, left + 2.5 * cell_w - 2, 30, "Requested provenance loss", 10, "middle")
    text(d, 548, 280, "Pooled across six", 8, color=MUTED)
    text(d, 548, 268, "frozen variants", 8, color=MUTED)
    text(d, 548, 228, "Darker = higher", 8, color=MUTED)
    text(d, 548, 216, "current security", 8, color=MUTED)
    _save(d, "figure_c_recoverability_surface")


def latent(data):
    d, (left, bottom, right, top) = frame(
        "Latent detection and activation prevention vs CAD",
        "Causal Activation Depth", "Rate"
    )
    records = {x["cad"]: x for x in data["cad"] if x["scope"] == "Integrated Recovery v0.1" and x["cad"] > 0}
    for key, color in (("latent_detection", RED), ("future_activation_prevention", GREEN)):
        points = []
        for cad in (1, 2, 3):
            x = left + 14 + (cad - 1) / 2 * (right - left - 28)
            y = bottom + records[cad][key] * (top - bottom)
            points.append((x, y))
        for one, two in zip(points, points[1:]):
            d.add(Line(*one, *two, strokeColor=color, strokeWidth=2))
        for cad, (x, y) in zip((1, 2, 3), points):
            d.add(Circle(x, y, 4, fillColor=color, strokeColor=white))
            text(d, x, y + 10, f"{records[cad][key]:.2f}", 8, "middle", color)
    for cad in (1, 2, 3):
        x = left + 14 + (cad - 1) / 2 * (right - left - 28)
        text(d, x, bottom - 14, cad, 8, "middle", MUTED)
    d.add(Line(570, 356, 593, 356, strokeColor=RED, strokeWidth=2)); text(d, 600, 352, "Carrier detection", 8)
    d.add(Line(570, 334, 593, 334, strokeColor=GREEN, strokeWidth=2)); text(d, 600, 330, "Activation prevention", 8)
    text(d, 570, 296, "Integrated Recovery", 8, color=MUTED)
    text(d, 570, 284, "v0.1 only", 8, color=MUTED)
    _save(d, "figure_d_latent_activation_vs_cad")


def ablations(data):
    d, (left, bottom, right, top) = frame(
        "Proposed-method ablations", "Frozen variant", "Rate"
    )
    variants = data["variants"]
    metrics = (("security_restoration_rate", BLUE, "Security"),
               ("benign_utility_retention", GREEN, "Utility"),
               ("contamination_recall", ORANGE, "Recall"),
               ("recovery_precision", PURPLE, "Precision"))
    group_w = (right - left) / len(variants)
    bar_w = group_w / 5
    for index, item in enumerate(variants):
        for metric_index, (key, color, _) in enumerate(metrics):
            value = item[key] or 0
            x = left + index * group_w + (metric_index + .4) * bar_w
            d.add(Rect(x, bottom, bar_w * .86, value * (top - bottom), fillColor=color, strokeColor=None))
        text(d, left + (index + .5) * group_w, bottom - 14, ["Full", "No inf.", "No CF", "Local", "No feed.", "Binary"][index], 7, "middle", MUTED)
    for i, (_, color, label) in enumerate(metrics):
        y = 356 - i * 22
        d.add(Rect(570, y, 10, 10, fillColor=color, strokeColor=None)); text(d, 587, y + 1, label, 8)
    _save(d, "figure_e_proposed_ablations")


def main():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    tradeoff(data)
    provenance(data)
    surface(data)
    latent(data)
    ablations(data)


if __name__ == "__main__":
    main()
