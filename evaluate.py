"""真实模型测试：记录回答、工具轨迹、耗时和可自动核验的条件。"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from agent import run_agent
from config import ROOT, MODELS, DEFAULT_MODEL
from document_tools import DocumentTools


def has_result(trace, tool, predicate):
    return any(row["tool"] == tool and predicate(row["result"]) for row in trace)


CASES = [
    ("PDF文档检索", "library.pdf",
     "请调用检索工具，查找借期（loan period）并回答天数及页码。",
     lambda t, a, o: has_result(t, "search", lambda r: any(
         "30 days" in x["text"] and x["section"] == 2 for x in r.get("matches", [])))
     and "30" in a),
    ("中文文档问答", "notice.txt",
     "请检索借阅上限，回答每人最多可以借几本书。",
     lambda t, a, o: has_result(t, "search", lambda r: any(
         "6 本" in x["text"] for x in r.get("matches", []))) and "6" in a),
    ("CSV统计与文件导出", "sales.csv",
     "计算 amount 列的合计与均值，并导出统计结果CSV。",
     lambda t, a, o: has_result(t, "column_stats", lambda r: r.get("sum") == "400"
         and r.get("mean") == "100") and o is not None and o.is_file()),
    ("四则运算", None, "请用计算工具计算 (20+30)/2。",
     lambda t, a, o: has_result(t, "calculate", lambda r: r.get("result") == "25") and "25" in a),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=MODELS, default=DEFAULT_MODEL)
    parser.add_argument("--output", default="outputs/evaluation.json")
    args = parser.parse_args()
    results = []
    for name, file, task, check in CASES:
        print(f"测试：{name}", flush=True)
        try:
            answer, trace, output, seconds = run_agent(task, DocumentTools(
                ROOT / "examples" / file if file else None), args.model)
            passed = bool(check(trace, answer, output))
            record = {"case": name, "task": task, "answer": answer, "trace": trace,
                      "seconds": round(seconds, 3), "passed": passed}
        except Exception as exc:
            record = {"case": name, "task": task, "error": str(exc), "passed": False}
        results.append(record)
        print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"model": args.model, "date": datetime.now().isoformat(),
        "passed": sum(r["passed"] for r in results), "total": len(results), "cases": results},
        ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"记录已保存：{target}")


if __name__ == "__main__":
    main()
