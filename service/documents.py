# -*- coding: utf-8 -*-
"""文书管理模块。"""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from docx import Document as WordDocument

from service import db
from service.rag import rag_engine


class DocumentManager:
    """处理法律文书生成、查询、更新和导出。"""

    TYPE_MAP = {
        "evidence": "accusation",
        "risk": "defense",
        "tips": "verdict",
    }

    DOC_TITLES = {
        "accusation": "证据需求清单",
        "defense": "风险评估报告",
        "verdict": "诉讼风险提示",
    }

    def __init__(self) -> None:
        self._store_dir = Path(__file__).parent.parent / "data" / "documents"
        self._exports_dir = Path(__file__).parent.parent / "data" / "exports"
        self._store_dir.mkdir(parents=True, exist_ok=True)
        self._exports_dir.mkdir(parents=True, exist_ok=True)

    async def generate(self, case_id: str, document_type: str = "all") -> Dict[str, Any]:
        case = db.db_get_case(case_id)
        if not case:
            raise ValueError(f"案例不存在: {case_id}")

        facts = case.get("facts") or case.get("description") or "无案情描述"
        mapped_type = self.TYPE_MAP.get(document_type or "all", document_type or "all")
        targets = ["accusation", "defense", "verdict"] if mapped_type == "all" else [mapped_type]

        prompts = self._build_prompts(facts)
        all_docs = self._load_case_docs(case_id)
        generated_docs: List[Dict[str, Any]] = []

        for target in targets:
            prompt = prompts.get(target, prompts["accusation"])
            try:
                result = await rag_engine.answer(
                    question=prompt,
                    user_type="lawyer",
                    conversation_id=None,
                )
                content = result.get("answer", "（生成失败）")
            except Exception as exc:
                content = f"（生成失败：{exc}）"

            now = datetime.now().isoformat()
            doc = {
                "id": str(uuid.uuid4()),
                "case_id": case_id,
                "type": target,
                "title": self.DOC_TITLES.get(target, target),
                "content": content,
                "generated_at": now,
                "updated_at": now,
            }
            all_docs.append(doc)
            generated_docs.append(doc)

        self._save_case_docs(case_id, all_docs)
        return {"case_id": case_id, "documents": generated_docs}

    def get_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        if not db.db_get_case(case_id):
            raise ValueError(f"案例不存在: {case_id}")
        return self._load_case_docs(case_id)

    def update(self, doc_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        case_id, docs, idx = self._find_document(doc_id)
        if idx < 0:
            raise ValueError(f"文书不存在: {doc_id}")

        allowed_keys = {"title", "content"}
        for key in allowed_keys:
            if key in updates:
                docs[idx][key] = updates[key]
        docs[idx]["updated_at"] = datetime.now().isoformat()

        self._save_case_docs(case_id, docs)
        return docs[idx]

    def export_word(self, doc_id: str) -> Path:
        _case_id, docs, idx = self._find_document(doc_id)
        if idx < 0:
            raise ValueError(f"文书不存在: {doc_id}")

        doc = docs[idx]
        word = WordDocument()
        word.add_heading(doc.get("title", "法律文书"), level=1)
        word.add_paragraph(f"类型：{doc.get('type', '')}")
        word.add_paragraph(f"生成时间：{doc.get('generated_at', '')}")
        word.add_paragraph("")

        content = doc.get("content", "")
        for line in content.splitlines():
            word.add_paragraph(line)

        file_name = f"{doc_id}.docx"
        export_path = self._exports_dir / file_name
        word.save(str(export_path))
        return export_path

    def _build_prompts(self, facts: str) -> Dict[str, str]:
        return {
            "accusation": f"""根据以下案情，生成"证据需求清单"，列出办理此案所需的证据类型和具体要求：

案情：{facts}

要求：
1. 列出10-15项关键证据
2. 每项说明：证据名称、证据目的、获取方式
3. 按证据重要性排序
4. 格式简洁，使用项目符号
5. 只输出证据清单，不要其他内容
""",
            "defense": f"""根据以下案情，生成"诉讼风险评估报告"：

案情：{facts}

要求：
1. 分析原告/公诉方可能的诉讼策略
2. 列出3-5个主要风险点
3. 每个风险点说明：风险内容、可能后果、应对建议
4. 评估整体诉讼风险等级（高/中/低）
5. 格式清晰，使用标题和列表
6. 只输出风险评估报告，不要其他内容
""",
            "verdict": f"""根据以下案情，生成"诉讼风险提示"（给当事人的注意事项）：

案情：{facts}

要求：
1. 列出5-8条当事人需要注意的重要事项
2. 每条简洁明了，用一句话说明
3. 包括：诉讼时效、举证责任、程序期限、注意事项等
4. 语气友好，提醒而非警告
5. 格式：用编号列表
6. 只输出提示内容，不要其他内容
""",
        }

    def _case_file(self, case_id: str) -> Path:
        return self._store_dir / f"{case_id}.json"

    def _load_case_docs(self, case_id: str) -> List[Dict[str, Any]]:
        path = self._case_file(case_id)
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8") as fp:
            data = json.load(fp)
            if isinstance(data, list):
                return data
            return []

    def _save_case_docs(self, case_id: str, docs: List[Dict[str, Any]]) -> None:
        path = self._case_file(case_id)
        with path.open("w", encoding="utf-8") as fp:
            json.dump(docs, fp, ensure_ascii=False, indent=2)

    def _find_document(self, doc_id: str) -> Tuple[str, List[Dict[str, Any]], int]:
        for path in self._store_dir.glob("*.json"):
            case_id = path.stem
            docs = self._load_case_docs(case_id)
            for idx, item in enumerate(docs):
                if item.get("id") == doc_id:
                    return case_id, docs, idx
        return "", [], -1
