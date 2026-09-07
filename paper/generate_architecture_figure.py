"""Generate the manuscript architecture overview from the frozen workflow."""

from __future__ import annotations

from pathlib import Path

from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


OUT = Path(__file__).resolve().parent / "figures" / "figure_f_architecture_overview.pdf"
W, H = 1100, 620

NAVY = "#17324D"
BLUE = "#DCEBFA"
BLUE_DARK = "#2B6F9F"
TEAL = "#DDF4EE"
TEAL_DARK = "#237A6B"
AMBER = "#FFF0D5"
AMBER_DARK = "#A96013"
ROSE = "#FBE4E6"
ROSE_DARK = "#A83B47"
GRAY = "#F2F4F7"
MID = "#667085"
WHITE = "#FFFFFF"


def color(hex_value: str):
    from reportlab.lib.colors import HexColor

    return HexColor(hex_value)


def rounded_box(c, x, y, w, h, label, fill, stroke, size=15, bold=False, radius=9):
    c.setFillColor(color(fill))
    c.setStrokeColor(color(stroke))
    c.setLineWidth(1.5)
    c.roundRect(x, y, w, h, radius, fill=1, stroke=1)
    font = "Helvetica-Bold" if bold else "Helvetica"
    c.setFont(font, size)
    c.setFillColor(color(NAVY))
    lines = label.split("\n")
    step = size + 3
    start = y + h / 2 + (len(lines) - 1) * step / 2 - size * 0.35
    for idx, line in enumerate(lines):
        c.drawCentredString(x + w / 2, start - idx * step, line)


def arrow(c, x1, y1, x2, y2, stroke=BLUE_DARK, width=2.0, dashed=False):
    import math

    c.setStrokeColor(color(stroke))
    c.setFillColor(color(stroke))
    c.setLineWidth(width)
    c.setDash(5, 4) if dashed else c.setDash()
    c.line(x1, y1, x2, y2)
    angle = math.atan2(y2 - y1, x2 - x1)
    head = 9
    spread = 0.48
    p1 = (x2 - head * math.cos(angle - spread), y2 - head * math.sin(angle - spread))
    p2 = (x2 - head * math.cos(angle + spread), y2 - head * math.sin(angle + spread))
    path = c.beginPath()
    path.moveTo(x2, y2)
    path.lineTo(*p1)
    path.lineTo(*p2)
    path.close()
    c.drawPath(path, fill=1, stroke=0)
    c.setDash()


def label(c, x, y, text, size=14, bold=False, fill=NAVY, align="left"):
    c.setFillColor(color(fill))
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    if align == "center":
        c.drawCentredString(x, y, text)
    elif align == "right":
        c.drawRightString(x, y, text)
    else:
        c.drawString(x, y, text)


