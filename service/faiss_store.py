# -*- coding: utf-8 -*-
"""
FAISS 索引封装模块
提供向量检索功能
"""

import json
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any
import numpy as np
import faiss

from service.config import settings


class FAISSStore:
    """FAISS 向量存储封装"""

    def __init__(
        self,
        index_path: Path,
        meta_path: Optional[Path] = None,
        dimension: int = 768,
    ):
        """
        初始化 FAISS 存储

        Args:
            index_path: 索引文件路径
            meta_path: 元数据文件路径 (.json)
            dimension: 向量维度
        """
        self.index_path = Path(index_path)
        self.meta_path = Path(meta_path) if meta_path else None
        self.dimension = dimension

        self.index: Optional[faiss.Index] = None
        self.metadata: List[Dict] = []

        self._load()

    def _load(self):
        """加载索引和元数据（索引不存在时优雅降级）"""
        if not self.index_path.exists():
            print(f"[FAISSStore] 索引文件不存在（将在就绪后加载）: {self.index_path}")
            self.index = None
            self.metadata = []
            return

        # 加载索引
        self.index = faiss.read_index(str(self.index_path))

        # 加载元数据（兼容 JSON 数组和 JSON Lines 格式）
        if self.meta_path and self.meta_path.exists():
            with open(self.meta_path, "r", encoding="utf-8") as f:
                first_char = f.read(1)
                f.seek(0)
                if first_char == "[":
                    # JSON 数组格式
                    self.metadata = json.load(f)
                else:
                    # JSON Lines 格式（每行一个 JSON 对象）
                    self.metadata = []
                    for line in f:
                        line = line.strip()
                        if line:
                            self.metadata.append(json.loads(line))
        else:
            self.metadata = []

        print(f"[FAISSStore] 加载索引: {self.index_path.name}, " f"记录数: {self.index.ntotal}, " f"元数据: {len(self.metadata)} 条")

    def search(
        self,
        query_vector: np.ndarray,
        top_k: int = 10,
    ) -> Tuple[np.ndarray, List[Dict]]:
        """
        检索最相似的向量

        Args:
            query_vector: 查询向量 (1, dimension) 或 (dimension,)
            top_k: 返回前 k 个结果

        Returns:
            (distances, results)
            - distances: 相似度分数数组
            - results: 元数据列表
        """
        if self.index is None:
            raise RuntimeError("索引未加载")

        # 确保向量格式正确
        if query_vector.ndim == 1:
            query_vector = query_vector.reshape(1, -1)

        # 限制 top_k 不超过索引大小
        actual_k = min(top_k, self.index.ntotal)

        # 搜索
        distances, indices = self.index.search(query_vector.astype("float32"), actual_k)

        # 整理结果
        results = []
        for i, idx in enumerate(indices[0]):
            if idx >= 0 and idx < len(self.metadata):
                result = self.metadata[idx].copy()
                result["_distance"] = float(distances[0][i])
                result["_rank"] = i + 1
                results.append(result)

        return distances, results

    def search_by_text(
        self,
        text: str,
        embedding_model,
        top_k: int = 10,
    ) -> Tuple[np.ndarray, List[Dict]]:
        """
        通过文本检索

        Args:
            text: 查询文本
            embedding_model: Embedding 模型
            top_k: 返回前 k 个结果

        Returns:
            (distances, results)
        """
        # 文本转向量
        query_vector = embedding_model.encode_single(text)
        return self.search(query_vector, top_k)

    @property
    def size(self) -> int:
        """返回索引中的记录数"""
        return self.index.ntotal if self.index else 0

    def is_loaded(self) -> bool:
        """检查索引是否已加载"""
        return self.index is not None


class LawIndexStore(FAISSStore):
    """法律条款索引存储"""

    def __init__(self):
        meta_path = settings.LAW_INDEX_PATH.parent / "law_meta.json"
        super().__init__(
            index_path=settings.LAW_INDEX_PATH,
            meta_path=meta_path if meta_path.exists() else None,
            dimension=768,
        )

    def format_source(self, result: Dict) -> Dict:
        """格式化法律来源信息"""
        return {
            "type": "law",
            "title": result.get("title", ""),
            "chapter": result.get("chapter", ""),
            "article": result.get("article", ""),
            "content": result.get("content", "")[:500],  # 截断显示
            "source": result.get("source", ""),
        }


class CaseIndexStore(FAISSStore):
    """案例索引存储"""

    def __init__(self):
        meta_path = settings.CASE_INDEX_PATH.parent / "case_meta.json"
        super().__init__(
            index_path=settings.CASE_INDEX_PATH,
            meta_path=meta_path if meta_path.exists() else None,
            dimension=768,
        )

    def format_source(self, result: Dict) -> Dict:
        """格式化案例来源信息"""
        return {
            "type": "case",
            "fact": result.get("fact", "")[:300],
            "accusation": result.get("accusation", ""),
            "result": result.get("result", ""),
            "articles": result.get("articles", []),
            "prison_term": result.get("prison_term", ""),
        }

    def format_related_case(self, result: Dict) -> Dict:
        """格式化相似案例信息"""
        return {
            "case_id": f"CAIL-{hash(result.get('fact', '')) % 1000000}",
            "similarity": round(result.get("_distance", 0), 3),
            "fact": result.get("fact", "")[:200],
            "accusation": result.get("accusation", ""),
            "result": result.get("result", ""),
        }


# 全局索引实例（延迟加载）
_law_store: Optional[LawIndexStore] = None
_case_store: Optional[CaseIndexStore] = None


def get_law_store() -> LawIndexStore:
    """获取法律索引存储（单例）"""
    global _law_store
    if _law_store is None:
        _law_store = LawIndexStore()
    return _law_store


def get_case_store() -> CaseIndexStore:
    """获取案例索引存储（单例）"""
    global _case_store
    if _case_store is None:
        _case_store = CaseIndexStore()
    return _case_store
