import streamlit as st
import os
import platform
import subprocess
import re
import webbrowser
import unicodedata
from pathlib import Path
from utils.indexer import build_index, search_index, get_index_stats
from utils.text_processor import is_choseong_query, expand_query, extract_problem_context
from utils.report_generator import analyze_search_results, generate_pdf_report, generate_ppt_report, get_csv_data, get_total_word_count

st.set_page_config(page_title="SAT Search Engine", layout="wide")

st.title("📚 수능 시험지 검색 솔루션")

# Sidebar
st.sidebar.header("관리자 메뉴")

def run_indexing(force_rebuild=False):
    progress_bar = st.sidebar.progress(0)
    status_text = st.sidebar.empty()
    
    def update_progress(current, total, filename):
        if total > 0:
            progress = min(1.0, (current + 1) / total)
        else:
            progress = 1.0
        progress_bar.progress(progress)
        status_text.text(f"처리 중: {filename}")

    with st.spinner("작업 진행 중..."):
        build_index("docs", force_rebuild=force_rebuild, progress_callback=update_progress)
    
    status_text.empty()
    progress_bar.empty()
    st.sidebar.success("작업 완료!")

if st.sidebar.button("데이터베이스 생성/업데이트"):
    st.sidebar.info("전체 문서를 확인하여 데이터베이스를 생성합니다. 시간이 소요될 수 있습니다.")
    run_indexing(force_rebuild=True)

@st.cache_data(ttl=60)
def get_cached_stats():
    return get_index_stats()

@st.cache_data
def get_available_years():
    available_years = []
    if os.path.exists("docs"):
        for item in os.listdir("docs"):
            if os.path.isdir(os.path.join("docs", item)):
                # Assume folder names are years or categories
                available_years.append(item)
    available_years.sort(reverse=True)
    return available_years

stats = get_cached_stats()
st.sidebar.info(f"데이터베이스 문서 수: {stats['doc_count']}")
if stats['last_updated'] != "Unknown":
     st.sidebar.caption(f"Last Updated: {stats['last_updated']}")

# Year Filter
st.sidebar.divider()
st.sidebar.header("검색 필터")

# Scan docs folder for available years
available_years = get_available_years()

selected_years = st.sidebar.multiselect("연도 선택", options=available_years, default=[])

exclude_answers = st.sidebar.checkbox("정답표/해설지 제외", value=False)

# Main Search
query_input = st.text_input("검색어를 입력하세요 (쉼표로 구분하여 여러 단어 검색 가능)", placeholder="예: 수소, 산소, H2")

