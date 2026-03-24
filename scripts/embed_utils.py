# -*- coding: utf-8 -*-
"""
Embedding 工具模块
提供向量化和相似度计算功能
"""

from typing import List, Optional
import numpy as np
from sentence_transformers import SentenceTransformer


class EmbeddingModel:
    """Embedding 模型封装"""

    def __init__(
        self,
        model_name: str = "shibing624/text2vec-base-chinese",
        device: Optional[str] = None,
        batch_size: int = 32,
    ):
        """
        初始化 Embedding 模型

        Args:
            model_name: HuggingFace 模型名称
            device: 设备类型 ('cpu', 'cuda', 'mps')，None 为自动选择
            batch_size: 批处理大小
        """
        self.model_name = model_name
        self.batch_size = batch_size
        self.model = SentenceTransformer(model_name, device=device, local_files_only=True)
        self.embedding_dim = self.model.get_sentence_embedding_dimension()

    def encode(self, texts: List[str], show_progress: bool = False) -> np.ndarray:
        """
        将文本列表编码为向量

        Args:
            texts: 文本列表
            show_progress: 是否显示进度条

        Returns:
            numpy array, shape (n, embedding_dim)
        """
        embeddings = self.model.encode(
            texts,
            batch_size=self.batch_size,
            show_progress_bar=show_progress,
            convert_to_numpy=True,
            normalize_embeddings=True,  # L2 归一化，便于余弦相似度计算
        )
        return embeddings

    def encode_single(self, text: str) -> np.ndarray:
        """
        编码单个文本

        Args:
            text: 单个文本

        Returns:
            numpy array, shape (embedding_dim,)
        """
        embedding = self.model.encode(
            text,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return embedding

    @property
    def dimension(self) -> int:
        """返回向量维度"""
        return self.embedding_dim


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
    """
    将长文本分割为重叠的 chunk

    Args:
        text: 原始文本
        chunk_size: 每个 chunk 的字符数
        overlap: 前后 chunk 的重叠字符数

    Returns:
        chunk 列表
    """
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start = end - overlap

    return chunks


def parse_law_md(file_path: str) -> List[dict]:
    """
    解析法律 Markdown 文件，提取条款信息

    Args:
        file_path: .md 文件路径

    Returns:
        条款列表，每项包含 title, chapter, article_num, content
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 简单的条款解析（根据实际格式调整正则）
    import re

    # 匹配标题（通常 # 开头）
    title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)

    # 匹配条款（通常 第X条 格式）
    article_pattern = re.compile(r"^第[一二三四五六七八九十百千零\d]+条\s*(.+?)(?=^第|\Z)", re.MULTILINE | re.DOTALL)

    chunks = []
    law_title = title_match.group(1).strip() if title_match else ""

    for match in article_pattern.finditer(content):
        article_text = match.group(0).strip()
        if len(article_text) > 20:  # 过滤太短的
            chunks.append(
                {
                    "title": law_title,
                    "content": article_text,
                    "file_path": file_path,
                }
            )

    return chunks


if __name__ == "__main__":
    # 测试代码
    model = EmbeddingModel()
    print(f"模型加载成功，维度: {model.dimension}")

    test_texts = ["这是一个测试句子", "这是另一个测试句子"]
    embeddings = model.encode(test_texts)
    print(f"测试向量形状: {embeddings.shape}")

    # 计算相似度
    similarity = np.dot(embeddings[0], embeddings[1])
    print(f"相似度: {similarity:.4f}")
