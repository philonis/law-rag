# -*- coding: utf-8 -*-
"""
RAG 核心逻辑模块
处理检索和生成
"""

import uuid
import time
from typing import List, Dict, Optional, Any
from collections import defaultdict

import httpx
from sentence_transformers import SentenceTransformer

from service.config import settings
from service.faiss_store import get_law_store, get_case_store


class EmbeddingService:
    """Embedding 服务（延迟加载）"""

    _instance: Optional["EmbeddingService"] = None
    _model: Optional[SentenceTransformer] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def load_model(self):
        """加载模型（懒加载）"""
        if self._model is None:
            print(f"[EmbeddingService] 加载模型: {settings.EMBEDDING_MODEL}")
            self._model = SentenceTransformer(settings.EMBEDDING_MODEL, device="cpu")
            print(f"[EmbeddingService] 模型加载完成，维度: {self._model.get_sentence_embedding_dimension()}")

    def encode(self, texts: List[str]) -> Any:
        """编码文本"""
        if self._model is None:
            self.load_model()
        return self._model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)

    def encode_single(self, text: str) -> Any:
        """编码单个文本"""
        if self._model is None:
            self.load_model()
        return self._model.encode(text, convert_to_numpy=True, normalize_embeddings=True)


class LLMService:
    """LLM 调用服务"""

    def __init__(self):
        self.api_base = settings.LLM_API_BASE
        self.api_key = settings.LLM_API_KEY
        self.model = settings.LLM_MODEL

        # 检查 API Key 是否配置
        if not self.api_key or self.api_key == "sk-empty":
            print("[LLMService] WARNING: LLM_API_KEY not configured, using mock responses")

    async def generate(
        self,
        prompt: str,
        temperature: float = None,
        max_tokens: int = None,
    ) -> str:
        """
        调用 LLM 生成回答（失败时返回 Mock 响应）

        Args:
            prompt: 提示词
            temperature: 温度参数
            max_tokens: 最大 token 数

        Returns:
            生成的文本
        """
        temperature = temperature or settings.LLM_TEMPERATURE
        max_tokens = max_tokens or settings.LLM_MAX_TOKENS

        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }

        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
        }
        if temperature != 0:
            payload["temperature"] = temperature

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    f"{self.api_base}/v1/messages",
                    headers=headers,
                    json=payload,
                )
                response.raise_for_status()
                result = response.json()
                content = result.get("content", [])
                answer = ""
                if isinstance(content, list):
                    for item in content:
                        if isinstance(item, dict) and item.get("type") == "text":
                            answer = item.get("text") or ""
                            break
                if not answer:
                    stop_reason = result.get("stop_reason", "")
                    if stop_reason:
                        answer = f"[AI停止原因: {stop_reason}]"
                return answer

        except httpx.HTTPStatusError as e:
            print(f"[LLMService] HTTP error {e.response.status_code}: {e.response.text[:200]}")
            return self._mock_response(prompt)
        except Exception as e:
            print(f"[LLMService] Error: {e}")
            return self._mock_response(prompt)

    def _mock_response(self, prompt: str) -> str:
        """Mock LLM 响应（当 API 不可用时）"""
        # 从 prompt 中提取用户问题
        question = ""
        if "【用户问题】" in prompt:
            parts = prompt.split("【用户问题】")
            if len(parts) > 1:
                question = parts[1].split("【")[0].strip()[:100]

        # 通用法律问答 Mock 响应
        mock_answers = [
            f"根据您描述的情况，这涉及《中华人民共和国刑法》的相关规定。\n\n"
            f"法律定性：可能构成盗窃罪或诈骗罪，需要根据具体事实判断。\n\n"
            f"量刑分析：依据《刑法》第264条，盗窃公私财物，数额较大的，处三年以下有期徒刑、拘役或者管制，并处或者单处罚金。\n\n"
            f"建议：保留相关证据，及时报警或咨询律师。\n\n"
            f"（注：此为 Mock 响应，实际情况请咨询专业律师）",

            f"针对您的问题，分析如下：\n\n"
            f"1. 法律关系分析：根据《中华人民共和国民法典》相关规定，需要确定当事人之间的权利义务关系。\n\n"
            f"2. 责任认定：需结合具体事实证据，判断各方过错程度。\n\n"
            f"3. 救济途径：可通过协商、调解、诉讼等方式维护合法权益。\n\n"
            f"（注：此为 Mock 响应，实际情况请咨询专业律师）",

            f"根据您提供的信息，初步分析如下：\n\n"
            f"法律依据：《中华人民共和国刑法》、《中华人民共和国民法典》相关规定。\n\n"
            f"风险提示：涉及刑事责任可能判处有期徒刑三年以下，符合缓刑条件。\n\n"
            f"操作建议：\n"
            f"1. 妥善保管相关证据\n"
            f"2. 及时寻求专业律师帮助\n"
            f"3. 如已被采取强制措施，保持沉默并要求律师在场\n\n"
            f"（注：此为 Mock 响应，实际情况请咨询专业律师）",
        ]

        import hashlib
        idx = int(hashlib.md5(prompt[:50].encode()).hexdigest(), 16) % len(mock_answers)
        return mock_answers[idx]

    async def is_available(self) -> bool:
        """检查 LLM API 是否可用"""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self.api_base}/v1/messages",
                    headers={
                        "Content-Type": "application/json",
                        "x-api-key": self.api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": self.model,
                        "messages": [{"role": "user", "content": "hi"}],
                        "max_tokens": 5,
                    },
                )
                return response.status_code == 200
        except Exception:
            return False


