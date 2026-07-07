import unittest
import sys
import os

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.text_processor import get_choseong, expand_query, is_choseong_query, extract_problem_context

class TestTextProcessor(unittest.TestCase):

    def test_get_choseong(self):
        # Basic Korean
        self.assertEqual(get_choseong("안녕하세요"), "ㅇㄴㅎㅅㅇ")
        # Mixed with spaces
        self.assertEqual(get_choseong("수능 시험"), "ㅅㄴ ㅅㅎ")
        # Mixed with English/Numbers (should be ignored based on implementation)
        self.assertEqual(get_choseong("Hello 123"), " ") # Only space is preserved
        self.assertEqual(get_choseong("화학1"), "ㅎㅎ")

    def test_expand_query(self):
        # Chemical formula expansion
        self.assertIn("H2O", expand_query("물"))
        self.assertIn("물", expand_query("물"))
        
        # No expansion
        self.assertEqual(expand_query("사과"), ["사과"])
        
        # Case sensitivity check (if applicable, though dict keys are Korean)
        self.assertIn("CO2", expand_query("이산화탄소"))

    def test_is_choseong_query(self):
        self.assertTrue(is_choseong_query("ㄱㄴㄷ"))
        self.assertTrue(is_choseong_query("ㅎㅇ"))
        self.assertFalse(is_choseong_query("가나다"))
        self.assertFalse(is_choseong_query("ㄱㄴ다")) # Mixed
        self.assertFalse(is_choseong_query("abc"))

    def test_extract_problem_context(self):
        text = """
1. 다음 글의 내용으로 가장 적절한 것은?
이것은 첫 번째 문제입니다.
중요한 키워드가 여기에 있습니다.

2. 다음 빈칸에 들어갈 말로 적절한 것은?
두 번째 문제입니다.
"""
        # Test keyword extraction
        context = extract_problem_context(text, keywords=["키워드"])
        self.assertIn("1. 다음 글의 내용으로 가장 적절한 것은?", context)
        self.assertIn("이것은 첫 번째 문제입니다.", context)
        self.assertNotIn("2. 다음 빈칸에 들어갈 말로 적절한 것은?", context)

        # Test choseong extraction
        # "키워드" -> "ㅋㅇㄷ"
        context_choseong = extract_problem_context(text, choseong_query="ㅋㅇㄷ")
        self.assertIn("1. 다음 글의 내용으로 가장 적절한 것은?", context_choseong)
        
        # Test no match
        context_none = extract_problem_context(text, keywords=["없는단어"])
        # If no specific problem block matches (or keyword not found in blocks), it falls back to full text
        self.assertEqual(context_none, text)

if __name__ == '__main__':
    unittest.main()
