import unittest
import sys
import os
import shutil
import tempfile
from unittest.mock import patch, MagicMock

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import utils.indexer
from utils.indexer import build_index, search_index, KoreanNgramFilter
from whoosh.analysis import Token

class TestIndexer(unittest.TestCase):

    def setUp(self):
        # Create a temporary directory for the index
        self.test_dir = tempfile.mkdtemp()
        self.index_dir = os.path.join(self.test_dir, "index_data")
        self.docs_dir = os.path.join(self.test_dir, "docs")
        os.makedirs(self.docs_dir)
        
        # Patch the INDEX_DIR in the module
        self.original_index_dir = utils.indexer.INDEX_DIR
        utils.indexer.INDEX_DIR = self.index_dir

    def tearDown(self):
        # Restore INDEX_DIR
        utils.indexer.INDEX_DIR = self.original_index_dir
        # Remove temporary directory
        shutil.rmtree(self.test_dir)

    def test_korean_ngram_filter(self):
        # Test the custom filter directly
        filter_obj = KoreanNgramFilter(minsize=2, maxsize=3)
        
        # Helper to run filter
        def run_filter(text):
            token = Token(text=text)
            return [t.text for t in filter_obj([token])]

        # Korean text
        tokens = run_filter("학교")
        self.assertIn("학교", tokens) # Original
        self.assertIn("학교", tokens) # Ngram (size 2)
        # Note: "학교" is length 2. minsize=2. 
        # Logic: for start in range(2): for size in range(2, 4): end=start+size.
        # start=0, size=2 -> "학교". size=3 -> break.
        # start=1, size=2 -> "교" (end=3 > len).
        # Wait, logic says: if size == len_text: continue.
        # So "학교" (len 2) -> size 2 == len -> continue.
        # So it should ONLY yield original token if length is small?
        # Let's check logic:
        # if any('\uac00' <= c <= '\ud7a3' for c in text): yield t (original)
        # ... if size == len_text: continue
        # So for "학교", it yields "학교" (original). Loop size=2 matches len, continues.
        # So only "학교".
        
        # Let's try "대학교" (len 3)
        # Original: "대학교"
        # Ngrams:
        # start=0, size=2 -> "대학"
        # start=0, size=3 -> "대학교" (skip, == len)
        # start=1, size=2 -> "학교"
        tokens = run_filter("대학교")
        self.assertIn("대학교", tokens)
        self.assertIn("대학", tokens)
        self.assertIn("학교", tokens)

        # English text (should pass through)
        tokens = run_filter("ABC")
        self.assertEqual(tokens, ["ABC"])

    @patch('utils.indexer.extract_text_from_pdf')
    @patch('os.walk')
    @patch('os.path.getmtime')
    def test_build_and_search(self, mock_mtime, mock_walk, mock_extract):
        # Setup mocks
        mock_mtime.return_value = 1000.0
        
        # Mock file structure: docs/2024/test.pdf
        mock_walk.return_value = [
            (self.docs_dir, ['2024'], []),
            (os.path.join(self.docs_dir, '2024'), [], ['test.pdf'])
        ]
        
        # Mock PDF content
        mock_extract.return_value = [
            {'page_num': 1, 'text': "이것은 수능 시험지 테스트입니다. 화학1 문제."},
            {'page_num': 2, 'text': "두 번째 페이지입니다. 정답은 1번."}
        ]

        # Build Index
        build_index(self.docs_dir, force_rebuild=True)
        
        # Verify index exists
        self.assertTrue(os.path.exists(self.index_dir))
        
        # Search Index
        # 1. Basic Search
        results = search_index("수능")
        self.assertTrue(len(results) > 0)
        self.assertEqual(results[0]['page_num'], 1)
        
        # 2. Search with Year Filter
        results = search_index("수능", year_filter=["2024"])
        self.assertTrue(len(results) > 0)
        
        results = search_index("수능", year_filter=["2023"])
        self.assertEqual(len(results), 0)
        
        # 3. Search Choseong
        # "ㅎㅎ" -> "화학" (in "화학1")
        results = search_index("ㅎㅎ", search_choseong=True)
        self.assertTrue(len(results) > 0)
        self.assertIn("화학", results[0]['content'])

if __name__ == '__main__':
    unittest.main()
