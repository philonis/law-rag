#!/usr/bin/env python3
"""
合并 shard 文件为单一 case.index
使用 merge_from 逐步合并
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import faiss
import numpy as np

SHARDS_DIR = Path(__file__).parent.parent / "data/indexes/.shards"
CASE_INDEX_OUTPUT = Path(__file__).parent.parent / "data/indexes/case.index"
CASE_META_OUTPUT = Path(__file__).parent.parent / "data/indexes/case_meta.json"
DIMENSION = 768

def merge_shards():
    shard_files = sorted(SHARDS_DIR.glob("case.shard_*"))
    n_shards = len(shard_files)
    print(f"找到 {n_shards} 个 shard 文件")

    if not shard_files:
        print("没有 shard 文件，退出")
        return

    # 读取第一个 shard 作为基础索引
    print(f"读取 shard 0: {shard_files[0].name}")
    merged = faiss.read_index(str(shard_files[0]))
    print(f"  初始向量数: {merged.ntotal:,}")

    # 逐步合并其他 shard
    for i in range(1, n_shards):
        sf = shard_files[i]
        print(f"合并 shard {i}: {sf.name}...")
        idx = faiss.read_index(str(sf))
        n = idx.ntotal
        merged.merge_from(idx)
        print(f"  +{n:,} → 当前总数: {merged.ntotal:,}")

    print(f"\n合并完成，总向量数: {merged.ntotal:,}")

    # 写入最终索引
    print(f"写入 {CASE_INDEX_OUTPUT}...")
    faiss.write_index(merged, str(CASE_INDEX_OUTPUT))

    size_mb = CASE_INDEX_OUTPUT.stat().st_size / (1024 * 1024)
    print(f"完成！索引大小: {size_mb:.1f} MB")

    # 验证
    meta_lines = sum(1 for _ in open(CASE_META_OUTPUT, encoding="utf-8"))
    print(f"元数据: {meta_lines:,} 条")
    print(f"索引向量数 / 元数据行数 = {merged.ntotal:,} / {meta_lines:,}")

if __name__ == "__main__":
    merge_shards()