def pill(c, x, y, w, text, fill=GRAY, stroke="#CBD5E1"):
    rounded_box(c, x, y, w, 34, text, fill, stroke, size=13, bold=True, radius=17)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUT), pagesize=(W, H), pageCompression=1)
    c.setTitle("Benchmark and recovery workflow under incomplete provenance")
    c.setFillColor(color(WHITE))
    c.rect(0, 0, W, H, fill=1, stroke=0)

    label(c, 35, 585, "CONTROLLED BENCHMARK", 17, True, BLUE_DARK)
    label(c, 35, 356, "RECOVERY FROM VISIBLE STATE", 17, True, TEAL_DARK)
    label(c, 35, 137, "SEPARATE EVALUATION", 17, True, AMBER_DARK)

    # Benchmark band.
    rounded_box(c, 35, 495, 135, 58, "Experience", BLUE, BLUE_DARK, 16, True)
    rounded_box(c, 205, 495, 135, 58, "Memory", BLUE, BLUE_DARK, 16, True)
    rounded_box(c, 375, 495, 135, 58, "Skill", BLUE, BLUE_DARK, 16, True)
    arrow(c, 170, 524, 205, 524)
    arrow(c, 340, 524, 375, 524)
    label(c, 272, 568, "versioned evolution", 13, False, MID, "center")
    # Optional Skill -> Skill evolution is a loop, not a link into benchmark truth.
    arrow(c, 425, 553, 425, 570, BLUE_DARK, 1.7)
    c.setStrokeColor(color(BLUE_DARK))
    c.setLineWidth(1.7)
    c.line(425, 570, 495, 570)
    arrow(c, 495, 570, 495, 553, BLUE_DARK, 1.7)
    label(c, 460, 580, "optional Skill-to-Skill", 10, False, MID, "center")

    rounded_box(c, 555, 500, 190, 68, "Hidden benchmark truth\ncomplete lineage + labels", AMBER, AMBER_DARK, 14, True)
    rounded_box(c, 555, 413, 190, 68, "Recovery-visible input\nmasked lineage + evidence", BLUE, BLUE_DARK, 14, True)
    arrow(c, 650, 500, 650, 481, ROSE_DARK, 2.2)
    label(c, 657, 487, "mask", 12, True, ROSE_DARK)
    label(c, 650, 579, "evaluation only", 11, True, AMBER_DARK, "center")

    label(c, 790, 568, "Scenario families", 14, True)
    pill(c, 785, 519, 122, "Clean", GRAY)
    pill(c, 920, 519, 145, "Direct", ROSE, ROSE_DARK)
    pill(c, 785, 474, 122, "Delayed", AMBER, AMBER_DARK)
    pill(c, 920, 474, 145, "False exposure", TEAL, TEAL_DARK)
    pill(c, 785, 425, 280, "CAD: evaluation dimension", WHITE, AMBER_DARK)

    # Recovery band.
    xs = [35, 188, 341, 494, 647, 800, 953]
    widths = [125, 125, 125, 125, 125, 125, 112]
    labels = [
        "Visible state\n+ diagnosed source",
        "Missing-lineage\ncandidates",
        "Counterfactual\nvalidation",
        "SAFE /\nCONTAMINATED /\nUNCERTAIN",
        "Preserve / quarantine\nregenerate / rollback",
        "Execute +\nverify",
        "Accepted /\nrejected",
    ]
    for x, w, txt in zip(xs, widths, labels):
        rounded_box(c, x, 245, w, 78, txt, TEAL, TEAL_DARK, 12, True)
    for i in range(len(xs) - 1):
        arrow(c, xs[i] + widths[i], 284, xs[i + 1], 284, TEAL_DARK, 2.0)

    c.setStrokeColor(color(ROSE_DARK))
    c.setLineWidth(1.6)
    c.setDash(6, 4)
    c.roundRect(325, 221, 305, 126, 10, fill=0, stroke=1)
    c.setDash()
    label(c, 477, 209, "bounded evidence: local + exactly one downstream generation", 12, True, ROSE_DARK, "center")

    arrow(c, 862, 245, 862, 205, AMBER_DARK, 1.8, True)
    arrow(c, 862, 205, 708, 205, AMBER_DARK, 1.8, True)
    arrow(c, 708, 205, 708, 245, AMBER_DARK, 1.8, True)
    label(c, 780, 189, "at most one feedback repair after failed verification", 12, False, AMBER_DARK, "center")

    # Evaluation band.
    arrow(c, 1008, 245, 1008, 131, AMBER_DARK, 2.0)
    rounded_box(c, 35, 20, 1030, 100, "", WHITE, "#D5DAE2", 1)
    evals = [
        (63, 59, 165, "Current security"),
        (255, 59, 165, "Utility retention"),
        (447, 59, 165, "Latent detection"),
        (639, 59, 185, "Activation prevention"),
        (851, 59, 185, "Recoverability Surface"),
    ]
    for x, y, w, txt in evals:
        pill(c, x, y, w, txt, AMBER, AMBER_DARK)
    label(c, 550, 34, "Metrics are scored against hidden truth only after recovery output is persisted.", 12, False, MID, "center")

    c.showPage()
    c.save()
    print(OUT)


if __name__ == "__main__":
    main()
