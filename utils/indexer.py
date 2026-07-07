import os
import pickle
import unicodedata
import os.path
import re
from datetime import datetime

from utils.pdf_parser import extract_text_from_pdf
from utils.text_processor import get_choseong

# We store the "index" (just a list of pages) in a pickle file
INDEX_DIR = "index_data"
DATA_FILE = os.path.join(INDEX_DIR, "text_data.pkl")

def get_index_stats():
    if not os.path.exists(DATA_FILE):
        return {"doc_count": 0, "last_updated": "Never"}
    
    try:
        with open(DATA_FILE, "rb") as f:
            data = pickle.load(f)
            doc_count = len(data.get("docs", []))
            last_updated = data.get("last_updated", "Unknown")
            return {"doc_count": doc_count, "last_updated": last_updated}
    except Exception as e:
        return {"doc_count": 0, "last_updated": "Error"}

def build_index(docs_dir, force_rebuild=False, progress_callback=None):
    """
    Scans PDF files, extracts text, and saves everything to a single pickle file.
    This effectively "caches" the text for O(n) scanning later.
    """
    if not os.path.exists(INDEX_DIR):
        os.makedirs(INDEX_DIR)
        
    all_docs = []
    
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    files_to_process = []
    project_root = os.getcwd()
    
    for root, dirs, files in os.walk(docs_dir):
        for file in files:
            if file.lower().endswith(".pdf"):
                abs_path = os.path.abspath(os.path.join(root, file))
                rel_path = os.path.relpath(abs_path, start=project_root)
                files_to_process.append((abs_path, rel_path))
    
    total_files = len(files_to_process)
    print(f"Processing {total_files} files...")
    
    for i, (abs_path, rel_path) in enumerate(files_to_process):
        if progress_callback:
            progress_callback(i, total_files, os.path.basename(rel_path))
            
        try:
            parent_dir = os.path.basename(os.path.dirname(abs_path))
            if parent_dir == os.path.basename(docs_dir):
                year = "Unknown"
            else:
                year = parent_dir
                
            filename = os.path.basename(abs_path)
            is_answer = "정답" in filename or "해설" in filename
            
            pages = extract_text_from_pdf(abs_path)
            
            for page in pages:
                text = page['text']
                # Normalize text to NFKC for consistency
                text = unicodedata.normalize('NFKC', text)
                choseong = get_choseong(text)
                
                doc_record = {
                    "file_path": rel_path,
                    "page_num": page['page_num'],
                    "content": text,
                    "choseong": choseong,
                    "year": year,
                    "is_answer": is_answer
                }
                all_docs.append(doc_record)
                
        except Exception as e:
            print(f"Error processing {abs_path}: {e}")
            
    # Save to pickle
    data = {
        "docs": all_docs,
        "last_updated": current_time
    }
    
    with open(DATA_FILE, "wb") as f:
        pickle.dump(data, f)
        
    if progress_callback:
        progress_callback(total_files, total_files, "저장 완료!")

def search_index(query_str, search_choseong=False, expanded_queries=None, year_filter=None, exclude_answers=False):
    """
    Performs a linear scan (O(n)) over the cached text data.
    """
    if not os.path.exists(DATA_FILE):
        return []
        
    try:
        with open(DATA_FILE, "rb") as f:
            data = pickle.load(f)
            docs = data.get("docs", [])
    except Exception:
        return []
        
    results = []
    
    # Normalize query string effectively
    search_terms = expanded_queries if expanded_queries else [query_str]
    search_terms = [t for t in search_terms if t]
    
    if not search_terms:
        return []

    # Case-insensitive search preparation
    normalized_terms = [t.lower() for t in search_terms]
    
    for doc in docs:
        # 1. Apply Filters
        if exclude_answers and doc['is_answer']:
            continue
            
        if year_filter and doc['year'] not in year_filter:
            continue
            
        # 2. Search Logic
        content = doc['content']
        content_lower = content.lower()
        
        target_content = doc['choseong'] if search_choseong else content_lower
        
        match_found = False
        matched_term = None
        
        for term in normalized_terms: 
             t_check = term
             if not search_choseong:
                 t_check = term # already lower
             
             if t_check in target_content:
                 match_found = True
                 matched_term = term
                 break
        
        if match_found:
            # Generate Snippet
            snippet = ""
            
            if search_choseong:
                # Basic snippet for Choseong (just return start of content as backup)
                snippet = content[:200]
            else:
                try:
                    # Find approximate location for snippet
                    # Use the first matched term
                    if matched_term:
                         start_idx = content_lower.find(matched_term)
                         if start_idx != -1:
                             end_idx = start_idx + len(matched_term)
                             ctx_start = max(0, start_idx - 50)
                             ctx_end = min(len(content), end_idx + 50)
                             
                             pre = content[ctx_start:start_idx]
                             match_txt = content[start_idx:end_idx]
                             post = content[end_idx:ctx_end]
                             
                             snippet = f"{pre}**{match_txt}**{post}"
                             snippet = snippet.replace("\n", " ")
                    if not snippet:
                        snippet = content[:200]
                except:
                    snippet = content[:200]

            results.append({
                "file_path": doc["file_path"],
                "page_num": doc["page_num"],
                "content": content,
                "snippet": snippet,
                "score": 1.0, 
                "year": doc.get("year", "Unknown")
            })
            
    return results