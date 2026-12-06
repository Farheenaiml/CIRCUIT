"""Render the stored investigation JSON snapshot as a human-readable PDF."""
import json
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def _text(value) -> str:
    if value is None:
        return "Not recorded"
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=True, default=str)
    return str(value)


def _paragraph(value, style: ParagraphStyle) -> Paragraph:
    safe = escape(_text(value)).replace("\n", "<br/>").replace("\r", "")
    return Paragraph(safe, style)


def render_investigation_pdf(payload: dict) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.65 * inch,
        title="CIRCUIT Investigation Report",
        author="CIRCUIT",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="CircuitBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        alignment=TA_LEFT,
        spaceAfter=4,
        splitLongWords=True,
    ))
    styles.add(ParagraphStyle(
        name="CircuitSmall",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#444444"),
        spaceAfter=3,
        splitLongWords=True,
    ))
    styles.add(ParagraphStyle(
        name="CircuitTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        alignment=TA_LEFT,
        spaceAfter=10,
    ))
    story = [
        _paragraph("CIRCUIT Investigation Report", styles["CircuitTitle"]),
        _paragraph(f"Report: {payload.get('report_id')} · Generated: {payload.get('generated_at')}", styles["CircuitBody"]),
        _paragraph(f"Status: {payload.get('status')} · Verification: {payload.get('verification', {}).get('status')}", styles["CircuitBody"]),
        Spacer(1, 6),
    ]

    def section(title: str, values: list[tuple[str, object]]) -> None:
        story.append(Paragraph(escape(title), styles["Heading2"]))
        for label, value in values:
            story.append(_paragraph(f"{label}: {_text(value)}", styles["CircuitBody"]))
        story.append(Spacer(1, 5))

    investigation = payload.get("investigation") or {}
    section("Investigation", [
        ("ID", investigation.get("id")),
        ("Title", investigation.get("title")),
        ("Asset", investigation.get("asset_id")),
        ("Status", investigation.get("status")),
        ("Opened", investigation.get("opened_at")),
        ("Downtime start", investigation.get("downtime_start")),
        ("Summary", investigation.get("summary")),
    ])

    dataset = payload.get("dataset") or {}
    version = payload.get("dataset_version") or {}
    section("Dataset and version", [
        ("Dataset", dataset.get("id")),
        ("Name", dataset.get("name")),
        ("Version", version.get("version")),
        ("File", version.get("original_filename")),
        ("Rows", version.get("row_count")),
        ("SHA-256", version.get("sha256")),
    ])

    run = payload.get("detector_run") or {}
    section("Anomaly detection", [
        ("Run", run.get("id")),
        ("Detector", run.get("detector")),
        ("Version", run.get("dataset_version_id")),
        ("Rows analyzed", run.get("n_rows")),
        ("Fault intervals", run.get("fault_interval_count")),
        ("Shutdown intervals", run.get("shutdown_interval_count")),
        ("Trip", run.get("trip_at")),
    ])

    analysis = payload.get("root_cause_analysis") or {}
    section("Root-cause analysis", [
        ("Analysis", analysis.get("id")),
        ("Status", analysis.get("status")),
        ("Reference basis", analysis.get("reference_basis")),
        ("Retrieval mode", analysis.get("retrieval_mode") or analysis.get("retrieval_method")),
    ])
    for summary in analysis.get("summary", []):
        story.append(_paragraph(summary, styles["CircuitBody"]))
    for hypothesis in analysis.get("hypotheses", []):
        story.append(Paragraph(
            escape(
                f"#{hypothesis.get('rank')} {hypothesis.get('title')} — score "
                f"{hypothesis.get('score')} ({hypothesis.get('confidence')})"
            ),
            styles["Heading3"],
        ))
        story.append(_paragraph(
            f"Component: {hypothesis.get('component')} · Mechanism: {hypothesis.get('mechanism')}",
            styles["CircuitBody"],
        ))
        story.append(_paragraph(f"Explanation: {' '.join(hypothesis.get('why') or [])}", styles["CircuitBody"]))
        for citation in hypothesis.get("citations", []):
            story.append(_paragraph(
                f"Citation {citation.get('ref_id')} · {citation.get('polarity')} · "
                f"{citation.get('observed_at')} · {citation.get('content_hash')} · {citation.get('reason')}",
                styles["CircuitSmall"],
            ))

    verification = payload.get("verification") or {}
    section("Evidence and integrity verification", [
        ("Status", verification.get("status")),
        ("Ledger state", verification.get("ledger_state")),
        ("Ledger entries", verification.get("ledger_entry_count")),
        ("Citation count", verification.get("citation_count")),
        ("Unresolved citations", verification.get("unresolved_citation_ids")),
        ("Hash mismatches", verification.get("citation_hash_mismatches")),
        ("Unsealed evidence", verification.get("unsealed_evidence_ids")),
        ("Limitation", verification.get("limitation")),
    ])

    for evidence in payload.get("evidence", []):
        story.append(_paragraph(
            f"Evidence {evidence.get('evidence_id')} · {evidence.get('title')} · "
            f"{evidence.get('observed_start')} · {evidence.get('content_hash')}: {evidence.get('summary')}",
            styles["CircuitSmall"],
        ))
    for review in payload.get("reviews", []):
        story.append(Paragraph(escape(f"{review.get('role', 'Review').title()} review — {review.get('headline', '')}"), styles["Heading3"]))
        for statement in review.get("statements", []):
            story.append(_paragraph(
                f"{statement.get('type')}: {statement.get('text')} · citations {statement.get('citations')}",
                styles["CircuitSmall"],
            ))
    scenarios = payload.get("counterfactual_scenarios", [])
    if scenarios:
        section("Counterfactual scenarios", [
            (scenario.get("name", scenario.get("id", "Scenario")), scenario.get("summary", scenario.get("modified")))
            for scenario in scenarios
        ])
    section("Limitations", [("Note", item) for item in payload.get("limitations", [])])

    def page_footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(doc.leftMargin, 0.38 * inch, "CIRCUIT — research/demo decision support; not proof of causation.")
        canvas.drawRightString(letter[0] - doc.rightMargin, 0.38 * inch, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=page_footer, onLaterPages=page_footer)
    return buffer.getvalue()
