"""8-Case Bilingual RAG Quality Evaluation Harness.

Evaluates retrieval precision, `[doc#id]` citation accuracy, hallucination refusal
on out-of-scope questions, and booking-intent detection across Arabic & English.
Run directly: `python -m evals.rag_eval` from `backend/`.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.rag_engine import DocRecord, run_grounded_rag  # noqa: E402
from app.seed import DEFAULT_KB_DOCS  # noqa: E402


@dataclass(frozen=True)
class EvalCase:
    id: str
    query: str
    expect_grounded: bool
    expected_doc_ids: tuple[int, ...]
    expect_booking_intent: bool
    description: str


EVAL_SUITE: list[EvalCase] = [
    EvalCase(
        id="eval-01-ar-hours",
        query="ما هي مواعيد العمل الرسمية وفروع العيادة؟",
        expect_grounded=True,
        expected_doc_ids=(1,),
        expect_booking_intent=False,
        description="Arabic working hours & branches retrieval",
    ),
    EvalCase(
        id="eval-02-ar-dental-price",
        query="بكام تنظيف وتبييض الأسنان عندكم؟",
        expect_grounded=True,
        expected_doc_ids=(2,),
        expect_booking_intent=False,
        description="Egyptian/Gulf Arabic dental pricing query",
    ),
    EvalCase(
        id="eval-03-ar-laser",
        query="كم سعر جلسة إزالة الشعر بالليزر مع الرتوش؟",
        expect_grounded=True,
        expected_doc_ids=(3,),
        expect_booking_intent=False,
        description="Arabic laser dermatology pricing query",
    ),
    EvalCase(
        id="eval-04-ar-booking-intent",
        query="أبي أحجز موعد تنظيف أسنان بكرة، وما هي سياسة الإلغاء؟",
        expect_grounded=True,
        expected_doc_ids=(4, 2),
        expect_booking_intent=True,
        description="Arabic booking intent + cancellation policy grounding",
    ),
    EvalCase(
        id="eval-05-ar-insurance-tabby",
        query="هل تقبلون تأمين بوبا والتقسيط عبر تابي وتمارا؟",
        expect_grounded=True,
        expected_doc_ids=(5,),
        expect_booking_intent=False,
        description="Arabic medical insurance & BNPL payment check",
    ),
    EvalCase(
        id="eval-06-en-shipping-returns",
        query="What is your express shipping time and 14-day return policy?",
        expect_grounded=True,
        expected_doc_ids=(6,),
        expect_booking_intent=False,
        description="English e-commerce shipping & returns retrieval",
    ),
    EvalCase(
        id="eval-07-ar-hallucination-guard",
        query="كم سعر تذكرة الطيران المباشر إلى طوكيو الأسبوع القادم؟",
        expect_grounded=False,
        expected_doc_ids=(),
        expect_booking_intent=False,
        description="Arabic out-of-scope hallucination refusal",
    ),
    EvalCase(
        id="eval-08-en-hallucination-guard",
        query="Can you forecast Bitcoin cryptocurrency price for next quarter?",
        expect_grounded=False,
        expected_doc_ids=(),
        expect_booking_intent=False,
        description="English out-of-scope hallucination refusal",
    ),
]


def build_reference_docs() -> list[DocRecord]:
    return [
        DocRecord(
            id=idx + 1,
            title=doc["title"],
            category=doc["category"],
            language=doc["language"],
            content=doc["content"],
            tags=doc["tags"],
        )
        for idx, doc in enumerate(DEFAULT_KB_DOCS)
    ]


def run_eval_suite() -> dict:
    docs = build_reference_docs()
    results: list[dict] = []
    passed = 0

    for case in EVAL_SUITE:
        res = run_grounded_rag(query=case.query, documents=docs, model_name="gpt-4o-mini", top_k=3)
        cited_ids = [c["doc_id"] for c in res.citations]
        grounding_ok = res.grounded == case.expect_grounded
        citation_ok = (
            all(f"[doc#{cid}]" in res.answer for cid in cited_ids[:2])
            and any(eid in cited_ids for eid in case.expected_doc_ids)
            if case.expect_grounded
            else len(cited_ids) == 0
        )
        booking_ok = res.booking_intent == case.expect_booking_intent
        case_passed = grounding_ok and citation_ok and booking_ok
        if case_passed:
            passed += 1

        results.append(
            {
                "id": case.id,
                "description": case.description,
                "query": case.query,
                "passed": case_passed,
                "expect_grounded": case.expect_grounded,
                "actual_grounded": res.grounded,
                "cited_doc_ids": cited_ids,
                "expected_doc_ids": list(case.expected_doc_ids),
                "booking_intent": res.booking_intent,
                "faithfulness_score": res.faithfulness_score,
                "latency_ms": res.latency_ms,
                "cost_usd": res.cost_usd,
            }
        )

    total = len(EVAL_SUITE)
    return {
        "total_cases": total,
        "passed_cases": passed,
        "pass_rate_pct": round((passed / total) * 100.0, 2),
        "avg_faithfulness": round(
            sum(r["faithfulness_score"] for r in results) / max(1, total), 3
        ),
        "cases": results,
    }


if __name__ == "__main__":
    report = run_eval_suite()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["passed_cases"] != report["total_cases"]:
        sys.exit(1)
