import os
import sys
from whoosh.analysis import RegexTokenizer, LowercaseFilter
from utils.indexer import KoreanNgramFilter
from utils.pdf_parser import extract_text_from_pdf

# Setup Analyzer
my_analyzer = RegexTokenizer(expression=r"[a-zA-Z0-9가-힣]+") | LowercaseFilter() | KoreanNgramFilter(minsize=2, maxsize=5)

def analyze_text(text):
    print(f"Analyzing text: '{text}'")
    tokens = [t.text for t in my_analyzer(text)]
    print(f"Tokens: {tokens}")
    return tokens

# Target File
pdf_path = r"q:\ProjectDWS\docs\2009\[2009_수리] 수리영역-가형(홀수).pdf"

if not os.path.exists(pdf_path):
    print(f"File not found: {pdf_path}")
    # Try another one if that one doesn't exist (maybe encoding issue in filename?)
    # I'll list the dir to be sure of the name if this fails, but I'll try to match loosely first.
    for f in os.listdir(r"q:\ProjectDWS\docs\2009"):
        if "수리" in f and "가형" in f and f.endswith(".pdf"):
            pdf_path = os.path.join(r"q:\ProjectDWS\docs\2009", f)
            print(f"Found file: {pdf_path}")
            break

if os.path.exists(pdf_path):
    print(f"Extracting from: {pdf_path}")
    pages = extract_text_from_pdf(pdf_path)
    found = False
    for page in pages:
        text = page['text']
        if "좌표평면" in text:
            print(f"Found '좌표평면' on page {page['page_num']}")
            # Show context
            idx = text.find("좌표평면")
            start = max(0, idx - 20)
            end = min(len(text), idx + 20)
            print(f"Context: ...{text[start:end]}...")
            
            # Analyze the specific phrase found
            phrase = text[idx:idx+10] # "좌표평면에서..."
            analyze_text(phrase)
            found = True
            break
    
    if not found:
        print("'좌표평면' not found in the PDF text.")
else:
    print("Could not find the PDF file.")

# Test Analyzer on query
print("\n--- Query Analysis ---")
analyze_text("좌표평면")
