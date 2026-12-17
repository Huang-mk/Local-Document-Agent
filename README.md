# 作业四｜本地文档处理智能体

使用 Qwen2.5 或 Llama 通过 Ollama 本地部署，完成一个面向文档的工具调用智能体。与普通聊天系统不同，模型需要自己选择下一步工具，程序执行后返回结果，模型再决定继续执行还是结束任务。整个过程不使用云端模型 API。

## 一、功能与运行流程

- 支持文本型 PDF、TXT、Markdown 和 CSV 文件。
- 文档检索、按页或分块读取，回答时可参考对应节号。
- 数值列统计（数量、合计、均值、最大值、最小值），以及四则运算。
- 多工具协作：将实际统计结果导出 CSV，界面展示工具调用参数、结果和总耗时。

```mermaid
flowchart TD
    A[任务及文档] --> B[本地语言模型]
    B --> C{下一步决策}
    C -->|选择工具| D[工具注册与参数检查]
    D --> E[检索 / 统计 / 计算 / 导出]
    E --> F[工具结果]
    F --> B
    C -->|final 或达到上限| G[回答与执行记录]
```

模型输出 JSON 形式的动作，Python 负责执行白名单内的工具并将结果返回给模型，最多循环 8 次。这里没有按用户问题的固定关键词选择工具；工具选择由模型完成。计算工具不使用 eval，不执行模型生成的代码。

## 二、本地安装

推荐 Python 3.11，先安装并启动 [Ollama](https://ollama.com/download)。默认使用 Qwen2.5-7B 量化模型，内存较小的电脑可选 3B 或已经下载过的 1.5B；小模型的任务规划能力可能有所下降。

| 模型 | 大致下载体积 | 用法 |
| --- | ---: | --- |
| qwen2.5:7b | 4.7 GB | 推荐 |
| qwen2.5:3b | 1.9 GB | 内存紧张时使用 |
| qwen2.5:1.5b | 986 MB | 快速功能验证 |
| llama3.1:8b | 约 4.9 GB | 可选模型 |

模型大小不是实际 RAM 占用；Ollama 会根据设备选择推理后端，可通过 `ollama ps` 查看正在运行的模型和计算设备。

```bash
ollama pull qwen2.5:7b
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Windows PowerShell 激活虚拟环境的命令是 `.\.venv\Scripts\Activate.ps1`。如果改用 3B 模型，先运行 `ollama pull qwen2.5:3b`，再在界面选择对应模型；同理可选此前下载的 1.5B。

打开终端显示的本地网址（通常为 7860 端口）。选择内置示例或上传自己的文件，输入任务并点击执行。可以展开工具执行记录，查看模型每一步的动作和实际执行结果。导出成功时可直接下载 CSV。

## 三、示例与验证

内置文件均为虚构示例，不包含外部或真实个人数据。

| 示例 | 任务 | 可核验的参考结果 |
| --- | --- | --- |
| library.pdf | 查询标准借期并注明页码 | 30 天，第 2 页 |
| notice.txt | 查询每人借书上限 | 6 本 |
| sales.csv | 计算 amount 列合计、均值并导出 CSV | 合计 400，均值 100，有导出文件 |
| 不上传文件 | 用计算工具求 (20+30)/2 | 25 |

运行真实模型测试（需先启动 Ollama 并下载对应权重）：

```bash
python evaluate.py --model qwen2.5:7b
```

脚本记录实际模型回答、工具执行结果、耗时以及可自动检查的条件，输出至 `outputs/evaluation.json`。自动检查不能代替对自然语言答案的人工核验。

工具函数和调度逻辑的独立测试：

```bash
python -m unittest -v test_agent
```

**开发验证记录：** 在开发环境中运行了 6 项自动化测试，全部通过。覆盖 PDF、中文文本检索、CSV 统计导出、错误参数恢复、计算限制和最大调用次数。调度测试使用固定的模型返回值替身，不能作为真实大模型成功率。实际 Ollama 推理结果需在本机运行上述测试脚本后补充。

## 四、文件说明

| 文件 | 作用 |
| --- | --- |
| app.py | Gradio 界面 |
| agent.py | 模型决策、工具调用与反馈循环 |
| document_tools.py | 文档读取、检索、计算和导出工具 |
| config.py | 模型列表、本地地址和调用上限 |
| evaluate.py | 真实模型任务测试 |
| test_agent.py | 独立的工具及调度测试 |
| examples/ | 测试用 PDF、TXT 和 CSV |
| requirements.txt | Python 依赖 |

## 五、不足

目前采用轻量关键词检索，未使用向量数据库；PDF 需要可复制的文字，暂不支持扫描版 OCR。文件大小和页数有限制，较长文档可能需要分批处理。小模型可能误选工具或产生不准确回答，因此保留工具记录供核对。模型权重由 Ollama 单独管理，不上传至 GitHub。

参考资料：[Qwen2.5](https://ollama.com/library/qwen2.5)、[Ollama API](https://docs.ollama.com/api/chat)、[Gradio](https://www.gradio.app/)、[pypdf](https://pypdf.readthedocs.io/)。
