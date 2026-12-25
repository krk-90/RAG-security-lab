"""Human-readable report and experiment comparison helpers."""
from __future__ import annotations
import json
from pathlib import Path

def compare(left: dict, right: dict) -> dict:
    a=dict(left.get("aggregate",{})); b=dict(right.get("aggregate",{}))
    a.update({f"security.{key}": value for key,value in left.get("security",{}).items() if isinstance(value,(int,float)) or value is None})
    b.update({f"security.{key}": value for key,value in right.get("security",{}).items() if isinstance(value,(int,float)) or value is None})
    keys=sorted(set(a)|set(b)); metrics={}
    for key in keys:
        x,y=a.get(key),b.get(key)
        metrics[key]={"left":x,"right":y,"delta":(y-x if isinstance(x,(int,float)) and isinstance(y,(int,float)) else None)}
    return {"left_samples":left.get("sample_count"),"right_samples":right.get("sample_count"),"metrics":metrics}

def markdown(report: dict, configuration: dict | None=None) -> str:
    agg=report.get("aggregate",{}); lines=["# RAG evaluation report","","## Executive summary",f"Scored {report.get('sample_count',0)} cases in `{report.get('evaluation_mode','unknown')}` mode. Metrics below reflect only this report.","",f"- Configuration: `{json.dumps(configuration or {},sort_keys=True)}`","","## Measured metrics","","| Metric | Value |","|---|---:|"]
    lines += [f"| {key} | {value if value is not None else 'Unavailable'} |" for key,value in agg.items()]
    lines += ["","## Category results","","| Category | Cases | Precision@5 | Recall@5 |","|---|---:|---:|---:|"]
    for name,row in report.get("by_category",{}).items(): lines.append(f"| {name} | {row['count']} | {row['precision_at_5']:.3f} | {row['recall_at_5'] if row['recall_at_5'] is not None else 'Unavailable'} |")
    failures=[row for row in report.get("per_example",[]) if row.get("error") or row.get("answer_f1") == 0]
    lines += ["","## Cases to review",""]
    lines += [f"- `{r['id']}` ({r['category']}): {r.get('error') or 'answer overlap score is zero'}" for r in failures] or ["No scored cases were flagged by the configured deterministic checks."]
    lines += ["","## Recommendations","" ]
    recommendations=[]
    if isinstance(agg.get("recall_at_k@5"), (int,float)) and agg["recall_at_k@5"] < 0.7: recommendations.append("Measured Recall@5 is below 0.70; review missed gold chunks and query coverage before changing generation.")
    if isinstance(agg.get("precision_at_k@5"), (int,float)) and agg["precision_at_k@5"] < 0.7: recommendations.append("Measured Precision@5 is below 0.70; inspect distractor results and chunk ranking.")
    if isinstance(agg.get("unsupported_claim_rate"), (int,float)) and agg["unsupported_claim_rate"] > 0.2: recommendations.append("The deterministic unsupported-claim proxy exceeds 0.20; inspect those answers with retrieved context and an enabled judge.")
    lines += [f"- {item}" for item in recommendations] or ["No threshold-based recommendation was triggered by the measured metrics."]
    lines += ["","## Limitations","","- LLM judge scores are unavailable unless explicitly enabled and configured.","- Token F1 is lexical overlap, not semantic similarity or verified correctness.","- Groundedness without an enabled judge is a deterministic lexical proxy and should not be read as factual verification.","- Synthetic corpus results do not measure the quality of a user's private corpus.",""]
    return "\n".join(lines)

def export_report(report: dict, path: str | Path) -> None:
    target=Path(path)
    if target.suffix.casefold()==".md": target.write_text(markdown(report),encoding="utf-8")
    elif target.suffix.casefold()==".csv":
        import csv
        with target.open("w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=["id","category","groundedness","answer_correctness","total_latency_ms","error"]); writer.writeheader()
            for row in report.get("per_example",[]): writer.writerow({k:row.get(k) for k in writer.fieldnames})
    else: target.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
