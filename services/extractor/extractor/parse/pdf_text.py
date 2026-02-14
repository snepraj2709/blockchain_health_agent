from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import pdfplumber


@dataclass(slots=True)
class ParsedPdfContent:
    pages: int
    page_texts: list[str]
    tables: list[list[list[str]]]

    @property
    def full_text(self) -> str:
        return '\n'.join(self.page_texts)


def parse_pdf_content(pdf_bytes: bytes) -> ParsedPdfContent:
    page_texts: list[str] = []
    tables: list[list[list[str]]] = []

    with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            page_texts.append(page.extract_text() or '')

            extracted_tables = page.extract_tables() or []
            for table in extracted_tables:
                normalized_rows: list[list[str]] = []
                for row in table:
                    if not row:
                        continue
                    normalized_rows.append([(cell or '').strip() for cell in row])
                if normalized_rows:
                    tables.append(normalized_rows)

        return ParsedPdfContent(pages=len(pdf.pages), page_texts=page_texts, tables=tables)
