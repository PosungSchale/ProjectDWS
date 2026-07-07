import os
import io
import csv
import platform
from collections import Counter
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import pandas as pd
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from whoosh.index import open_dir
from whoosh.qparser import QueryParser
import re

# --- Advanced Analysis Helpers (No External Libs) ---

def count_syllables(word):
    word = word.lower()
    count = 0
    vowels = "aeiouy"
    if word[0] in vowels:
        count += 1
    for index in range(1, len(word)):
        if word[index] in vowels and word[index - 1] not in vowels:
            count += 1
    if word.endswith("e"):
        count -= 1
    if count == 0:
        count += 1
    return count

def calculate_readability(text):
    # Flesch-Kincaid Grade Level approximation
    sentences = safe_sent_tokenize(text)
    if not sentences: return 0
    
    words = safe_word_tokenize(text)
    words = [w for w in words if w.isalnum()]
    if not words: return 0
    
    syllable_count = sum(count_syllables(w) for w in words)
    
    avg_sentence_length = len(words) / len(sentences)
    avg_syllables_per_word = syllable_count / len(words)
    
    # Formula: 0.39 * (words/sentences) + 11.8 * (syllables/words) - 15.59
    score = 0.39 * avg_sentence_length + 11.8 * avg_syllables_per_word - 15.59
    return max(0, score)

def get_related_terms(sentences, queries, top_n=10):
    # Simple frequency analysis excluding stopwords and query terms
    stopwords = set(['the', 'be', 'to', 'of', 'and', 'a', 'in', 'that', 'have', 'i', 'it', 'for', 'not', 'on', 'with', 'he', 'as', 'you', 'do', 'at', 'this', 'but', 'his', 'by', 'from', 'they', 'we', 'say', 'her', 'she', 'or', 'an', 'will', 'my', 'one', 'all', 'would', 'there', 'their', 'what', 'so', 'up', 'out', 'if', 'about', 'who', 'get', 'which', 'go', 'me', 'when', 'make', 'can', 'like', 'time', 'no', 'just', 'him', 'know', 'take', 'people', 'into', 'year', 'your', 'good', 'some', 'could', 'them', 'see', 'other', 'than', 'then', 'now', 'look', 'only', 'come', 'its', 'over', 'think', 'also', 'back', 'after', 'use', 'two', 'how', 'our', 'work', 'first', 'well', 'way', 'even', 'new', 'want', 'because', 'any', 'these', 'give', 'day', 'most', 'us', 'is', 'are', 'was', 'were'])
    
    query_terms = set(q.lower() for q in queries)
    counter = Counter()
    
    for sent in sentences:
        words = safe_word_tokenize(sent)
        for w in words:
            w_lower = w.lower()
            if w_lower.isalnum() and w_lower not in stopwords and w_lower not in query_terms and len(w_lower) > 2:
                counter[w_lower] += 1
                
    return counter.most_common(top_n)

# Fallback wrappers - Pure Python implementations (No NLTK)
def safe_sent_tokenize(text):
    # Split by sentence terminators but respect common abbreviations
    # This is a simplified regex approach
    return re.split(r'(?<=[.!?])\s+(?=[A-Z가-힣])', text)

def safe_word_tokenize(text):
    # Separate punctuation
    return re.findall(r'\b\w+\b|[^\w\s]', text)

