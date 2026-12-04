import re
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_PAGES = 25
MAX_CHARS = 15000
MAX_BYTES = 10 * 1024 * 1024
SHORT_TEXT = (
    'Could not extract enough text from this PDF. '
    'Try a text-based PDF or paste the story manually.'
)


def extract_text_from_pdf(data, content_type=None):
    """Extract text with the same input limits as the React PDF.js helper."""
    if (content_type and content_type != 'application/pdf') or not isinstance(data, (bytes, bytearray)):
        raise ValueError('Please upload a PDF file.')
    if len(data) > MAX_BYTES:
        raise ValueError('PDF must be 10 MB or smaller.')
    if not data.startswith(b'%PDF'):
        raise ValueError('Please upload a PDF file.')

    try:
        reader = PdfReader(BytesIO(data))
        total_pages = len(reader.pages)
        parts = []
        for index in range(min(total_pages, MAX_PAGES)):
            page_text = reader.pages[index].extract_text() or ''
            page_text = re.sub(r'\s+', ' ', page_text).strip()
            if page_text:
                parts.append(page_text)
    except PdfReadError as exc:
        raise ValueError('Could not read this PDF.') from exc

    text = '\n\n'.join(parts)
    if total_pages > MAX_PAGES:
        text += f'\n\n[Only the first {MAX_PAGES} pages were imported.]'
    text = text[:MAX_CHARS]
    if len(text) < 50:
        raise ValueError(SHORT_TEXT)
    return text
