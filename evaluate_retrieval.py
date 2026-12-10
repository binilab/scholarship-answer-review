"""학기를 고정하고 키워드·임베딩 검색의 근거 문단 순위를 비교한다."""

import argparse
from collections import defaultdict
import json
from math import hypot
from pathlib import Path
from urllib.request import Request, urlopen

from search_notices import load_sections, search


LIMIT = 3
MIN_KEYWORD_RESULTS = 2
METHODS = ("키워드", "임베딩", "조건부 보완")


def unit_vector(vector):
    length = hypot(*vector)
    if not length:
        raise ValueError("임베딩에 길이가 0인 벡터가 들어 있습니다.")
    return tuple(value / length for value in vector)


def embed(texts, model):
    request = Request(
        "http://127.0.0.1:11434/api/embed",
        data=json.dumps({"model": model, "input": texts, "truncate": False}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=120) as response:
        vectors = json.load(response)["embeddings"]
    if len(vectors) != len(texts):
        raise ValueError("요청한 텍스트 수와 Ollama가 반환한 임베딩 수가 다릅니다.")
    return [unit_vector(vector) for vector in vectors]


def compare(cases, sections, encode):
    sections_by_semester = defaultdict(list)
    for section in sections:
        sections_by_semester[section.semester].append(section)

    section_vectors = dict(zip(
        (section.id for section in sections),
        encode([f"{section.name}\n{section.summary}" for section in sections]),
        strict=True,
    ))
    # 임베딩 단독 기준선도 채점하므로 모든 질문의 벡터를 여기서 계산한다.
    question_vectors = encode([case["question"] for case in cases])

    results = []
    for case, query_vector in zip(cases, question_vectors, strict=True):
        candidates = sections_by_semester[case["semester"]]
        expected = set(case["evidence"])
        if not expected or not expected.issubset(section.id for section in candidates):
            raise ValueError(f"{case['id']}: 학기와 정답 근거 ID를 확인하세요.")

        keyword_ids = [section.id for section in search(case["question"], candidates, limit=LIMIT)]

        def similarity(section):
            return sum(q * d for q, d in zip(query_vector, section_vectors[section.id], strict=True))

        embedding_ids = [
            section.id for section in sorted(candidates, key=similarity, reverse=True)[:LIMIT]
        ]
        use_embedding = len(keyword_ids) < MIN_KEYWORD_RESULTS
        combined_ids = list(keyword_ids)
        if use_embedding:
            combined_ids.extend(
                evidence_id for evidence_id in embedding_ids if evidence_id not in keyword_ids
            )
        orders = dict(zip(METHODS, (keyword_ids, embedding_ids, combined_ids[:LIMIT]), strict=True))
        results.append({
            **case,
            "조건부_임베딩": use_embedding,
            "상위_근거": orders,
            "누락_근거": {
                method: sorted(expected.difference(evidence_ids))
                for method, evidence_ids in orders.items()
            },
        })
    return results


def summarize(results):
    return {
        "전체": len(results),
        "모든_근거_포함": {
            method: sum(not row["누락_근거"][method] for row in results) for method in METHODS
        },
        "임베딩이_필요한_질문": {
            "키워드": 0,
            "임베딩": len(results),
            "조건부 보완": sum(row["조건부_임베딩"] for row in results),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("--model", default="bge-m3:latest")
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    if not cases:
        parser.error("검색을 비교할 질문이 없습니다.")
    try:
        results = compare(cases, load_sections(), lambda texts: embed(texts, args.model))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"검색 평가를 실행하지 못했습니다. {error}\n")

    groups = defaultdict(list)
    for row in results:
        groups[row["kind"]].append(row)
    print(json.dumps({
        "임베딩_모델": args.model,
        "근거_최대_개수": LIMIT,
        "조건부_키워드_최소_개수": MIN_KEYWORD_RESULTS,
        "전체": summarize(results),
        "유형별": {kind: summarize(rows) for kind, rows in groups.items()},
        "질문별": results,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

