"""文档读取及确定性工具。只处理本次上传的文件。"""
import ast
import csv
import re
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

from config import MAX_FILE_BYTES, MAX_PAGES


def words(text):
    text = text.casefold()
    terms = re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]+", text)
    result = set()
    for term in terms:
        if re.fullmatch(r"[\u4e00-\u9fff]+", term):
            result.update(term)
            result.update(term[i:i+2] for i in range(len(term)-1))
        else:
            result.add(term)
    return result


def calculate(expression):
    """划定四则运算范围，不执行模型生成的 Python 代码。"""
    if not isinstance(expression, str) or len(expression) > 160:
        raise ValueError("表达式过长或类型错误")
    tree = ast.parse(expression, mode="eval")
    if len(list(ast.walk(tree))) > 60:
        raise ValueError("表达式过于复杂")

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = Decimal(str(node.value))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand)
            if isinstance(node.op, ast.USub):
                value = -value
        elif isinstance(node, ast.BinOp):
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                value = a + b
            elif isinstance(node.op, ast.Sub):
                value = a - b
            elif isinstance(node.op, ast.Mult):
                value = a * b
            elif isinstance(node.op, ast.Div):
                value = a / b
            else:
                raise ValueError("仅支持加减乘除")
        else:
            raise ValueError("表达式含不支持的语法")
        if not value.is_finite() or abs(value) > Decimal("1e18"):
            raise ValueError("数字超出计算范围")
        return value
    return {"expression": expression, "result": str(visit(tree.body))}


class DocumentTools:
    def __init__(self, path=None):
        self.pages = []
        self.rows = []
        self.columns = []
        self.summaries = {}
        self.file = None
        self.output_file = None
        if path:
            self._load(Path(path))

    def _load(self, path):
        if not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("文件不存在或超过 10 MB")
        self.file = path.name
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            from pypdf import PdfReader
            pdf = PdfReader(path)
            if pdf.is_encrypted:
                raise ValueError("暂不支持加密 PDF")
            if len(pdf.pages) > MAX_PAGES:
                raise ValueError("PDF 页数超过限制")
            self.pages = [(page.extract_text() or "").strip()[:20000] for page in pdf.pages]
            if not any(self.pages):
                raise ValueError("未提取到文字；暂不支持扫描版 PDF")
        elif suffix in (".txt", ".md"):
            content = path.read_text(encoding="utf-8-sig")
            if not content.strip():
                raise ValueError("文本为空")
            self.pages = [content[i:i+2500] for i in range(0, len(content), 2500)]
        elif suffix == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                self.columns = reader.fieldnames or []
                if not self.columns or len(set(self.columns)) != len(self.columns):
                    raise ValueError("CSV 缺少唯一列名")
                for row in reader:
                    if len(self.rows) >= 2000:
                        raise ValueError("CSV 超过 2000 行")
                    if None in row or any(v is None for v in row.values()):
                        raise ValueError("CSV 行列不齐")
                    self.rows.append(row)
            self.pages = ["\n".join(" | ".join(f"{key}={value}" for key, value in row.items())
                            for row in self.rows[i:i+20]) for i in range(0, len(self.rows), 20)]
        else:
            raise ValueError("支持 PDF、TXT、MD、CSV")

    def inspect(self):
        return {"file": self.file, "sections": len(self.pages),
                "columns": self.columns, "rows": len(self.rows),
                "preview": self.pages[0][:1000] if self.pages else ""}

    def read_section(self, section):
        if type(section) is not int or not 1 <= section <= len(self.pages):
            raise ValueError("节号不存在，先调用 inspect")
        return {"section": section, "text": self.pages[section-1][:2500]}

    def search(self, query):
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise ValueError("请输入有效检索词")
        q = words(query)
        matches = []
        for idx, page in enumerate(self.pages, 1):
            for offset in range(0, len(page), 700):
                chunk = page[max(offset-80, 0):offset+700]
                score = len(q & words(chunk)) + 5 * (query.casefold() in chunk.casefold())
                if score:
                    matches.append((score, idx, chunk))
        matches.sort(key=lambda x: -x[0])
        return {"query": query, "matches": [{"section": idx, "text": chunk}
                                             for _, idx, chunk in matches[:3]]}

    def column_stats(self, column):
        if column not in self.columns:
            raise ValueError("列名不存在，先调用 inspect")
        if not self.rows:
            raise ValueError("CSV 没有数据")
        try:
            values = [Decimal(row[column].strip()) for row in self.rows]
        except (InvalidOperation, AttributeError):
            raise ValueError("该列包含空值或非数值")
        if any(not v.is_finite() or abs(v) > Decimal("1e18") for v in values):
            raise ValueError("非有限数值或超出范围")
        total = sum(values, Decimal(0))
        result = {"column": column, "count": len(values), "sum": str(total),
                  "mean": str(total / len(values)), "min": str(min(values)),
                  "max": str(max(values))}
        self.summaries[column] = result
        return result

    def export_stats(self):
        if not self.summaries:
            raise ValueError("没有可导出的统计结果，先调用 column_stats")
        directory = Path(tempfile.mkdtemp(prefix="document_agent_"))
        self.output_file = directory / "summary.csv"
        with self.output_file.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["column", "count", "sum", "mean", "min", "max"])
            writer.writeheader()
            for row in self.summaries.values():
                # 避免表格软件将上传的列名解释成公式。
                safe = dict(row)
                if safe["column"].lstrip().startswith(("=", "+", "-", "@")):
                    safe["column"] = "'" + safe["column"]
                writer.writerow(safe)
        return {"exported": self.output_file.name, "columns": list(self.summaries)}

    def execute(self, action, args):
        if not isinstance(args, dict):
            raise ValueError("args 必须是对象")
        registry = {"inspect": (self.inspect, set()),
                    "read_section": (self.read_section, {"section"}),
                    "search": (self.search, {"query"}),
                    "column_stats": (self.column_stats, {"column"}),
                    "calculate": (calculate, {"expression"}),
                    "export_stats": (self.export_stats, set())}
        if action not in registry:
            raise ValueError("未知工具")
        fn, expected = registry[action]
        if set(args) != expected:
            raise ValueError(f"参数应为 {sorted(expected)}")
        return fn(**args)
