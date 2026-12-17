from config import ROOT, MODELS, DEFAULT_MODEL
from agent import run_agent
from document_tools import DocumentTools


def respond(file, sample, task, model):
    path = file or (str(ROOT / "examples" / sample) if sample != "不使用示例" else None)
    try:
        answer, trace, output, elapsed = run_agent(task, DocumentTools(path), model)
        return answer, trace, str(output) if output else None, f"{len(trace)} 次工具执行 · 总耗时 {elapsed:.2f} s"
    except Exception as exc:
        return f"运行失败：{exc}", [], None, "未完成"


def main():
    import gradio as gr
    with gr.Blocks(title="Local Document Agent") as demo:
        gr.Markdown("# 本地文档智能体\nQwen / Llama · Ollama 本地推理 · 文档检索、统计与导出")
        with gr.Row():
            with gr.Column(scale=1):
                model = gr.Dropdown(MODELS, value=DEFAULT_MODEL, label="本地模型")
                file = gr.File(file_types=[".pdf", ".txt", ".md", ".csv"], type="filepath", label="上传文档（可选）")
                sample = gr.Dropdown(["不使用示例", "sales.csv", "library.pdf", "notice.txt"],
                                     value="不使用示例", label="或选择内置示例")
                task = gr.Textbox(lines=4, label="任务", placeholder="计算 amount 列的合计和均值，并导出统计结果")
                run = gr.Button("执行任务", variant="primary")
                gr.Markdown("上传文件优先于内置示例。PDF 需包含可提取的文字；不支持扫描件。")
            with gr.Column(scale=2):
                answer = gr.Textbox(label="任务结果", lines=8, interactive=False)
                status = gr.Textbox(label="执行统计", interactive=False)
                with gr.Accordion("工具执行记录", open=True):
                    trace = gr.JSON(label="工具名、参数与返回值")
                output = gr.File(label="下载统计结果")
        run.click(respond, [file, sample, task, model], [answer, trace, output, status])
    demo.queue(default_concurrency_limit=1).launch(server_name="127.0.0.1", share=False)


if __name__ == "__main__":
    main()
