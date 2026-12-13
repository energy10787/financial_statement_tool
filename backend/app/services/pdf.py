from io import BytesIO

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.page import Page
from pdfplumber.utils import cluster_objects
from pdfplumber.utils.exceptions import PdfminerException

from app.parsers.base import ParseError, StatementDocument
from app.parsers.text import Line, Word

# Other dashes are printed as minus signs and in date ranges.
_DASHES = str.maketrans({"\u2212": "-", "\u2013": "-", "\u2014": "-"})


def read_document(content: bytes) -> StatementDocument:
    """Extract the text of a PDF, or raise ParseError with a readable reason."""
    try:
        with pdfplumber.open(BytesIO(content)) as pdf:
            lines = [line for page in pdf.pages for line in _read_lines(page)]
    except PdfminerException as error:
        if any(isinstance(cause, PDFPasswordIncorrect) for cause in error.args):
            raise ParseError("This PDF is password protected. Save an unlocked copy first.") from error
        raise ParseError("This file is not a readable PDF.") from error
    if not lines:
        raise ParseError("This PDF has no text. It may be a scan, which would need OCR.")
    return StatementDocument(lines)


def _read_lines(page: Page) -> list[Line]:
    # The gap that separates words scales with the font size, because a fixed gap joins
    # the words of small print.
    # Sideways text is print codes in the margin, which would be mixed into the rows.
    upright = page.filter(lambda item: item.get("upright", True))
    words = upright.extract_words(x_tolerance_ratio=0.15)
    rows = cluster_objects(words, lambda word: (word["top"] + word["bottom"]) / 2, tolerance=2)
    return [
        Line(
            words=tuple(
                Word(word["text"].translate(_DASHES), word["x0"], word["x1"])
                for word in sorted(row, key=lambda word: word["x0"])
            ),
            page=page.page_number,
            top=min(word["top"] for word in row),
            bottom=max(word["bottom"] for word in row),
        )
        for row in rows
    ]
