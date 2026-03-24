# -*- coding: utf-8 -*-
"""
构建案例 FAISS 索引（增量写入版 v3）

核心设计：
- 流式读取 parquet，每 batch_size 条编码一次并立即 add 到 FAISS index
- 每 shard_size 条写入一个 shard 文件（原子操作）
- 元数据实时 append
- 无大内存累积：每批 encode 完立即 add，最多 hold batch_size 条

用法:
    PYTHONUNBUFFERED=1 python3 scripts/build_case_index.py
"""

import os
import sys
import json
import time
import shutil
from pathlib import Path
from typing import List, Dict, Iterator, Optional
import numpy as np
import pandas as pd
import faiss

sys.path.insert(0, str(Path(__file__).parent.parent))
from scripts.embed_utils import EmbeddingModel

# 配置
CASE_DATA_SOURCE = Path.home() / "projects/law/data/cases/cail2018/data"
CASE_INDEX_OUTPUT = Path(__file__).parent.parent / "data/indexes/case.index"
CASE_META_OUTPUT = Path(__file__).parent.parent / "data/indexes/case_meta.json"
CASE_SHARDS_DIR = Path(__file__).parent.parent / "data/indexes/.shards"
EMBEDDING_BATCH_SIZE = 256
CHUNK_SIZE = 5000
FACT_LEN_MIN = 50
CHUNK_FACT_TRUNCATE = 800
SHARD_SIZE = 50000
REPORT_EVERY = 10000


def find_parquet_files() -> List[Path]:
    if not CASE_DATA_SOURCE.exists():
        print(f"[错误] 数据源目录不存在: {CASE_DATA_SOURCE}")
        return []
    parquet_files = list(CASE_DATA_SOURCE.glob("*.parquet"))
    stage_train = sorted([f for f in parquet_files if "first_stage_train" in f.name])
    if stage_train:
        selected = stage_train[:2]
        print(f"[优化] 仅处理前2个 first_stage_train: {[f.name for f in selected]}")
        return selected
    return parquet_files


def stream_cases_from_parquet(file_path: Path) -> Iterator[Dict]:
    try:
        import pyarrow.parquet as pq
        pf = pq.ParquetFile(file_path)
        columns = [
            "fact", "accusation", "relevant_articles",
            "punish_of_money", "imprisonment",
            "death_penalty", "life_imprisonment"
        ]
        for batch in pf.iter_batches(batch_size=CHUNK_SIZE, columns=columns):
            chunk_df = batch.to_pandas()
            chunk_df["_fact_len"] = chunk_df["fact"].fillna("").str.len()
            chunk_df = chunk_df[chunk_df["_fact_len"] >= FACT_LEN_MIN].copy()
            chunk_df.drop(columns=["_fact_len"], inplace=True)
            chunk_df["fact"] = chunk_df["fact"].str[:CHUNK_FACT_TRUNCATE].astype(str)

            for _, row in chunk_df.iterrows():
                acc = row.get("accusation")
                acc_str = str(acc) if acc is not None and str(acc) != "nan" else ""
                ra = row.get("relevant_articles")
                if ra is not None and str(ra) != "nan":
                    import numpy as np
                    if isinstance(ra, np.ndarray):
                        ra_val = ra.tolist()
                    elif isinstance(ra, (list, tuple)):
                        ra_val = list(ra)
                    else:
                        ra_val = [ra]
                else:
                    ra_val = []
                yield {
                    "fact": row["fact"],
                    "accusation": acc_str,
                    "relevant_articles": ra_val,
                    "punish_of_money": str(row.get("punish_of_money", "") or ""),
                    "imprisonment": str(row.get("imprisonment", "") or ""),
                    "death_penalty": int(row.get("death_penalty", 0) or 0),
                    "life_imprisonment": int(row.get("life_imprisonment", 0) or 0),
                    "source_file": str(file_path),
                }
    except Exception as e:
        print(f"  [错误] 读取 {file_path}: {e}")


