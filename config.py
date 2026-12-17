from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS = ["qwen2.5:7b", "qwen2.5:3b", "qwen2.5:1.5b", "llama3.1:8b"]
DEFAULT_MODEL = MODELS[0]
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PAGES = 40
MAX_STEPS = 8