class RAGEngine:
    """RAG 引擎"""

    def __init__(self):
        self.embedding_service = EmbeddingService()
        self.llm_service = LLMService()

        # 延迟加载的索引
        self._law_store = None
        self._case_store = None

    @property
    def law_store(self):
        if self._law_store is None:
            self._law_store = get_law_store()
        return self._law_store

    @property
    def case_store(self):
        if self._case_store is None:
            self._case_store = get_case_store()
        return self._case_store

    def retrieve_laws(self, query: str, top_k: int = None) -> List[Dict]:
        """
        检索相关法律条款

        Args:
            query: 查询文本
            top_k: 返回数量

        Returns:
            法律条款列表
        """
        top_k = top_k or settings.LAW_TOP_K

        # 检索
        _, results = self.law_store.search_by_text(
            query, self.embedding_service, top_k=top_k
        )

        # 格式化
        return [self.law_store.format_source(r) for r in results]

    def retrieve_cases(self, query: str, top_k: int = None) -> List[Dict]:
        """
        检索相关案例

        Args:
            query: 查询文本
            top_k: 返回数量

        Returns:
            案例列表
        """
        if not self.case_store.is_loaded():
            return []

        top_k = top_k or settings.CASE_TOP_K

        # 检索
        _, results = self.case_store.search_by_text(
            query, self.embedding_service, top_k=top_k
        )

        return results

    def format_law_chunks(self, laws: List[Dict]) -> str:
        """格式化法律条款为文本"""
        if not laws:
            return "未找到相关法律条款"

        chunks = []
        for i, law in enumerate(laws, 1):
            chunk = f"""【{law.get('title', '未知法律')} {law.get('article', '')}】
{law.get('content', '')}"""
            chunks.append(chunk)

        return "\n\n".join(chunks)

    def format_case_chunks(self, cases: List[Dict]) -> str:
        """格式化案例为文本"""
        if not cases:
            return "未找到相关案例"

        chunks = []
        for i, case in enumerate(cases, 1):
            chunk = f"""【案例 {i}】{case.get('accusation', '未知罪名')}
案情: {case.get('fact', '')[:200]}...
判决: {case.get('result', '未知结果')}"""
            chunks.append(chunk)

        return "\n\n".join(chunks)

    def build_prompt(self, question: str, user_type: str = "public") -> str:
        """
        构建 Prompt

        Args:
            question: 用户问题
            user_type: 用户类型 (public/lawyer)

        Returns:
            完整的 prompt
        """
        # 检索相关法律和案例
        laws = self.retrieve_laws(question)
        cases = self.retrieve_cases(question)

        # 格式化
        law_chunks = self.format_law_chunks(laws)
        case_chunks = self.format_case_chunks(cases)

        # 选择 prompt 模板
        if user_type == "lawyer":
            template = settings.PROMPT_LAWYER
        else:
            template = settings.PROMPT_PUBLIC

        # 填充模板
        prompt = template.format(
            law_chunks=law_chunks,
            case_chunks=case_chunks,
            question=question,
        )

        return prompt

    def search(self, query: str, user_type: str = "lawyer") -> Dict[str, Any]:
        """执行检索并返回结构化上下文。"""
        laws = self.retrieve_laws(query)
        cases = self.retrieve_cases(query)
        return {
            "laws": laws,
            "cases": cases,
            "law_chunks": self.format_law_chunks(laws),
            "case_chunks": self.format_case_chunks(cases),
            "user_type": user_type,
        }

    async def answer(
        self,
        question: str,
        user_type: str = "public",
        conversation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        回答问题

        Args:
            question: 用户问题
            user_type: 用户类型
            conversation_id: 会话 ID

        Returns:
            回答结果
        """
        start_time = time.time()

        # 生成会话 ID
        if not conversation_id:
            conversation_id = str(uuid.uuid4())

        # 构建 prompt 并调用 LLM
        prompt = self.build_prompt(question, user_type)
        answer = await self.llm_service.generate(prompt)

        # 检索来源
        laws = self.retrieve_laws(question)
        cases = self.retrieve_cases(question)

        # 计算耗时
        elapsed = time.time() - start_time

        return {
            "answer": answer,
            "sources": laws + [self.case_store.format_source(c) for c in cases[:3]] if self.case_store.is_loaded() else laws,
            "related_cases": [self.case_store.format_related_case(c) for c in cases] if self.case_store.is_loaded() else [],
            "conversation_id": conversation_id,
            "elapsed_seconds": round(elapsed, 2),
        }


# 全局 RAG 引擎实例
rag_engine = RAGEngine()
