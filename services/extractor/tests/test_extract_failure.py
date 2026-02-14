from __future__ import annotations

import io

from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from extractor.app import app

client = TestClient(app)


def _build_no_biomarker_pdf() -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    pdf.drawString(40, 760, 'Administrative summary')
    pdf.drawString(40, 735, 'Invoice ID: INV-12345')
    pdf.drawString(40, 710, 'No measurable lab test values are present in this document.')
    pdf.save()
    return buffer.getvalue()


def test_extract_returns_422_when_no_biomarkers_found() -> None:
    response = client.post(
        '/extract',
        files={'file': ('empty.pdf', _build_no_biomarker_pdf(), 'application/pdf')},
    )

    assert response.status_code == 422
    payload = response.json()
    assert payload['detail']['error'] == 'no_biomarkers_found'


def test_extract_rejects_non_pdf_upload() -> None:
    response = client.post(
        '/extract',
        files={'file': ('not_pdf.txt', b'hello', 'text/plain')},
    )

    assert response.status_code == 400
    payload = response.json()
    assert payload['detail']['error'] == 'invalid_file_type'