if query_input:
    # 1. Normalize Query (NFKC) to match indexer behavior
    normalized_input = unicodedata.normalize('NFKC', query_input)
    
    # Parse queries
    queries = [q.strip() for q in normalized_input.split(',') if q.strip()]
    
    if not queries:
        st.stop()
        
    # Determine search type (only support choseong/expansion for single query for now, or apply to all?)
    # For simplicity in multi-keyword mode, we might disable complex expansion or apply to each.
    # Let's apply expansion to each query and combine them with OR.
    
    all_search_terms = []
    choseong_mode = False
    
    # Check if ANY query is choseong (mixed mode not fully supported by indexer logic easily, assume all same type or fallback)
    # If user types "ㅎㄱ, 수소", it's ambiguous. Let's assume standard search if mixed, or handle separately.
    # For "Big Tech" level, we should handle it. But `search_index` expects one mode.
    # Let's assume if any is choseong, we treat as choseong? No, choseong index is separate.
    # Let's stick to: if all are choseong, use choseong mode. Else standard.
    
    if all(is_choseong_query(q) for q in queries):
        choseong_mode = True
        if any(len(q) < 2 for q in queries):
             st.warning("초성 검색은 2글자 이상 입력해야 합니다.")
             st.stop()
        st.info(f"🔍 초성 검색 모드로 동작합니다: {queries}")
        all_search_terms = queries
    else:
        # Standard search
        expanded_map = {}
        for q in queries:
            expanded = expand_query(q)
            if len(expanded) > 1:
                expanded_map[q] = expanded
                all_search_terms.extend(expanded)
            else:
                all_search_terms.append(q)
        
        if expanded_map:
            st.info(f"🧪 확장 검색 적용됨: {expanded_map}")
    
    # Construct effective query string for Whoosh
    # If multiple terms, we want documents containing ANY of them (OR logic)
    # search_index handles `expanded_queries` as OR. We can pass all terms there.
    
    # Search
    # We pass the first query as dummy query_str if we use expanded_queries for everything
    # Or we can join them.
    combined_query_str = " ".join(queries) # Just for display or fallback
    
    results = search_index(combined_query_str, search_choseong=choseong_mode, expanded_queries=all_search_terms, year_filter=selected_years, exclude_answers=exclude_answers)
    
    st.subheader(f"검색 결과: {len(results)} 건 (키워드: {', '.join(queries)})")

    if results:
        with st.expander("📊 검색 결과 보고서 및 데이터 다운로드", expanded=True):
            col_pdf, col_ppt, col_csv = st.columns(3)
            
            # Prepare stats once if needed
            # But we only run analysis when button clicked to save resources?
            # Or run it once and cache? Streamlit reruns script on interaction.
            # Let's put analysis inside the button blocks or a shared block if multiple buttons need it.
            # Better: Check if any button is clicked. But Streamlit buttons are independent.
            # We can use session state to store stats?
            
            # For simplicity, we'll re-run analysis. It's fast enough for text.
            
            with col_pdf:
                if st.button("📄 PDF 보고서 생성"):
                    with st.spinner("PDF 생성 중..."):
                        try:
                            total_words = get_total_word_count()
                            stats = analyze_search_results(queries, results, total_words)
                            
                            safe_name = "_".join([q for q in queries if q.isalnum()])[:20]
                            report_filename = f"Report_{safe_name}.pdf"
                            
                            generate_pdf_report(stats, report_filename)
                            
                            with open(report_filename, "rb") as f:
                                st.download_button(
                                    label="📥 PDF 다운로드",
                                    data=f.read(),
                                    file_name=report_filename,
                                    mime="application/pdf"
                                )
                        except Exception as e:
                            st.error(f"Error: {e}")

            with col_ppt:
                if st.button("📊 PPT 보고서 생성"):
                    with st.spinner("PPT 생성 중..."):
                        try:
                            total_words = get_total_word_count()
                            stats = analyze_search_results(queries, results, total_words)
                            
                            safe_name = "_".join([q for q in queries if q.isalnum()])[:20]
                            report_filename = f"Report_{safe_name}.pptx"
                            
                            generate_ppt_report(stats, report_filename)
                            
                            with open(report_filename, "rb") as f:
                                st.download_button(
                                    label="📥 PPT 다운로드",
                                    data=f.read(),
                                    file_name=report_filename,
                                    mime="application/vnd.openxmlformats-officedocument.presentationml.presentation"
                                )
                        except Exception as e:
                            st.error(f"Error: {e}")

            with col_csv:
                if st.button("📈 CSV 데이터 다운로드"):
                    with st.spinner("데이터 추출 중..."):
                        try:
                            total_words = get_total_word_count()
                            # Use simple_mode=True for CSV to skip heavy linguistic analysis
                            stats = analyze_search_results(queries, results, total_words, simple_mode=True)
                            
                            csv_data = get_csv_data(stats)
                            safe_name = "_".join([q for q in queries if q.isalnum()])[:20]
                            
                            st.download_button(
                                label="📥 CSV 다운로드",
                                data=csv_data,
                                file_name=f"Data_{safe_name}.csv",
                                mime="text/csv"
                            )
                        except Exception as e:
                            st.error(f"Error: {e}")
        
        for i, res in enumerate(results):
            with st.container():
                # Simplified display: Only File and Page
                st.markdown(f"**파일**: `{res['file_path']}` (Page {res['page_num']})")
                
                # Highlight keywords in snippet if available
                snippet = res.get('snippet', '')
                if snippet:
                    st.markdown(f"> ... {snippet} ...")
                    
                st.divider()

    else:
        st.warning("검색 결과가 없습니다.")

# Footer
st.markdown("---")
st.caption("Project DWS - SAT Search Engine | Powered by Whoosh & Streamlit")
