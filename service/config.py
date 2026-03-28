# -*- coding: utf-8 -*-
"""
配置模块
集中管理所有配置项
支持从 config.json 加载（优先于环境变量）
"""

import json
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent

# 尝试从 config.json 加载配置
_config_data = {}
config_file = PROJECT_ROOT / "config.json"
if config_file.exists():
    with open(config_file, "r", encoding="utf-8") as f:
        _config_data = json.load(f)


def _get_json_value(key: str, default: str) -> str:
    """从 config.json 获取嵌套配置，支持 llm.*, embedding.*, server.*, data.*"""
    parts = key.split("_", 1)
    if len(parts) == 2:
        section, subkey = parts
        section_map = {
            "LLM": "llm",
            "EMBEDDING": "embedding",
            "SERVER": "server",
            "DATA": "data",
        }
        section_key = section_map.get(section)
        if section_key and section_key in _config_data:
            val = _config_data[section_key].get(subkey.lower())
            if val is not None:
                val_str = str(val)
                # 支持 ENV:VAR_NAME 格式，从环境变量读取
                if val_str.startswith("ENV:"):
                    env_var = val_str[4:]
                    return os.environ.get(env_var, default)
                return val_str
    return default


class Settings(BaseSettings):
    """应用配置"""

    # 项目根目录
    PROJECT_ROOT: Path = PROJECT_ROOT

    # LLM 配置（支持 config.json）
    LLM_API_BASE: str = os.getenv(
        "LLM_API_BASE",
        _get_json_value("LLM_API_BASE", "http://localhost:3000/v1")
    )
    LLM_API_KEY: str = os.getenv(
        "LLM_API_KEY",
        _get_json_value("LLM_API_KEY", "sk-empty")
    )
    # MiniMax API Key（从 .env 读取，config.json 用 ENV:MINIMAX_API_KEY 引用）
    MINIMAX_API_KEY: str = ""
    LLM_MODEL: str = os.getenv(
        "LLM_MODEL",
        _get_json_value("LLM_MODEL", "gpt-3.5-turbo")
    )
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 2000

    # Embedding 配置（支持 config.json）
    EMBEDDING_MODEL: str = os.getenv(
        "EMBEDDING_MODEL",
        _get_json_value("EMBEDDING_MODEL", "shibing624/text2vec-base-chinese")
    )
    EMBEDDING_BATCH_SIZE: int = 32

    # FAISS 索引路径
    LAW_INDEX_PATH: Path = PROJECT_ROOT / "data/indexes/law.index"
    CASE_INDEX_PATH: Path = PROJECT_ROOT / "data/indexes/case.index"

    # 法律数据路径
    LAW_DATA_PATH: Path = PROJECT_ROOT / "data/laws"

    # 检索配置
    LAW_TOP_K: int = 5  # 检索法律条款数
    CASE_TOP_K: int = 5  # 检索案例数

    # Prompt 配置
    PROMPT_PUBLIC: str = """你是一个用通俗语言解释法律的专业助手。

【参考法条】
{law_chunks}

【相关案例】
{case_chunks}

【用户问题】
{question}

请用简单易懂的语言回答，要求：
1. 不用专业术语，或解释清楚所有法律名词
2. 用"你可以..."、"你应该..."等直接指导
3. 告诉用户具体该怎么做，步骤清晰
4. 涉及法条时，说明"根据法律规定..."让用户知道有依据
5. 适当提示保留证据、时效等重要事项

回答："""

    PROMPT_LAWYER: str = """你是一个专业的中国法律助手，具有深厚的法律功底和丰富的实务经验。

【参考法条】
{law_chunks}

【相关案例】
{case_chunks}

【用户问题】
{question}

请作为专业律师回答问题，要求：
1. 回答严谨专业，使用法律术语
2. 引用具体法条编号和条款内容，说明法律依据
3. 分析法律关系，指出各方权利义务
4. 结合案例说明司法实践中的常见处理方式
5. 如有多种救济途径，分别说明
6. 适当提示诉讼风险和注意事项

回答："""

    # 服务配置（支持 config.json）
    HOST: str = os.getenv(
        "HOST",
        _get_json_value("HOST", "0.0.0.0")
    )
    PORT: int = int(os.getenv(
        "PORT",
        _get_json_value("PORT", "8000")
    ))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# 全局配置实例
settings = Settings()
