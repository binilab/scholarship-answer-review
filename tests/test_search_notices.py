import unittest

from search_notices import load_sections, search


class SearchNoticesTest(unittest.TestCase):
    def setUp(self):
        self.sections = load_sections()

    def test_both_terms_have_five_sections_and_sources(self):
        self.assertEqual(len({section.id for section in self.sections}), 10)
        for semester, source_id in [("2026년 2학기", "20890"), ("2027년 1학기", "21508")]:
            sections = [section for section in self.sections if section.semester == semester]
            self.assertEqual(len(sections), 5)
            self.assertTrue(all(section.round == 1 and section.source.endswith(source_id) for section in sections))

    def test_distinct_deadlines_for_the_same_term(self):
        query = "2027년 1학기 1차는 언제까지 신청해요? 서류랑 가구원 동의도 마감이 같아요?"
        results = {section.id: section for section in search(query, self.sections)}
        self.assertIn("2027년 1월 7일 18시", results["2027-1-a"].summary)
        self.assertIn("2027년 1월 14일 18시", results["2027-1-b"].summary)

    def test_requested_semester_wins_a_keyword_tie(self):
        results = search("2026년 2학기 1차 학생 신청 마감이 언제였나요?", self.sections)
        self.assertEqual(results[0].id, "2026-2-a")

    def test_unrelated_question_has_no_candidates(self):
        self.assertEqual(search("도서관은 몇 시에 문을 닫나요?", self.sections), [])
