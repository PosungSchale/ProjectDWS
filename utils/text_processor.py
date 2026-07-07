from jamo import h2j, j2hcj
import re

# Chemical formula mapping
CHEM_FORMULAS = {
    '수소': ['H', 'H2'],
    '헬륨': ['He'],
    '리튬': ['Li'],
    '베릴륨': ['Be'],
    '붕소': ['B'],
    '탄소': ['C'],
    '질소': ['N', 'N2'],
    '산소': ['O', 'O2'],
    '플루오린': ['F', 'F2'],
    '네온': ['Ne'],
    '나트륨': ['Na'],
    '마그네슘': ['Mg'],
    '알루미늄': ['Al'],
    '규소': ['Si'],
    '인': ['P', 'P4'],
    '황': ['S', 'S8'],
    '염소': ['Cl', 'Cl2'],
    '아르곤': ['Ar'],
    '칼륨': ['K'],
    '칼슘': ['Ca'],
    '메테인': ['CH4'],
    '암모니아': ['NH3'],
    '물': ['H2O'],
    '이산화탄소': ['CO2'],
    '일산화탄소': ['CO'],
    '에탄올': ['C2H5OH'],
    '메탄올': ['CH3OH'],
    '포도당': ['C6H12O6'],
    '아세트산': ['CH3COOH'],
    '염화나트륨': ['NaCl'],
    '수산화나트륨': ['NaOH'],
    '염산': ['HCl'],
    '황산': ['H2SO4'],
    '질산': ['HNO3'],
}

CHOSEONG_LIST = [
    'ㄱ', 'ㄲ', 'ㄴ', 'ㄷ', 'ㄸ', 'ㄹ', 'ㅁ', 'ㅂ', 'ㅃ', 'ㅅ', 
    'ㅆ', 'ㅇ', 'ㅈ', 'ㅉ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ'
]

def get_choseong(text):
    """
    Extracts initial consonants (Choseong) from Korean text.
    Non-Korean characters are REMOVED to reduce index size and improve performance.
    """
    result = []
    for char in text:
        if '가' <= char <= '힣':
            code = ord(char) - 0xAC00
            choseong_idx = code // 588
            result.append(CHOSEONG_LIST[choseong_idx])
        elif char.isspace():
            result.append(" ")
        # Ignore other characters (English, numbers, punctuation)
    return "".join(result)

def expand_query(query):
    """
    Expands the query with chemical formulas if applicable.
    Returns a list of query terms.
    """
    terms = [query]
    if query in CHEM_FORMULAS:
        terms.extend(CHEM_FORMULAS[query])
    return terms

def is_choseong_query(query):
    """
    Checks if the query consists only of Korean consonants (Choseong).
    """
    # Check if it contains at least one Korean consonant and no full Hangul syllables
    has_consonant = False
    for char in query:
        if '가' <= char <= '힣':
            return False
        if char in CHOSEONG_LIST:
            has_consonant = True
            
    return has_consonant

def extract_problem_context(text, keywords=None, choseong_query=None):
    """
    Extracts the full problem text containing the keywords or choseong query.
    Assumes problems start with a number followed by a dot (e.g., "1.").
    """
    if keywords and isinstance(keywords, str):
        keywords = [keywords]
        
    # Find all problem start indices
    # Regex: Start of line, optional whitespace, 1-2 digits, dot
    # Improved regex to be more robust
    problem_starts = [m.start() for m in re.finditer(r'(?m)^\s*\d{1,2}\.', text)]
    
    if not problem_starts:
        return text

    # Add the end of the text as a boundary
    boundaries = problem_starts + [len(text)]
    
    relevant_segments = []
    
    # Check each segment
    for i in range(len(boundaries) - 1):
        start = boundaries[i]
        end = boundaries[i+1]
        segment = text[start:end]
        
        is_match = False
        if choseong_query:
            if choseong_query in get_choseong(segment):
                is_match = True
        elif keywords:
            if any(k in segment for k in keywords):
                is_match = True
                
        if is_match:
            relevant_segments.append(segment.strip())
            
    if not relevant_segments:
        # Check header
        if problem_starts[0] > 0:
            header = text[:problem_starts[0]]
            is_match = False
            if choseong_query:
                if choseong_query in get_choseong(header):
                    is_match = True
            elif keywords:
                if any(k in header for k in keywords):
                    is_match = True
            
            if is_match:
                relevant_segments.append(header.strip())
                
    return "\n\n---\n\n".join(relevant_segments) if relevant_segments else text
