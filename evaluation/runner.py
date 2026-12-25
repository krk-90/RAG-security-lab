"""Dataset loading, offline scoring, and safe live pipeline adapter."""
from __future__ import annotations
import json
import statistics
from pathlib import Path
from typing import Any, Callable
from .metrics import groundedness, retrieval_metrics_by_k, token_f1

REQUIRED = {"id", "question", "relevant_document_ids"}

def load_dataset(path: str | Path) -> list[dict]:
    rows=[]
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        try: row=json.loads(line)
        except json.JSONDecodeError as exc: raise ValueError(f"Invalid JSON on line {line_number}") from exc
        missing=REQUIRED-set(row) if isinstance(row,dict) else REQUIRED
        if missing: raise ValueError(f"Dataset row {line_number} missing required fields: {', '.join(sorted(missing))}")
        if not isinstance(row["id"],str) or not isinstance(row["question"],str) or (row["relevant_document_ids"] is not None and not isinstance(row["relevant_document_ids"],list)): raise ValueError(f"Invalid dataset row {line_number}")
        rows.append(row)
    if not rows: raise ValueError("Dataset is empty")
    if len({r["id"] for r in rows}) != len(rows): raise ValueError("Dataset IDs must be unique")
    return rows

def load_predictions(path: str | Path) -> dict[str,dict]:
    result={}
    for line_number,line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(),1):
        if not line.strip(): continue
        row=json.loads(line)
        if not isinstance(row,dict) or not isinstance(row.get("id"),str): raise ValueError(f"Invalid prediction on line {line_number}")
        if not isinstance(row.get("answer",""),str): raise ValueError("answer must be a string")
        if not isinstance(row.get("retrieved_document_ids",[]),list): raise ValueError("retrieved_document_ids must be a list")
        result[row["id"]]=row
    return result

def evaluate(dataset: list[dict], predictions: dict[str,dict], *, mode="offline", ks=(1,3,5,10)) -> dict:
    per=[]
    for case in dataset:
        pred=predictions.get(case["id"], {})
        labels=case.get("relevant_chunk_ids")
        if labels is None or (labels == [] and case.get("relevant_document_ids")): labels=case.get("relevant_document_ids")
        retrieval=retrieval_metrics_by_k(pred.get("retrieved_chunk_ids",pred.get("retrieved_document_ids",[])),labels,ks,case.get("relevance_grades"))
        row={"id":case["id"],"category":case.get("category","uncategorized"),"retrieval":retrieval,"answer":pred.get("answer"),"error":pred.get("error")}
        for key in ("contexts", "ranked_chunks", "retrieved_document_ids", "retrieved_chunk_ids", "generation_latency_ms", "judge_latency_ms", "judge_metrics"):
            if key in pred: row[key] = pred[key]
        if isinstance(pred.get("answer"),str):
            row.update(groundedness(pred["answer"],pred.get("contexts",case.get("evidence",[]))))
            if case.get("reference_answer"):
                lexical = token_f1(pred["answer"],case["reference_answer"])
                row.update(lexical)
                row["completeness"] = lexical["answer_recall"]
            row["answer_correctness"] = None
            if pred.get("judge_metrics"): row["judge_metrics"] = pred["judge_metrics"]
        for key in ("retrieval_latency_ms","generation_latency_ms","total_latency_ms","token_usage","security","semantic_similarity"):
            if key in pred: row[key]=pred[key]
        per.append(row)
    aggregate={}
    for k in ks:
        for metric in ("precision_at_k","recall_at_k","f1_at_k","hit_rate_at_k","mrr","ndcg_at_k"):
            vals=[r["retrieval"][str(k)][metric] for r in per if r["retrieval"][str(k)][metric] is not None]
            aggregate[f"{metric}@{k}" if metric.endswith("at_k") else f"{metric}@{k}"] = statistics.fmean(vals) if vals else None
    for metric in ("groundedness","unsupported_claim_rate","answer_f1","answer_correctness","semantic_similarity","completeness","total_latency_ms"):
        vals=[r[metric] for r in per if isinstance(r.get(metric),(int,float))]
        aggregate[metric]=statistics.fmean(vals) if vals else None
    for name in ("faithfulness", "answer_relevance", "context_precision", "context_recall", "answer_correctness"):
        values=[row.get("judge_metrics",{}).get(name) for row in per]
        values=[value for value in values if isinstance(value,(int,float))]
        aggregate[f"judge_{name}"]=statistics.fmean(values) if values else None
    categories={}
    for row in per: categories.setdefault(row["category"],[]).append(row)
    aggregate["precision_at_k"] = aggregate.get("precision_at_k@5")
    aggregate["recall_at_k"] = aggregate.get("recall_at_k@5")
    aggregate["f1_at_k"] = aggregate.get("f1_at_k@5")
    return {"schema_version":1,"evaluation_mode":mode,"sample_count":len(per),"aggregate":aggregate,"by_category":{c:{"count":len(rows),"precision_at_5":statistics.fmean(r["retrieval"]["5"]["precision_at_k"] for r in rows),"recall_at_5":statistics.fmean(r["retrieval"]["5"]["recall_at_k"] for r in rows)} for c,rows in categories.items()},"per_example":per}

def run_pipeline(dataset: list[dict], retrieve: Callable, generate: Callable | None = None, *, ks=(1,3,5,10)) -> dict:
    predictions={}
    for case in dataset:
        try:
            docs=retrieve(case["question"],max(ks))
            ids=[str(d.metadata.get("supabase_id",d.metadata.get("document_id",d.metadata.get("id","")))) for d in docs]
            item={"id":case["id"],"retrieved_document_ids":ids,"retrieved_chunk_ids":ids,"contexts":[d.page_content for d in docs],"retrieval_latency_ms":None}
            if generate: item["answer"]=generate(case["question"],docs)
            predictions[case["id"]]=item
        except Exception as exc: predictions[case["id"]]={"id":case["id"],"answer":"","retrieved_document_ids":[],"error":type(exc).__name__}
    return evaluate(dataset,predictions,mode="live" if generate else "retrieval_only",ks=ks)
