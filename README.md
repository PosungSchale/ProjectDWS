# Project DWS - SAT Search Engine

## 개요
수능 시험지(PDF) 내의 단어, 화학식, 초성을 검색할 수 있는 데스크탑 어플리케이션입니다.

## 설치 방법

1. 필수 라이브러리 설치:
   ```bash
   pip install -r requirements.txt
   ```

2. PDF 파일 준비:
   `docs` 폴더 안에 검색할 PDF 파일들을 넣어주세요.

## 실행 방법

```bash
(python -m) streamlit run app.py
```

## 주요 기능

1. **단어 검색**: 일반적인 단어 검색 (예: "지구과학")
2. **화학식 검색**: 한글로 화학 물질 이름을 입력하면 화학식도 함께 검색 (예: "수소" -> "수소", "H", "H2")
3. **초성 검색**: 한글 초성으로 검색 (예: "ㅎㄱ" -> "한국", "환경" 등)
4. **다국어 지원**: 한국어, 영어 및 기타 언어 지원
5. **PDF 바로 열기**: 검색 결과에서 파일을 직접 열 수 있습니다.

## 기술 스택
- **Frontend/Backend**: Streamlit
- **Search Engine**: Whoosh (Inverted Index, BM25F)
- **PDF Parsing**: PyMuPDF (fitz)
- **Text Processing**: Jamo (Hangul decomposition)