def build_index(
    parquet_files: List[Path],
    embedding_model: EmbeddingModel,
    index_path: Path,
    meta_path: Path,
    shards_dir: Path,
    shard_size: int = SHARD_SIZE,
    batch_size: int = EMBEDDING_BATCH_SIZE,
    report_every: int = REPORT_EVERY,
) -> int:
    """
    增量构建：
    - 流式读 parquet，实时 append 元数据
    - 每 batch_size 条 encode + add 到当前 shard 的 FAISS index
    - 每 shard_size 条写 shard 文件
    """
    dimension = embedding_model.dimension
    shards_dir.mkdir(parents=True, exist_ok=True)

    # 清理旧文件
    for f in shards_dir.glob("*.shard*"):
        f.unlink()

    shard_files: List[str] = []
    current_shard = 0

    # 当前 shard 的缓冲
    shard_texts: List[str] = []
    shard_ids: List[int] = []
    shard_index = faiss.IndexFlatIP(dimension)
    shard_index = faiss.IndexIDMap(shard_index)

    meta_file = open(meta_path, "w", encoding="utf-8")

    total_cases = 0
    current_id = 0
    start_time = time.time()
    last_report = start_time

    def flush_shard():
        """将当前 shard index 写入文件，开始下一个 shard"""
        nonlocal shard_texts, shard_ids, shard_index, current_shard
        if shard_index.ntotal == 0:
            return
        t0 = time.time()
        shard_path = shards_dir / f"case.shard_{current_shard:04d}"
        tmp_path = shards_dir / f"case.shard_{current_shard:04d}.tmp"
        faiss.write_index(shard_index, str(tmp_path))
        os.replace(str(tmp_path), str(shard_path))
        shard_files.append(str(shard_path))
        elapsed = time.time() - start_time
        mins, secs = int(elapsed // 60), int(elapsed % 60)
        write_time = time.time() - t0
        print(f"  [Shard {current_shard}] {shard_index.ntotal:,} vectors -> {shard_path.name} "
              f"({write_time:.1f}s write, {mins}m{secs}s elapsed)")

        # 开始新 shard
        del shard_index
        shard_texts = []
        shard_ids = []
        shard_index = faiss.IndexFlatIP(dimension)
        shard_index = faiss.IndexIDMap(shard_index)
        current_shard += 1

    try:
        for file_path in parquet_files:
            print(f"\n处理文件: {file_path.name}")
            case_stream = stream_cases_from_parquet(file_path)

            for case in case_stream:
                # 写元数据
                meta_file.write(json.dumps(case, ensure_ascii=False) + "\n")

                shard_texts.append(case["fact"])
                shard_ids.append(current_id)
                current_id += 1
                total_cases += 1

                # 达到 batch_size，encode 并立即 add 到当前 shard
                if len(shard_texts) >= batch_size:
                    embeddings = embedding_model.encode(shard_texts, show_progress=False)
                    embeddings = embeddings.astype("float32")
                    ids = np.array(shard_ids, dtype=np.int64)
                    shard_index.add_with_ids(embeddings, ids)
                    # 不保留 embeddings，释放内存
                    del embeddings
                    shard_texts = []
                    shard_ids = []

                # 达到 shard_size，写 shard 文件
                if total_cases > 0 and total_cases % shard_size == 0:
                    flush_shard()

                # 进度报告
                if total_cases % report_every == 0:
                    elapsed = time.time() - last_report
                    rate = report_every / elapsed if elapsed > 0 else 0
                    last_report = time.time()
                    total_elapsed = time.time() - start_time
                    mins, secs = int(total_elapsed // 60), int(total_elapsed % 60)
                    print(f"  已处理 {total_cases:,} 条, {shard_index.ntotal:,} in shard, "
                          f"速度: {rate:.0f} 条/秒 ({mins}m{secs}s)")

        # 处理剩余数据
        if shard_texts:
            embeddings = embedding_model.encode(shard_texts, show_progress=False)
            embeddings = embeddings.astype("float32")
            ids = np.array(shard_ids, dtype=np.int64)
            shard_index.add_with_ids(embeddings, ids)
            del embeddings
            shard_texts = []
            shard_ids = []
        if shard_index.ntotal > 0:
            flush_shard()

    finally:
        meta_file.close()

    print(f"\n[合并] 共 {len(shard_files)} 个 shard，开始合并...")
    if shard_files:
        merge_shards(shard_files, index_path, dimension)

    # 清理
    for f in shards_dir.glob("*.shard*"):
        f.unlink()

    return total_cases


def merge_shards(shard_files: List[str], output_path: Path, dimension: int):
    tmp_output = str(output_path) + ".tmp"
    if len(shard_files) == 1:
        shutil.copy(shard_files[0], tmp_output)
        os.replace(tmp_output, str(output_path))
        print(f"  [合并] 单 shard，直接复制")
        return
    print(f"  [合并] 合并 {len(shard_files)} 个 shard...")
    t0 = time.time()
    shards_index = faiss.IndexShards(dimension, False, False)
    for sf in shard_files:
        idx = faiss.read_index(sf)
        shards_index.add_shard(idx)
    print(f"  [合并] 虚拟合并: {shards_index.ntotal:,} vectors")
    faiss.write_index(shards_index, tmp_output)
    os.replace(str(tmp_output), str(output_path))
    print(f"  [合并] 完成 ({time.time()-t0:.0f}s)")
    idx = faiss.read_index(str(output_path))
    print(f"  [验证] 最终索引向量数: {idx.ntotal:,}")


def main():
    print("=" * 60)
    print("案例索引构建 (CAIL2018) - 增量写入版 v3")
    print("=" * 60)

    # 清理
    for p in [CASE_INDEX_OUTPUT, CASE_META_OUTPUT]:
        if p.exists():
            p.unlink()
            print(f"[清理] 删除: {p}")
    if CASE_SHARDS_DIR.exists():
        shutil.rmtree(CASE_SHARDS_DIR)
        print(f"[清理] 删除: {CASE_SHARDS_DIR}")
    CASE_SHARDS_DIR.mkdir(parents=True, exist_ok=True)

    # 查找文件
    print(f"\n[1/4] 查找 Parquet 文件...")
    parquet_files = find_parquet_files()
    if not parquet_files:
        print("[错误] 未找到文件")
        return

    # 加载模型
    print(f"\n[2/4] 加载模型 (device=mps)...")
    embedding_model = EmbeddingModel(batch_size=EMBEDDING_BATCH_SIZE, device="mps")
    print(f"  模型: shibing624/text2vec-base-chinese, 维度: {embedding_model.dimension}")

    # 构建
    print(f"\n[3/4] 构建索引 (shard={SHARD_SIZE:,}, batch={EMBEDDING_BATCH_SIZE})...")
    total = build_index(
        parquet_files, embedding_model,
        index_path=CASE_INDEX_OUTPUT,
        meta_path=CASE_META_OUTPUT,
        shards_dir=CASE_SHARDS_DIR,
        shard_size=SHARD_SIZE,
        batch_size=EMBEDDING_BATCH_SIZE,
    )

    elapsed = time.time() - start_time_global
    mins, secs = int(elapsed // 60), int(elapsed % 60)
    idx_size = CASE_INDEX_OUTPUT.stat().st_size / (1024 * 1024) if CASE_INDEX_OUTPUT.exists() else 0
    meta_lines = sum(1 for _ in open(CASE_META_OUTPUT, encoding="utf-8"))

    print(f"\n[4/4] 完成！")
    print(f"  记录: {total:,} 条, 元数据: {meta_lines:,} 条")
    print(f"  索引: {idx_size:.1f} MB")
    print(f"  耗时: {mins}m{secs}s")
    print("=" * 60)


if __name__ == "__main__":
    start_time_global = time.time()
    main()