def safe_pos_tag(tokens):
    # Rule-based tagging
    tagged = []
    for token in tokens:
        lower = token.lower()
        if re.match(r'^[0-9]+$', token):
            tag = 'CD' # Cardinal number
        elif token in ['.', ',', '!', '?', ';', ':']:
            tag = '.'
        elif lower in ['the', 'a', 'an']:
            tag = 'DT' # Determiner
        elif lower in ['in', 'on', 'at', 'by', 'for', 'with', 'about', 'of']:
            tag = 'IN' # Preposition
        elif lower in ['i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them']:
            tag = 'PRP' # Pronoun
        elif lower in ['is', 'am', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did']:
            tag = 'VB' # Verb
        elif lower.endswith('ly'):
            tag = 'RB' # Adverb
        elif lower.endswith('ed') or lower.endswith('ing'):
            tag = 'VB' # Verb (simplified)
        elif lower.endswith('tion') or lower.endswith('ment') or lower.endswith('ness') or lower.endswith('ity'):
            tag = 'NN' # Noun
        else:
            tag = 'NN' # Default to Noun
        tagged.append((token, tag))
    return tagged

def safe_lemmatize(word):
    # Simple suffix stripping
    lower = word.lower()
    if lower.endswith('s') and not lower.endswith('ss'):
        return lower[:-1]
    elif lower.endswith('ed'):
        return lower[:-2]
    elif lower.endswith('ing'):
        return lower[:-3]
    return lower

# Register a Korean font (Malgun Gothic is common on Windows)
# If not found, fallback to a standard font, but Korean won't render.
# We will try to find a font.
FONT_NAME = 'Helvetica' # Default fallback
FONT_PATHS = [
    "C:/Windows/Fonts/malgun.ttf", # Malgun Gothic
    "C:/Windows/Fonts/gulim.ttc",  # Gulim
    "C:/Windows/Fonts/batang.ttc", # Batang
]

for path in FONT_PATHS:
    if os.path.exists(path):
        try:
            # For TTC files, we might need to specify subfontIndex, but TTFont usually handles TTF.
            # ReportLab's TTFont can handle some TTCs if we are lucky or if it's just a renamed TTF.
            # But strictly speaking, TTC requires index. Let's try.
            if path.endswith('.ttc'):
                # Try loading as TTF first (sometimes works), if not, we might need a different approach
                # But ReportLab TTFont doesn't support TTC index directly in constructor in older versions.
                # Let's stick to malgun.ttf as primary.
                pass
            else:
                pdfmetrics.registerFont(TTFont('KoreanFont', path))
                FONT_NAME = 'KoreanFont'
                break
        except:
            continue

def get_total_word_count(index_dir="index_data"):
    if not os.path.exists(index_dir):
        return 1
    try:
        ix = open_dir(index_dir)
        with ix.reader() as r:
            # This is an approximation using field length
            return r.field_length("content")
    except:
        return 1

def analyze_search_results(queries, results, total_word_count, max_linguistic_analysis=500, simple_mode=False):
    # Ensure queries is a list
    if isinstance(queries, str):
        queries = [queries]
    
    # Initialize stats structure
    stats = {
        "queries": queries,
        "unique_pages": len(results), # Renamed for clarity
        "total_keyword_hits": 0,      # Sum of per-keyword counts
        "ratio": 0.0,
        "per_keyword": {q: {
            "count": 0,
            "year_counts": Counter(),
            "pos_counts": Counter(),
            "ngrams": Counter(),
            "sentences": []
        } for q in queries},
        "combined_year_counts": Counter(),
        "avg_sentence_length": 0,
        "avg_readability_score": 0,
        "related_terms": [],
        "details": []
    }
    
    # lemmatizer = WordNetLemmatizer() # Removed NLTK dependency
    all_sentence_lengths = []
    all_readability_scores = []
    all_sentences_for_context = []
    
    # Optimization: Separate counting loop from linguistic analysis loop
    # 1. Fast Counting Loop (All results)
    for i, res in enumerate(results):
        content = res.get('content', '')
        year = res.get('year', 'Unknown')
        file_path = res.get('file_path', '')
        snippet = res.get('snippet', '')
        
        # Year validation
        if str(year).isdigit():
            y_int = int(year)
            if y_int > 2026:
                year = "Unknown"
        
        stats['combined_year_counts'][year] += 1
        
        # Identify which keywords are in this result
        found_keywords = []
        content_lower = content.lower()
        for q in queries:
            if q.lower() in content_lower:
                found_keywords.append(q)
                stats['per_keyword'][q]['count'] += 1
                stats['per_keyword'][q]['year_counts'][year] += 1
        
        # Add to details (Limit details if too many? Maybe limit to 1000 for PDF size)
        if i < 1000:
            formatted_snippet = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', snippet)
            stats['details'].append({
                "year": year,
                "file": os.path.basename(file_path),
                "page": res.get('page_num', '?'),
                "snippet": formatted_snippet,
                "keywords": ", ".join(found_keywords)
            })
        
        # 2. Linguistic Analysis (Limited subset)
        if not simple_mode and i < max_linguistic_analysis:
            # Calculate readability for the whole content snippet or full content?
            # Using full content might be slow, let's use the snippet + surrounding if possible, 
            # but we only have content. Let's use content but limit length if needed.
            # For accuracy, full content is better.
            r_score = calculate_readability(content[:5000]) # Limit to first 5000 chars for speed
            all_readability_scores.append(r_score)
            
            sentences = safe_sent_tokenize(content)
            for sent in sentences:
                sent_lower = sent.lower()
                # Check which keywords are in this sentence
                for q in queries:
                    if q.lower() in sent_lower:
                        stats['per_keyword'][q]['sentences'].append(sent)
                        all_sentences_for_context.append(sent)
                        all_sentence_lengths.append(len(sent))
                        
                        # POS & N-grams for this keyword
                        tokens = safe_word_tokenize(sent)
                        tags = safe_pos_tag(tokens)
                        
                        # POS
                        for word, tag in tags:
                            lemma = safe_lemmatize(word.lower())
                            if lemma == q.lower() or word.lower() == q.lower():
                                if tag.startswith('N'):
                                    stats['per_keyword'][q]['pos_counts']['Noun'] += 1
                                elif tag.startswith('V'):
                                    stats['per_keyword'][q]['pos_counts']['Verb'] += 1
                                else:
                                    stats['per_keyword'][q]['pos_counts']['Other'] += 1
                        
                        # N-grams
                        try:
                            indices = [i for i, x in enumerate(tokens) if q.lower() in x.lower()]
                            for idx in indices:
                                start = max(0, idx - 2)
                                end = min(len(tokens), idx + 3)
                                ngram = " ".join(tokens[start:end])
                                stats['per_keyword'][q]['ngrams'][ngram] += 1
                        except:
                            pass

    if all_sentence_lengths:
        stats['avg_sentence_length'] = sum(all_sentence_lengths) / len(all_sentence_lengths)
        
    if all_readability_scores:
        stats['avg_readability_score'] = sum(all_readability_scores) / len(all_readability_scores)
        
    if all_sentences_for_context:
        stats['related_terms'] = get_related_terms(all_sentences_for_context, queries)
    
    # Calculate total keyword hits
    stats['total_keyword_hits'] = sum(stats['per_keyword'][q]['count'] for q in queries)
    
    # Ratio based on unique pages (Document Frequency Ratio)
    stats['ratio'] = (stats['unique_pages'] / total_word_count) * 100 if total_word_count > 0 else 0
    
    return stats

def set_korean_font():
    # Check system and set font family for Matplotlib
    system_name = platform.system()
    font_family = 'sans-serif' # Default fallback
    
    if system_name == "Windows":
        # Malgun Gothic is standard on Windows 10+
        font_family = 'Malgun Gothic'
    elif system_name == "Darwin": # macOS
        font_family = 'AppleGothic'
    elif system_name == "Linux":
        # Try to find NanumGothic or similar
        # This is a best-effort guess
        font_list = [f.name for f in fm.fontManager.ttflist]
        if 'NanumGothic' in font_list:
            font_family = 'NanumGothic'
        elif 'NanumBarunGothic' in font_list:
            font_family = 'NanumBarunGothic'
            
    plt.rc('font', family=font_family)
    plt.rc('axes', unicode_minus=False) # Fix minus sign display

def create_comparison_chart(stats):
    set_korean_font() # Ensure font is set before plotting
    
    queries = stats['queries']
    
    # Collect all years
    all_years = set()
    for q in queries:
        all_years.update(stats['per_keyword'][q]['year_counts'].keys())
    
    # Filter valid years
    valid_years = sorted([y for y in all_years if str(y).isdigit()])
    
    if not valid_years:
        return None

    plt.figure(figsize=(8, 5))
    
    # Plot line for each keyword
    for q in queries:
        counts = [stats['per_keyword'][q]['year_counts'].get(y, 0) for y in valid_years]
        plt.plot(valid_years, counts, marker='o', label=q)
    
    plt.title('Yearly Frequency Comparison')
    plt.xlabel('Year')
    plt.ylabel('Count')
    plt.legend()
    plt.grid(True, linestyle='--', alpha=0.7)
    plt.xticks(rotation=45)
    plt.tight_layout()
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close()
    return buf

def get_csv_data(stats):
    queries = stats['queries']
    
    # Collect all years
    all_years = set()
    for q in queries:
        all_years.update(stats['per_keyword'][q]['year_counts'].keys())
    
    valid_years = sorted([y for y in all_years if str(y).isdigit()])
    
    # Prepare DataFrame
    data = []
    for y in valid_years:
        row = {"Year": y}
        for q in queries:
            row[q] = stats['per_keyword'][q]['year_counts'].get(y, 0)
        data.append(row)
        
    df = pd.DataFrame(data)
    return df.to_csv(index=False).encode('utf-8-sig')

def generate_ppt_report(stats, output_path):
    prs = Presentation()
    
    # Slide 1: Title
    slide_layout = prs.slide_layouts[0] # Title Slide
    slide = prs.slides.add_slide(slide_layout)
    title = slide.shapes.title
    subtitle = slide.placeholders[1]
    
    title.text = "Search Result Report"
    subtitle.text = f"Keywords: {', '.join(stats['queries'])}\nGenerated by Project DWS"
    
    # Slide 2: Summary
    slide_layout = prs.slide_layouts[1] # Title and Content
    slide = prs.slides.add_slide(slide_layout)
    title = slide.shapes.title
    title.text = "Summary Statistics"
    
    content = slide.placeholders[1]
    text_frame = content.text_frame
    text_frame.text = f"Unique Pages Found: {stats['unique_pages']}"
    
    p = text_frame.add_paragraph()
    p.text = f"Total Keyword Hits: {stats['total_keyword_hits']}"
    p = text_frame.add_paragraph()
    p.text = f"Total Word Ratio: {stats['ratio']:.6f}%"
    p = text_frame.add_paragraph()
    p.text = f"Avg Sentence Length: {stats['avg_sentence_length']:.2f}"
    p = text_frame.add_paragraph()
    p.text = f"Avg Readability Score: {stats.get('avg_readability_score', 0):.2f} (Flesch-Kincaid)"
    
    for q in stats['queries']:
        p = text_frame.add_paragraph()
        p.text = f" - {q}: {stats['per_keyword'][q]['count']} hits"

    # Slide 3: Related Terms
    if stats.get('related_terms'):
        slide_layout = prs.slide_layouts[1]
        slide = prs.slides.add_slide(slide_layout)
        title = slide.shapes.title
        title.text = "Related Concepts"
        
        content = slide.placeholders[1]
        text_frame = content.text_frame
        text_frame.text = "Top co-occurring terms in context:"
        
        for term, count in stats['related_terms'][:8]:
            p = text_frame.add_paragraph()
            p.text = f"{term} ({count})"
            p.level = 1

    # Slide 4: Chart
    chart_buf = create_comparison_chart(stats)
    if chart_buf:
        slide_layout = prs.slide_layouts[5] # Blank
        slide = prs.slides.add_slide(slide_layout)
        title_shape = slide.shapes.title
        if title_shape:
            title_shape.text = "Yearly Trends"
        
        slide.shapes.add_picture(chart_buf, Inches(1), Inches(1.5), width=Inches(8))

    # Slide 5: Detailed Results (First few)
    slide_layout = prs.slide_layouts[1]
    slide = prs.slides.add_slide(slide_layout)
    title = slide.shapes.title
    title.text = "Top Results"
    
    content = slide.placeholders[1]
    text_frame = content.text_frame
    text_frame.text = "Recent hits:"
    
    for detail in stats['details'][:5]:
        p = text_frame.add_paragraph()
        p.text = f"[{detail['year']}] {detail['file']} (p.{detail['page']})"
        p.level = 1
        # Snippet might be too long or have HTML tags, strip them for PPT
        clean_snippet = re.sub(r'<[^>]+>', '', detail['snippet'])
        p = text_frame.add_paragraph()
        p.text = clean_snippet[:100] + "..."
        p.level = 2

    prs.save(output_path)
    return output_path


def generate_pdf_report(stats, output_path):
    doc = SimpleDocTemplate(output_path, pagesize=A4)
    styles = getSampleStyleSheet()
    
    # Custom style for Korean support
    style_normal = ParagraphStyle(
        'KoreanNormal',
        parent=styles['Normal'],
        fontName=FONT_NAME,
        fontSize=10,
        leading=14,
        wordWrap='CJK', # Enable CJK line wrapping
        splitLongWords=1
    )
    style_title = ParagraphStyle(
        'KoreanTitle',
        parent=styles['Title'],
        fontName=FONT_NAME,
        fontSize=18,
        leading=22,
        spaceAfter=20
    )
    style_heading = ParagraphStyle(
        'KoreanHeading',
        parent=styles['Heading2'],
        fontName=FONT_NAME,
        fontSize=14,
        leading=18,
        spaceBefore=15,
        spaceAfter=10
    )

    elements = []
    
    # Title
    queries_str = ", ".join(stats['queries'])
    elements.append(Paragraph(f"검색 결과 보고서: {queries_str}", style_title))
    elements.append(Spacer(1, 12))
    
    # Executive Summary
    elements.append(Paragraph("1. Executive Summary (핵심 요약)", style_heading))
    
    # Determine trend
    years = sorted(stats['combined_year_counts'].keys())
    trend_text = "데이터 부족으로 트렌드 분석 불가"
    if len(years) >= 2:
        first_half = years[:len(years)//2]
        second_half = years[len(years)//2:]
        count_first = sum(stats['combined_year_counts'][y] for y in first_half)
        count_second = sum(stats['combined_year_counts'][y] for y in second_half)
        if count_second > count_first:
            trend_text = "최근 증가 추세 (Increasing Trend)"
        elif count_second < count_first:
            trend_text = "최근 감소 추세 (Decreasing Trend)"
        else:
            trend_text = "안정적 유지 (Stable)"
            
    max_year = max(stats['combined_year_counts'], key=stats['combined_year_counts'].get) if stats['combined_year_counts'] else "N/A"
    
    summary_text = f"""
    본 보고서는 '{queries_str}' 키워드에 대한 심층 분석 결과를 담고 있습니다. 
    총 {stats['unique_pages']}개의 문서에서 관련 내용이 발견되었으며, 
    가장 빈번하게 등장한 연도는 {max_year}년입니다. 
    전반적인 출제 경향은 '{trend_text}'를 보이고 있습니다.
    문서의 평균 가독성 지수(Readability Score)는 {stats.get('avg_readability_score', 0):.1f}로 분석되었습니다.
    """
    elements.append(Paragraph(summary_text, style_normal))
    elements.append(Spacer(1, 12))

    # Summary Stats Table
    elements.append(Paragraph("2. 상세 통계 지표", style_heading))
    summary_data = [
        ["검색된 고유 페이지 수", f"{stats['unique_pages']} 건"],
        ["키워드 발견 총 횟수 (누적)", f"{stats['total_keyword_hits']} 건"],
        ["전체 단어 대비 비율", f"{stats['ratio']:.6f}%"],
        ["평균 문장 길이", f"{stats['avg_sentence_length']:.2f} 단어"],
        ["평균 가독성 지수 (Flesch-Kincaid)", f"{stats.get('avg_readability_score', 0):.2f}"],
    ]
    
    # Add per-keyword summary
    for q in stats['queries']:
        summary_data.append([f"'{q}' 검색 건수", f"{stats['per_keyword'][q]['count']} 건"])

    t = Table(summary_data, colWidths=[200, 250])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), FONT_NAME),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 12))
    
    # Related Terms
    if stats.get('related_terms'):
        elements.append(Paragraph("3. 연관 개념 (Related Concepts)", style_heading))
        rel_text = ", ".join([f"{t}({c})" for t, c in stats['related_terms']])
        elements.append(Paragraph(f"문맥에서 자주 함께 등장하는 단어들: {rel_text}", style_normal))
        elements.append(Spacer(1, 12))
    
    # Year Chart
    elements.append(Paragraph("4. 연도별 빈도 비교", style_heading))
    chart_buf = create_comparison_chart(stats)
    if chart_buf:
        elements.append(Image(chart_buf, width=400, height=250))
    else:
        elements.append(Paragraph("데이터가 충분하지 않아 그래프를 생성할 수 없습니다.", style_normal))
    elements.append(Spacer(1, 12))
    
    # Linguistic Analysis
    elements.append(Paragraph("5. 언어적 맥락 분석 (키워드별)", style_heading))
    
    for q in stats['queries']:
        elements.append(Paragraph(f"<b>[{q}] 분석</b>", style_normal))
        
        # POS
        pos_counts = stats['per_keyword'][q]['pos_counts']
        pos_text = ", ".join([f"{k}: {v}" for k, v in pos_counts.items()])
        elements.append(Paragraph(f"- 품사 분포: {pos_text}", style_normal))
        
        # Top N-grams
        ngrams = stats['per_keyword'][q]['ngrams']
        if ngrams:
            elements.append(Paragraph(f"- 주요 등장 문맥 (N-grams):", style_normal))
            for ngram, count in ngrams.most_common(3):
                elements.append(Paragraph(f"  * {ngram} ({count}회)", style_normal))
        else:
            elements.append(Paragraph("- 주요 문맥 데이터 없음", style_normal))
        
        elements.append(Spacer(1, 6))
    
    elements.append(Spacer(1, 12))
    
    # Detailed Results Table
    elements.append(PageBreak())
    elements.append(Paragraph("6. 상세 검색 결과 (전체 목록)", style_heading))
    
    # Table Header
    table_data = [["연도", "파일", "페이지", "키워드", "문맥 (Snippet)"]]
    
    # Table Content
    for detail in stats['details']:
        # Wrap snippet in Paragraph to handle bold tags and wrapping
        snippet_para = Paragraph(detail['snippet'], style_normal)
        
        # Wrap file name to prevent overflow
        file_para = Paragraph(detail['file'], style_normal)
        
        table_data.append([
            str(detail['year']),
            file_para, # Use Paragraph for file name too
            str(detail['page']),
            detail['keywords'],
            snippet_para
        ])
    
    # Create Table
    # Adjust column widths: Year(35), File(90), Page(25), Keywords(50), Snippet(Rest)
    # Total width should be around 500-540 depending on margins.
    # Let's optimize: Year(35), File(100), Page(25), Keywords(50), Snippet(330) -> Total 540
    t_details = Table(table_data, colWidths=[35, 100, 25, 50, 330], repeatRows=1)
    
    t_details.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey), # Header background
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('FONTNAME', (0, 0), (-1, -1), FONT_NAME),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('LEFTPADDING', (0, 0), (-1, -1), 3),
        ('RIGHTPADDING', (0, 0), (-1, -1), 3),
        ('WORDWRAP', (0, 0), (-1, -1), 'CJK'), # Ensure wrapping in table cells
    ]))
    
    elements.append(t_details)

    doc.build(elements)
    return output_path

