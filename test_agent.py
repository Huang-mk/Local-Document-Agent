import json
import unittest
from pathlib import Path

from agent import run_agent
from document_tools import DocumentTools, calculate
from config import ROOT, MAX_STEPS


def scripted(*actions):
    """替身仅测试调度循环，不代表真实模型输出。"""
    replies = iter(actions)
    def chat(model, messages):
        return json.dumps(next(replies), ensure_ascii=False)
    return chat


def call(action, **args):
    return {"action": action, "args": args, "answer": ""}


def final(answer):
    return {"action": "final", "args": {}, "answer": answer}


class AgentTest(unittest.TestCase):
    def test_pdf_retrieval(self):
        tools = DocumentTools(ROOT / "examples/library.pdf")
        found = tools.search("loan period")
        self.assertEqual(found["matches"][0]["section"], 2)
        self.assertIn("30 days", tools.read_section(2)["text"])

    def test_text_search(self):
        tools = DocumentTools(ROOT / "examples/notice.txt")
        self.assertIn("30 天", tools.search("借期")["matches"][0]["text"])

    def test_stats_and_export(self):
        tools = DocumentTools(ROOT / "examples/sales.csv")
        answer, trace, output, _ = run_agent("统计 amount 并导出", tools, chat_fn=scripted(
            call("inspect"), call("column_stats", column="amount"),
            call("export_stats"), final("总计400")))
        self.assertEqual(trace[1]["result"]["sum"], "400")
        self.assertEqual(trace[1]["result"]["mean"], "100")
        self.assertIn("amount,4,400,100,50,150", output.read_text(encoding="utf-8-sig"))
        self.assertEqual(answer, "总计400")

    def test_tool_error_recovery(self):
        tools = DocumentTools(ROOT / "examples/sales.csv")
        _, trace, _, _ = run_agent("统计", tools, chat_fn=scripted(
            call("column_stats", column="wrong"), call("inspect"),
            call("column_stats", column="quantity"), final("合计11")))
        self.assertIn("error", trace[0]["result"])
        self.assertEqual(trace[2]["result"]["sum"], "11")

    def test_calculator(self):
        self.assertEqual(calculate("(20+30)/2")["result"], "25")
        with self.assertRaises(ValueError):
            calculate("__import__('os')")
        with self.assertRaises(ValueError):
            calculate("2**100")

    def test_step_limit(self):
        tools = DocumentTools()
        answer, trace, _, _ = run_agent("测试", tools, chat_fn=scripted(
            *[call("inspect") for _ in range(MAX_STEPS)]))
        self.assertEqual(len(trace), MAX_STEPS)
        self.assertIn("尚未", answer)


if __name__ == "__main__":
    unittest.main(verbosity=2)
