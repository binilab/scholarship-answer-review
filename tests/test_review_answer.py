import unittest

from streamlit.testing.v1 import AppTest

from review_answer import review_question
from search_notices import load_sections


class ReviewAnswerTest(unittest.TestCase):
    def setUp(self):
        self.sections = load_sections()

    def test_combined_deadlines_keep_the_selected_semester(self):
        question = "2027년 1학기 신청 마감과 서류 제출 마감을 각각 알려줘."
        result = review_question(question, self.sections)
        self.assertEqual([section.id for section in result.sections], ["2027-1-a", "2027-1-b"])
        self.assertIn("1월 7일 18시", result.draft)
        self.assertIn("1월 14일 18시", result.draft)
        self.assertNotIn("6월", result.draft)

    def test_missing_term_and_conflicting_selection_request_clarification(self):
        cases = [
            ("서류는 언제까지 내면 돼요?", ""),
            ("2027년 1학기 서류 제출은 언제까지예요?", "2026년 2학기"),
            ("1학기 신청 마감은 언제예요?", "2026년 2학기"),
        ]
        for question, selected in cases:
            with self.subTest(question=question, selected=selected):
                result = review_question(question, self.sections, selected)
                self.assertEqual(result.action, "학기 확인")
                self.assertFalse(result.sections)

    def test_personal_result_and_second_round_dates_are_held(self):
        for question in ("2027년 1학기 제 지급일은 언제예요?", "2027년 1학기 2차 신청 마감은 언제예요?"):
            with self.subTest(question=question):
                result = review_question(question, self.sections)
                self.assertEqual(result.action, "답변 보류")
                self.assertFalse(result.sections)

    def test_out_of_scope_questions_do_not_show_the_first_round_notice(self):
        cases = [
            "2027년 1학기 3차 학생 신청 마감은 언제예요?",
            "2027년 1학기 1차 국가근로장학금 신청은 언제까지예요?",
            "2027년 1학기 1차 신청했는데 제가 합격했는지 알려주세요.",
            "2027년 1학기 2차에서 제출한 신청서를 수정할 수 있나요?",
            "2027년 1학기 재학생의 2차 신청 마감은 언제인가요?",
        ]
        for question in cases:
            with self.subTest(question=question):
                result = review_question(question, self.sections)
                self.assertEqual(result.action, "답변 보류")
                self.assertFalse(result.sections)

    def test_mobile_method_and_application_deadline_answer_both_parts(self):
        question = "2027년 1학기 학생 신청 마감과 앱으로 신청하는 방법을 알려주세요."
        self.assertEqual([section.id for section in review_question(question, self.sections).sections], ["2027-1-a", "2027-1-d"])

    def test_document_requirement_retrieves_requirement_instead_of_deadline(self):
        question = "2027년 1학기 1차인데 저는 서류를 안 내도 신청할 수 있나요?"
        self.assertEqual([section.id for section in review_question(question, self.sections).sections], ["2027-1-e"])

    def test_exact_portfolio_example_shows_both_dates_in_the_app(self):
        app = AppTest.from_file("../app.py").run()
        app.text_area[0].set_value("2027년 1학기 1차 신청과 서류제출은 각각 언제까지예요?")
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.expander), 2)
        self.assertIn("1월 7일 18시", app.text[0].value)
        self.assertIn("1월 14일 18시", app.text[0].value)

    def test_app_shows_sources_or_explains_why_it_did_not_answer(self):
        cases = [
            ("2027년 1학기 서류 마감은 언제예요?", "답변", ["[1] 2027년 1학기 1차 · 나. 서류제출 및 가구원 동의"]),
            ("서류 마감은 언제예요?", "학기 확인", []),
            ("2027년 1학기 제 계좌에 입금됐나요?", "답변 보류", []),
        ]
        for question, action, labels in cases:
            with self.subTest(question=question):
                app = AppTest.from_file("../app.py").run()
                app.text_area[0].set_value(question)
                app.button[0].click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.subheader[0].value, action)
                self.assertEqual([expander.label for expander in app.expander], labels)
