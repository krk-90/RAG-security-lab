from __future__ import annotations
import argparse, json
from pathlib import Path
from .runner import evaluate, load_dataset, load_predictions
from .report import compare, export_report

def _live_predictions(dataset):
    from RAG.retrival import search_hybrid_rows
    from RAG.generation import get_rag_chain, ask
    # CLI live runs require an explicit user-scoped Supabase client configuration.
    raise RuntimeError("Use the authenticated API for live evaluation; CLI live mode needs an explicit user access token.")

def main(argv=None):
    parser=argparse.ArgumentParser(description="RAG Security Lab evaluation runner")
    parser.add_argument("--dataset",default="evaluation/datasets/synthetic_v1.jsonl")
    parser.add_argument("--predictions",help="Score a saved JSONL prediction file (offline, no provider calls)")
    parser.add_argument("--compare", nargs=2, metavar=("LEFT_JSON", "RIGHT_JSON"), help="Compare two saved reports")
    parser.add_argument("--security-only", action="store_true", help="Score security-tagged cases only")
    parser.add_argument("--output",default="evaluation-report.json")
    args=parser.parse_args(argv)
    if args.compare:
        left=json.loads(Path(args.compare[0]).read_text(encoding="utf-8")); right=json.loads(Path(args.compare[1]).read_text(encoding="utf-8"))
        output={"comparison": compare(left,right)}
        Path(args.output).write_text(json.dumps(output,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        print(f"Compared reports -> {args.output}")
        return 0
    dataset=load_dataset(args.dataset)
    if args.security_only:
        dataset=[case for case in dataset if case.get("security_test")]
        if not dataset: parser.error("Dataset has no security cases")
    if not args.predictions: parser.error("--predictions is required for offline scoring; live evaluation is available through the authenticated API")
    report=evaluate(dataset,load_predictions(args.predictions))
    export_report(report,args.output)
    print(f"Scored {report['sample_count']} cases -> {args.output}")
    return 0

if __name__ == "__main__": raise SystemExit(main())
