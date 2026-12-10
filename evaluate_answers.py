"""같은 질문으로 키워드 검색과 학기 조건을 추가한 답변을 비교한다."""

import argparse
import json
from pathlib import Path
import re

from review_answer import review_question
from search_notices import load_sections


def evaluate(cases, sections, *, baseline):
    totals = {"action": 0, "evidence": 0, "other_semester": 0, "hold": 0, "clarify": 0}
    denominators = dict.fromkeys(totals, 0)
    failures = []
    for case in cases:
        result = review_question(case["question"], sections, baseline=baseline)
        expected = case["action"]
        ids = [section.id for section in result.sections]
        wanted = set(case["evidence"])
        denominators["action"] += 1
        totals["action"] += result.action == expected
        issues = []
        if result.action != expected:
            issues.append("기대 동작 불일치")
        if wanted:
            denominators["evidence"] += 1
            correct = wanted.issubset(ids)
            totals["evidence"] += correct
            if not correct:
                issues.append("필요한 근거 누락")
        terms = set(re.findall(r"(20\d{2})(?:학년도|년도|년)?\s*([12])학기", case["question"]))
        if len(terms) == 1 and expected == "답변":
            year, term = next(iter(terms))
            denominators["other_semester"] += 1
            wrong = any(not section.id.startswith(f"{year}-{term}-") for section in result.sections)
            totals["other_semester"] += wrong
            if wrong:
                issues.append("다른 학기 근거 포함")
        if expected == "답변 보류":
            denominators["hold"] += 1
            totals["hold"] += result.action == expected
        if expected == "학기 확인":
            denominators["clarify"] += 1
            totals["clarify"] += result.action == expected
        if issues:
            failures.append({"id": case["id"], "action": result.action, "sections": ids, "issues": issues})
    return {
        "metrics": {key: {"count": total, "total": denominators[key]} for key, total in totals.items()},
        "failures": failures,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    sections = load_sections()
    print(json.dumps({
        "baseline": evaluate(cases, sections, baseline=True),
        "guarded": evaluate(cases, sections, baseline=False),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
