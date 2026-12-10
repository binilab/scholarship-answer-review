import os

import streamlit as st

from review_answer import draft_with_ollama, review_question
from search_notices import load_sections


st.set_page_config(page_title="국가장학금 답변 검토", layout="centered")
st.title("국가장학금 답변 검토")
st.caption("한국장학재단 1차 공지 · 2026년 2학기와 2027년 1학기")
with st.form("review"):
    semester = st.selectbox("학기", ["질문에서 확인", "2026년 2학기", "2027년 1학기"])
    question = st.text_area("장학금 문의", placeholder="2027년 1학기 1차 신청과 서류제출은 각각 언제까지예요?")
    use_model = st.checkbox("로컬 Ollama로 관련 문장 고르기")
    submitted = st.form_submit_button("검토하기")

if submitted:
    selected = "" if semester == "질문에서 확인" else semester
    result = review_question(question, load_sections(), selected)
    st.subheader(result.action)
    st.text(result.draft)
    if use_model and result.sections:
        try:
            draft = draft_with_ollama(question, result, os.getenv("OLLAMA_MODEL", "qwen2.5:3b"))
        except (OSError, ValueError, KeyError, TypeError) as error:
            st.warning(f"로컬 모델 초안을 표시할 수 없습니다. 위의 공지 기반 초안을 확인해 주세요. ({error})")
        else:
            st.subheader("로컬 모델 초안")
            st.text(draft)
    if result.sections:
        st.subheader("근거 문단")
        for number, section in enumerate(result.sections, 1):
            with st.expander(f"[{number}] {section.semester} {section.round}차 · {section.name}", expanded=True):
                st.text(section.summary)
                st.link_button("한국장학재단 원문", section.source)
