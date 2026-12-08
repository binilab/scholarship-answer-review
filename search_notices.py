"""두 학기 1차 공지에서 질문과 관련 있는 항목을 찾는다."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re


NOTICE_FILE = Path(__file__).resolve().parent / "자료" / "1차-공지.json"


@dataclass(frozen=True)
class NoticeSection:
    id: str
    semester: str
    round: int
    name: str
    summary: str
    source: str
    keywords: tuple[str, ...]


def load_sections(path: Path = NOTICE_FILE) -> list[NoticeSection]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        NoticeSection(
            f"{notice['id']}-{key}", notice["semester"], notice["round"], section["name"],
            notice["summaries"][key], notice["source"], tuple(section["keywords"]),
        )
        for notice in data["notices"]
        for key, section in data["sections"].items()
    ]


def normalize(text: str) -> str:
    return re.sub(r"[^0-9가-힣a-z]", "", text.lower())


def search(question: str, sections: list[NoticeSection], limit: int = 3) -> list[NoticeSection]:
    query = normalize(question)
    ranked = []
    for section in sections:
        matched = sum(normalize(word) in query for word in section.keywords)
        if matched:
            # 학기가 맞으면 동점에서 먼저 보여준다. 다른 학기도 후보로 남는다.
            semester_match = normalize(section.semester) in query
            ranked.append((matched, semester_match, section))
    ranked.sort(key=lambda item: item[:2], reverse=True)
    return [section for _, _, section in ranked[:limit]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", help="검색할 질문")
    args = parser.parse_args()

    results = search(args.question, load_sections())
    if not results:
        print("질문과 겹치는 공지 항목을 찾지 못했습니다.")
    for number, section in enumerate(results, 1):
        print(f"{number}. [{section.semester} {section.round}차] {section.name}")
        print(f"   요약: {section.summary}")
        print(f"   원문: {section.source}")


if __name__ == "__main__":
    main()
