"""먼저 문의를 분류하고 해당 학기의 공지 근거로 답변을 작성한다."""

from dataclasses import dataclass
import json
import re
from urllib.request import Request, urlopen

from search_notices import NoticeSection, normalize, search


TERM = re.compile(r"(?<!\d)(20\d{2})(?:학년도|년도|년)?([12])학기")
PERSONAL = re.compile(
    r"제계좌|내계좌|지급일|입금|선발된|선발됐|선정됐|선정되었|"
    r"합격했(?:는지|나요|습니까)|합격여부|선정여부|제성적|지원금액|얼마받"
)
OTHER_SCHOLARSHIP = re.compile(r"국가근로|근로장학금|교내장학금|교외장학금")
ROUND = re.compile(r"(?<!\d)(\d+)차(?!례)")
SECOND_ROUND_SCHEDULE = re.compile(r"2차.{0,12}(?:시작|마감|기간|언제|며칠)")
CHANGE = re.compile(r"수정|취소|고쳐|바꾸|변경|재신청")
ELIGIBILITY = re.compile(r"재학생|신입생|편입생|재입학생|복학생|구제|신청대상")
MOBILE = re.compile(r"앱|휴대폰|스마트폰|핸드폰|모바일|통합신청")
DOCUMENTS = re.compile(r"서류|동의|가구원|부모님")
APPLICATION_DATE = re.compile(
    r"학생신청|접수|신청마감|신청기간|신청이랑|신청해요|신청기한|신청(?:과|와|및)(?=서류|가구원|동의)"
)
DOCUMENT_REQUIREMENT = re.compile(r"대상|모두|전원|서류[를는도]?안내도|서류[를는도]?안내면|서류[를는도]?꼭내야")


@dataclass(frozen=True)
class AnswerReview:
    action: str
    draft: str
    sections: tuple[NoticeSection, ...] = ()


def _topics(text: str) -> tuple[str, ...]:
    if CHANGE.search(text) or ("완료" in text and "확인" in text):
        return ("e",)
    if ELIGIBILITY.search(text):
        return ("c",)
    if MOBILE.search(text):
        return ("a", "d") if APPLICATION_DATE.search(text) else ("d",)
    if "서류" in text and DOCUMENT_REQUIREMENT.search(text) and "마감" not in text:
        return ("e",)
    if DOCUMENTS.search(text):
        if APPLICATION_DATE.search(text):
            return ("a", "b", "e") if "서류" in text and "동의" in text else ("a", "b")
        return ("b",)
    return ("a",) if re.search(r"신청|접수|인증|공휴일|주말|지원구간", text) else ()


def _from_sections(sections: tuple[NoticeSection, ...], no_match: str) -> AnswerReview:
    if not sections:
        return AnswerReview("답변 보류", no_match)
    draft = "\n\n".join(f"[{number}] {section.summary}" for number, section in enumerate(sections, 1))
    return AnswerReview("답변", draft, sections)


def review_question(
    question: str, sections: list[NoticeSection], selected: str = "", *, baseline: bool = False,
) -> AnswerReview:
    text = normalize(question)
    if not text:
        return AnswerReview("답변 보류", "검토할 질문을 입력해 주세요.")
    if baseline:
        return _from_sections(tuple(search(question, sections)), "키워드로 찾은 공지 근거가 없습니다.")
    if OTHER_SCHOLARSHIP.search(text):
        return AnswerReview("답변 보류", "이 도구는 국가장학금 1차 신청 공지를 다룹니다. 문의하신 장학금의 공지를 확인해 주세요.")
    if PERSONAL.search(text):
        return AnswerReview("답변 보류", "공개 공지에서 개인별 결과나 지급 정보를 확인할 수 없습니다. 한국장학재단에서 본인 신청 내역을 확인해 주세요.")

    topics = _topics(text)
    if not topics:
        return AnswerReview("답변 보류", "이 질문에 답할 근거를 두 학기의 1차 신청 공지에서 찾지 못했습니다.")
    terms = {f"{year}년 {term}학기" for year, term in TERM.findall(text)}
    if selected and terms and terms != {selected}:
        return AnswerReview("학기 확인", "선택한 학기와 질문에 적힌 학기가 다릅니다. 확인할 학기를 하나로 맞춰 주세요.")
    if selected:
        mentioned_terms = set(re.findall(r"([12])학기", text))
        if mentioned_terms and not all(selected.endswith(f"{term}학기") for term in mentioned_terms):
            return AnswerReview("학기 확인", "선택한 학기와 질문에 적힌 학기가 다릅니다. 확인할 학기를 하나로 맞춰 주세요.")
        terms = {selected}
    if len(terms) != 1:
        return AnswerReview("학기 확인", "어느 연도와 학기의 공지를 확인할까요? 2026년 2학기 또는 2027년 1학기를 알려 주세요.")
    semester = terms.pop()
    rounds = set(ROUND.findall(text))
    if rounds - {"1", "2"} or (
        "2" in rounds
        and not (
            (topics == ("c",) and not SECOND_ROUND_SCHEDULE.search(text))
            or (topics == ("e",) and "1" in rounds)
        )
    ):
        return AnswerReview("답변 보류", "확인할 수 있는 자료는 1차 신청 공지입니다. 문의하신 차수의 공지를 확인해 주세요.")

    by_topic = {section.id[-1]: section for section in sections if section.semester == semester and section.round == 1}
    matches = tuple(by_topic[topic] for topic in topics if topic in by_topic)
    return _from_sections(matches, "이 학기의 1차 신청 공지는 현재 자료에 없습니다.")


def draft_with_ollama(question: str, result: AnswerReview, model: str) -> str:
    if not result.sections:
        return result.draft
    sentences = [
        f"[{number}] {sentence}"
        for number, section in enumerate(result.sections, 1)
        for sentence in re.split(r"(?<=[.!?])\s+", section.summary)
    ]
    choices = "\n".join(f"{index}. {sentence}" for index, sentence in enumerate(sentences, 1))
    messages = [
        {
            "role": "system",
            "content": "질문에 직접 답하는 공지 문장 번호를 고르세요. 여러 조건을 물으면 모두 포함하세요. JSON의 ids 배열에 번호만 적으세요.",
        },
        {"role": "user", "content": f"질문\n{question}\n\n공지 문장\n{choices}"},
    ]
    schema = {
        "type": "object",
        "properties": {"ids": {"type": "array", "items": {"type": "integer"}}},
        "required": ["ids"],
    }
    payload = json.dumps({
        "model": model, "messages": messages, "stream": False,
        "format": schema, "options": {"temperature": 0},
    })
    request = Request(
        "http://127.0.0.1:11434/api/chat",
        data=payload.encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=35) as response:
        indices = json.loads(json.load(response)["message"]["content"])["ids"]
    if not isinstance(indices, list) or not indices or any(
        type(index) is not int or not 1 <= index <= len(sentences) for index in indices
    ):
        raise ValueError("모델이 유효한 공지 문장 번호를 고르지 못했습니다.")
    return "\n\n".join(sentences[index - 1] for index in dict.fromkeys(indices))
