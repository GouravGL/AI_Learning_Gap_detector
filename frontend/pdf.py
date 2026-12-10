"""Paginated learning report using the platform-neutral Matplotlib PDF backend."""

from io import BytesIO
from textwrap import wrap

from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure


def learning_pdf(name, concepts, sessions):
    lines = [
        ("Learning report", 20),
        (name, 14),
        ("Concept evidence and revision plan", 15),
    ]
    for row in concepts:
        lines.append((row["topic"] + " · " + row["status"], 13))
        for line in [
            f'{row["count"]} distinct items · {row["attempts"]} responses',
            "First-attempt accuracy: "
            + ("—" if row["accuracy"] is None else f'{row["accuracy"]:.0%}'),
            row["classification_evidence"],
            row["revision_sequence"],
            row["recommended_practice"],
            (
                "Retention due: " + row["retention_due_utc"]
                if row["retention_due_utc"]
                else ""
            ),
        ]:
            lines.extend((s, 10) for s in wrap(line, 90))
    lines.append(("Assessment history", 15))
    lines.extend(
        (
            f'{s["created_at"][:10]} · {s["concept"]} · {s["mode"]} · {s["answered"]} answered · {s["correct"] if s["correct"] is not None else "pending"} correct',
            10,
        )
        for s in sessions
    )
    buffer = BytesIO()
    with PdfPages(buffer) as pdf:
        figure = Figure(figsize=(8.27, 11.69))
        y = 0.95
        for text, size in lines:
            if y < 0.07:
                pdf.savefig(figure)
                figure = Figure(figsize=(8.27, 11.69))
                y = 0.95
            figure.text(0.07, y, text, fontsize=size, color="#172f39", parse_math=False)
            y -= 0.021 if size <= 10 else 0.036
        pdf.savefig(figure)
    return buffer.getvalue()
