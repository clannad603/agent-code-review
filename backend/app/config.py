from functools import lru_cache
import os
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class Settings(BaseModel):
    # 兼容 OpenAI API 协议的 LLM 配置（DeepSeek / OpenAI / 通义千问等均可）
    # 变量名沿用 openai_ 前缀是因为 langchain_openai.ChatOpenAI 的参数名约束
    openai_api_key: Optional[str] = None
    openai_base_url: str = "https://api.deepseek.com"
    model_name: str = "deepseek-chat"
    llm_timeout_seconds: float = 30.0
    # 每次传给 LLM 的 diff 最大字符数，调小可加快响应
    llm_diff_max_chars: int = 4000
    cors_origin: str = "http://localhost:3000"
    github_token: Optional[str] = None
    github_mirror: str = ""

    @property
    def llm_enabled(self) -> bool:
        key = (self.openai_api_key or "").strip()
        return bool(key and key != "sk-your-key-here")


@lru_cache
def get_settings() -> Settings:
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com"),
        model_name=os.getenv("MODEL_NAME", "deepseek-chat"),
        llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "30")),
        llm_diff_max_chars=int(os.getenv("LLM_DIFF_MAX_CHARS", "4000")),
        cors_origin=os.getenv("CORS_ORIGIN", "http://localhost:3000"),
        github_token=os.getenv("GITHUB_TOKEN"),
        github_mirror=os.getenv("GITHUB_MIRROR", ""),
    )
