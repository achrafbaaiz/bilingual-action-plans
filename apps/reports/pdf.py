"""PDF report exports.

The project currently avoids an external PDF dependency. This module emits a
small valid PDF document for download smoke coverage; browser print views carry
the richer layout for official review.
"""

from textwrap import wrap

from django.utils.translation import gettext as _

from apps.reports.data import ReportFilters, action_items_for_report

PDF_CONTENT_TYPE = "application/pdf"


def action_plans_pdf(*, filters: ReportFilters, actor) -> bytes:
    lines = [
        _("Action plan report"),
        f"{_('Planning cycle')}: {filters.plan_year.current_year}",
        _("Arabic text is best reviewed in the browser print view."),
        "",
    ]
    for item in action_items_for_report(filters=filters, actor=actor):
        lines.extend(
            [
                f"{item.action_plan.department.code} - {item.action_plan.get_plan_type_display()}",
                f"{_('Objective')}: {item.objective}",
                *_measure_lines(item),
                f"{_('Objective progress')}: {item.progress_rate or 0}%",
                f"{_('Measure progress')}: "
                f"{item.effective_measure_progress_rate or 0}%",
                *[
                    f"{field.label}: {field.value}"
                    for field in item.extra_fields.all()
                ],
                "",
            ]
        )
    if len(lines) == 3:
        lines.append(_("No action items available."))
    return _simple_pdf(lines)


def _measure_lines(item) -> list[str]:
    measures = list(item.measures.all())
    if not measures:
        return [f"{_('Measure')}: {item.measure}"]
    return [
        f"{_('Measure')} {measure.order}: {measure.description} "
        f"({measure.progress_rate if measure.progress_rate is not None else _('Not provided')}%)"
        for measure in measures
    ]


def _simple_pdf(lines: list[str]) -> bytes:
    content_lines = ["BT", "/F1 10 Tf", "50 790 Td", "14 TL"]
    for line in _wrapped_pdf_lines(lines):
        content_lines.append(f"({_pdf_text(line)}) Tj")
        content_lines.append("T*")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1", errors="replace")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n"
        + stream
        + b"\nendstream",
    ]
    output = [b"%PDF-1.4\n"]
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(sum(len(part) for part in output))
        output.append(f"{index} 0 obj\n".encode("ascii"))
        output.append(obj)
        output.append(b"\nendobj\n")
    xref_offset = sum(len(part) for part in output)
    output.append(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.append(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.append(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.append(
        b"trailer\n"
        + f"<< /Size {len(objects) + 1} /Root 1 0 R >>\n".encode("ascii")
        + b"startxref\n"
        + f"{xref_offset}\n".encode("ascii")
        + b"%%EOF\n"
    )
    return b"".join(output)


def _wrapped_pdf_lines(lines: list[str]) -> list[str]:
    wrapped = []
    for line in lines:
        if not line:
            wrapped.append("")
            continue
        wrapped.extend(wrap(line, width=85) or [""])
    return wrapped[:52]


def _pdf_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
