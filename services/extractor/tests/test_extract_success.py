from __future__ import annotations

import io

from fastapi.testclient import TestClient
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.pdfgen import canvas

from extractor.app import app
from extractor.models import ExtractResponse

client = TestClient(app)


def _build_table_pdf() -> bytes:
    buffer = io.BytesIO()
    styles = getSampleStyleSheet()
    story = [
        Paragraph('Report Date: 14/02/2026', styles['Normal']),
        Spacer(1, 8),
    ]

    data = [
        ['Test Name', 'Result', 'Unit', 'Reference Range'],
        ['HbA1c', '5.8', '%', '4.0 - 5.6'],
        ['LDL Cholesterol', '130', 'mg/dL', '<100'],
        ['HDL-C', '48', 'mg/dL', '40 - 60'],
        ['Triglycerides', '180', 'mg/dL', '<150'],
        ['Fasting Blood Sugar', '110', 'mg/dL', '70 - 99'],
        ['TSH', '4.8', 'mIU/L', '0.4 - 4.2'],
        ['Creatinine', '1.1', 'mg/dL', '0.7 - 1.3'],
    ]

    table = Table(data, colWidths=[220, 80, 80, 120])
    table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ]
        )
    )
    story.append(table)

    doc = SimpleDocTemplate(buffer, pagesize=letter)
    doc.build(story)
    return buffer.getvalue()


def _build_inline_pdf() -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)

    lines = [
        'Collected: 15 Feb 2026',
        'Vitamin D: 18 ng/mL (30 - 100)',
        'Vitamin B12: 220 pg/mL (200 - 900)',
        'SGPT/ALT: 52 U/L (0 - 45)',
        'SGOT/AST: 46 U/L (0 - 40)',
        'T3: 1.2 ng/mL (0.8 - 2.0)',
        'T4: 7.8 ng/dL (5.1 - 14.1)',
    ]

    y = 760
    for line in lines:
        pdf.drawString(40, y, line)
        y -= 24

    pdf.save()
    return buffer.getvalue()


def _build_messy_pdf() -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)

    text = pdf.beginText(40, 760)
    text.textLine('Sample Collected - 16-02-2026')
    text.textLine('')
    text.textLine('CBC PANEL')
    text.textLine('Hemoglobin      13.2      g/dL      (12.0 - 16.0)')
    text.textLine('WBC')
    text.textLine('   7.5 10^3/uL    (4.0 - 10.0)')
    text.textLine('Platelet Count : 250 lakhs/cumm (150 - 450)')
    pdf.drawText(text)

    pdf.save()
    return buffer.getvalue()


def _extract(pdf_bytes: bytes):
    response = client.post(
        '/extract',
        files={'file': ('report.pdf', pdf_bytes, 'application/pdf')},
        data={'userId': 'user-1', 'reportId': 'report-1'},
    )
    return response


def test_extract_table_report_and_validate_schema() -> None:
    response = _extract(_build_table_pdf())

    assert response.status_code == 200, response.text
    parsed = ExtractResponse.model_validate(response.json())

    names = {item.name.value for item in parsed.biomarkers}
    assert {'HbA1c', 'LDL', 'HDL', 'Triglycerides', 'FastingGlucose', 'TSH', 'Creatinine'}.issubset(names)
    assert parsed.meta.parser == 'deterministic'
    assert parsed.meta.pages >= 1
    assert 0.0 <= parsed.meta.confidence <= 1.0


def test_extract_inline_and_messy_reports_cover_many_biomarkers() -> None:
    inline_response = _extract(_build_inline_pdf())
    messy_response = _extract(_build_messy_pdf())

    assert inline_response.status_code == 200, inline_response.text
    assert messy_response.status_code == 200, messy_response.text

    inline_parsed = ExtractResponse.model_validate(inline_response.json())
    messy_parsed = ExtractResponse.model_validate(messy_response.json())

    combined_names = {item.name.value for item in inline_parsed.biomarkers}
    combined_names.update(item.name.value for item in messy_parsed.biomarkers)

    assert {'VitaminD', 'VitaminB12', 'ALT', 'AST', 'T3', 'T4'}.issubset(combined_names)
    assert {'Hemoglobin', 'WBC', 'Platelet'}.issubset(combined_names)


def test_extracts_at_least_ten_biomarkers_across_fixtures() -> None:
    responses = [
        _extract(_build_table_pdf()),
        _extract(_build_inline_pdf()),
        _extract(_build_messy_pdf()),
    ]

    parsed = [ExtractResponse.model_validate(item.json()) for item in responses]

    all_names = {biomarker.name.value for payload in parsed for biomarker in payload.biomarkers}
    assert len(all_names) >= 10
