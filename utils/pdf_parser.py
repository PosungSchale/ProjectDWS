import fitz  # PyMuPDF
import logging
import re
import os
from PIL import Image
import pytesseract

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Tesseract configuration for Windows
# Common installation path for Tesseract on Windows
DEFAULT_TESSERACT_PATH = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
if os.path.exists(DEFAULT_TESSERACT_PATH):
    pytesseract.pytesseract.tesseract_cmd = DEFAULT_TESSERACT_PATH

def is_text_corrupted(text):
    """
    Detects if the extracted text is corrupted (Mojibake).
    Checks for high frequency of replacement characters or Private Use Area characters.
    """
    if not text:
        return False
        
    total_len = len(text)
    if total_len == 0:
        return False

    # 1. REPLACEMENT CHARACTER (U+FFFD)
    # Often appears when mapping fails.
    unknown_count = text.count('\ufffd')
    
    # 2. Private Use Area (U+E000 to U+F8FF)
    # PDF fonts often map glyphs to PUA. If we see many, extraction likely failed to map to Unicode.
    pua_count = sum(1 for c in text if '\ue000' <= c <= '\uf8ff')

    # Thresholds (tunable)
    if (unknown_count / total_len) > 0.05:  # More than 5% unknown
        return True
    
    if (pua_count / total_len) > 0.1:       # More than 10% PUA
        return True
    
    return False

def extract_text_from_pdf(pdf_path):
    """
    Extracts text from a PDF file using simple word-based extraction.
    This avoids complex layout analysis and ensures all text is captured,
    including text in boxes or with special formatting.
    """
    doc = fitz.open(pdf_path)
    pages_content = []

    for page_num, page in enumerate(doc):
        # Extract words directly to avoid layout parsing issues
        # get_text("words") returns: (x0, y0, x1, y1, "word", block_no, line_no, word_no)
        try:
            words = page.get_text("words")
            if not words:
                text_content = ""
            else:
                # Join all words with spaces
                text_content = " ".join([w[4] for w in words])
        except Exception as e:
            logger.error(f"Error extracting text from {pdf_path} page {page_num+1}: {e}")
            text_content = ""

        # Mojibake detection (optional, but good to keep)
        if is_text_corrupted(text_content):
            logger.warning(f"Mojibake detected in {os.path.basename(pdf_path)} (Page {page_num+1}). Attempting OCR fallback...")
            try:
                mat = fitz.Matrix(2, 2)
                pix = page.get_pixmap(matrix=mat)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                ocr_text = pytesseract.image_to_string(img, lang='kor+eng')
                if ocr_text.strip():
                    text_content = " ".join(ocr_text.split()) # Normalize whitespace
            except Exception as e:
                logger.error(f"OCR failed for Page {page_num+1}: {e}")

        pages_content.append({
            'page_num': page_num + 1,
            'text': text_content
        })
        
    doc.close()
    return pages_content
    return pages_content

def get_word_bboxes(pdf_path, page_num, word):
    """
    Finds bounding boxes of a word on a specific page.
    page_num is 1-based.
    """
    doc = fitz.open(pdf_path)
    if page_num < 1 or page_num > len(doc):
        return []
    
    page = doc[page_num - 1]
    # search_for returns a list of Rect objects
    bboxes = page.search_for(word)
    doc.close()
    return bboxes
