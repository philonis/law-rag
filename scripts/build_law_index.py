# -*- coding: utf-8 -*-
"""
构建法律条款 FAISS 索引

用法:
    python scripts/build_law_index.py

数据来源:
    ~/Library/Mobile Documents/com~apple~CloudDocs/Documents/law/data/*.md
"""

import os
import sys
import json
import glob
from pathlib import Path
from typing import List, Dict, Tuple
import numpy as np
import faiss

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.embed_utils import EmbeddingModel, chunk_text


# 配置
LAW_DATA_SOURCE = Path("/Users/philonis/projects/law/data")
LAW_INDEX_OUTPUT = Path(__file__).parent.parent / "data/indexes/law.index"
LAW_META_OUTPUT = Path(__file__).parent.parent / "data/indexes/law_meta.json"
CHUNK_SIZE = 500  # 每 chunk 约 500 字
OVERLAP = 50  # 前后重叠 50 字
EMBEDDING_BATCH_SIZE = 64
TOP_K = 10  # 检索返回 top-k 结果


def find_law_files() -> List[Path]:
    """查找所有法律 markdown 文件"""
    if not LAW_DATA_SOURCE.exists():
        print(f"[警告] 数据源目录不存在: {LAW_DATA_SOURCE}")
        print("[提示] 请确保 law 项目已同步到 iCloud")
        return []

    md_files = list(LAW_DATA_SOURCE.glob("**/*.md"))
    md_files = [f for f in md_files if f.is_file()]
    print(f"找到 {len(md_files)} 个法律文件")
    return md_files


def parse_law_file(file_path: Path) -> List[Dict]:
    """
    解析单个法律文件，提取条款

    Args:
        file_path: .md 文件路径

    Returns:
        条款列表
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 提取法律标题（第一个 # 开头的内容）
    import re

    lines = content.split("\n")
    title = ""
    for line in lines:
        match = re.match(r"^#\s+(.+)$", line.strip())
        if match:
            title = match.group(1).strip()
            break

    # 按条款分割（识别 "第X条" 模式）
    # 支持: 第1条、第十二条、第一百二十三条
    chinese_num_pattern = r"[一二三四五六七八九十百千零\d]+"

    # 分割条款
    chunks = []
    current_chunk = ""
    current_article = ""

    for line in content.split("\n"):
        # 检测条款标题
        article_match = re.match(rf"^(第({chinese_num_pattern})条)\s*(.*)$", line.strip())

        if article_match:
            # 保存上一个条款
            if current_chunk.strip():
                chunks.append(
                    {
                        "title": title,
                        "article": current_article,
                        "content": current_chunk.strip(),
                        "source": str(file_path),
                    }
                )

            current_article = article_match.group(1)
            current_chunk = line + "\n"
        else:
            current_chunk += line + "\n"

    # 保存最后一个条款
    if current_chunk.strip():
        chunks.append(
            {
                "title": title,
                "article": current_article,
                "content": current_chunk.strip(),
                "source": str(file_path),
            }
        )

    # 如果没有找到条款格式，按固定大小分割
    if not chunks:
        text_chunks = chunk_text(content, CHUNK_SIZE, OVERLAP)
        chunks = [
            {
                "title": title,
                "article": "",
                "content": tc,
                "source": str(file_path),
            }
            for tc in text_chunks
        ]

    return chunks


def build_law_index(
    law_files: List[Path],
    embedding_model: EmbeddingModel,
) -> Tuple[faiss.Index, List[Dict]]:
    """
    构建法律条款 FAISS 索引

    Args:
        law_files: 法律文件列表
        embedding_model: Embedding 模型

    Returns:
        (faiss_index, metadata_list)
    """
    all_chunks = []
    all_embeddings = []

    total_files = len(law_files)
    for idx, file_path in enumerate(law_files):
        if (idx + 1) % 50 == 0:
            print(f"  处理进度: {idx + 1}/{total_files} ({100*(idx+1)//total_files}%)")

        try:
            chunks = parse_law_file(file_path)
            if not chunks:
                continue

            # 批量 embedding
            texts = [c["content"] for c in chunks]
            embeddings = embedding_model.encode(texts, show_progress=False)

            all_chunks.extend(chunks)
            all_embeddings.append(embeddings)

        except Exception as e:
            print(f"  [错误] 处理文件失败 {file_path}: {e}")
            continue

    if not all_embeddings:
        raise ValueError("没有有效的法律数据")

    # 合并所有 embeddings
    all_embeddings = np.vstack(all_embeddings).astype("float32")

    print(f"\n总计: {len(all_chunks)} 个法律条款, 向量形状: {all_embeddings.shape}")

    # 创建 FAISS 索引 (IndexFlatIP = 内积 = 余弦相似度，归一化后)
    dimension = embedding_model.dimension
    index = faiss.IndexFlatIP(dimension)
    index.add(all_embeddings)

    print(f"索引构建完成，共 {index.ntotal} 条记录")

    return index, all_chunks


def main():
    print("=" * 60)
    print("法律条款索引构建")
    print("=" * 60)

    # 创建输出目录
    LAW_INDEX_OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    # 查找法律文件
    print(f"\n[1/4] 查找法律文件...")
    law_files = find_law_files()
    if not law_files:
        print("[错误] 未找到法律文件，退出")
        return

    # 初始化 Embedding 模型
    print(f"\n[2/4] 加载 Embedding 模型...")
    embedding_model = EmbeddingModel(batch_size=EMBEDDING_BATCH_SIZE)
    print(f"  模型: shibing624/text2vec-base-chinese")
    print(f"  向量维度: {embedding_model.dimension}")

    # 构建索引
    print(f"\n[3/4] 构建 FAISS 索引...")
    index, metadata = build_law_index(law_files, embedding_model)

    # 保存索引和元数据
    print(f"\n[4/4] 保存索引...")
    faiss.write_index(index, str(LAW_INDEX_OUTPUT))
    print(f"  索引: {LAW_INDEX_OUTPUT}")

    with open(LAW_META_OUTPUT, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    print(f"  元数据: {LAW_META_OUTPUT}")

    print("\n" + "=" * 60)
    print("完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()
