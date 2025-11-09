from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

LM_STUDIO_ENDPOINT = os.getenv("LM_STUDIO_ENDPOINT", "http://localhost:8080/v1/chat/completions")
LM_MODEL_NAME = os.getenv("LM_MODEL_NAME", "local-test-model")
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
LLM_USE_MOCK = os.getenv("LLM_USE_MOCK", "true").lower() in ("1","true","yes")
