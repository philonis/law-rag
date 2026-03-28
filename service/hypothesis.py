# -*- coding: utf-8 -*-
"""假设管理模块。"""

import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from service import db
from service.rag import rag_engine


class HypothesisManager:
    """处理假设的 CRUD 与验证流程。"""

    def create(self, case_id: str, content: str, description: str = "") -> Dict[str, Any]:
        if not db.db_get_case(case_id):
            raise ValueError(f"案例不存在: {case_id}")

        hypothesis = {
            "id": str(uuid.uuid4()),
            "case_id": case_id,
            "content": content,
            "description": description,
            "status": "pending",
            "verification_result": None,
            "created_at": datetime.now().isoformat(),
        }
        db.db_create_hypothesis(hypothesis)
        return hypothesis

    def list_for_case(self, case_id: str) -> List[Dict[str, Any]]:
        if not db.db_get_case(case_id):
            raise ValueError(f"案例不存在: {case_id}")
        return db.db_list_hypotheses(case_id)

    def update(self, hyp_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        if not db.db_get_hypothesis(hyp_id):
            raise ValueError(f"假设不存在: {hyp_id}")
        return db.db_update_hypothesis(hyp_id, updates)

    def delete(self, hyp_id: str) -> bool:
        if not db.db_get_hypothesis(hyp_id):
            raise ValueError(f"假设不存在: {hyp_id}")
        return db.db_delete_hypothesis(hyp_id)

    async def verify(self, hyp_id: str, context: Optional[str] = None) -> Dict[str, Any]:
        hypothesis = db.db_get_hypothesis(hyp_id)
        if not hypothesis:
            raise ValueError(f"假设不存在: {hyp_id}")

        case = db.db_get_case(hypothesis["case_id"]) or {}
        case_context = ""
        if case:
            case_context = f"【案例标题】{case.get('title', '')}\n【案例描述】{case.get('description', '')}\n"

        query = f"{hypothesis['content']}\n{context or ''}".strip()
        search_result = rag_engine.search(query, user_type="lawyer")

        full_question = (
            f"{case_context}"
            f"【待验证假设】{hypothesis['content']}\n"
            f"【补充上下文】{context or ''}\n\n"
            f"【检索到的法律条款】\n{search_result['law_chunks']}\n\n"
            f"【检索到的相关案例】\n{search_result['case_chunks']}\n\n"
            "请判断该假设是否成立，并输出法律分析、关键依据、置信度。"
        )

        result = await rag_engine.answer(
            question=full_question,
            user_type="lawyer",
            conversation_id=None,
        )

        legal_analysis = self._parse_legal_analysis(result.get("answer", ""))
        confidence = legal_analysis.get("置信度", "unknown")

        verification_result = {
            "verdict": "plausible" if confidence in {"high", "medium"} else "uncertain",
            "analysis": result.get("answer", ""),
            "legal_basis": legal_analysis,
            "retrieved_laws": search_result.get("laws", [])[:5],
            "similar_cases": result.get("related_cases", [])[:3],
            "confidence": confidence,
        }

        db.db_update_hypothesis(
            hyp_id,
            {
                "status": "verified",
                "verification_result": verification_result,
            },
        )

        return {
            "hypothesis_id": hyp_id,
            "case_id": hypothesis["case_id"],
            "status": "verified",
            "verification_result": verification_result,
            "answer": result.get("answer", ""),
            "elapsed_seconds": result.get("elapsed_seconds", 0),
        }

    def _parse_legal_analysis(self, answer: str) -> Dict[str, str]:
        analysis: Dict[str, str] = {}
        crime_patterns = [
            r"盗窃罪",
            r"诈骗罪",
            r"抢劫罪",
            r"故意伤害罪",
            r"交通肇事罪",
            r"非法拘禁罪",
            r"敲诈勒索罪",
            r"职务侵占罪",
            r"受贿罪",
            r"行贿罪",
        ]
        for pattern in crime_patterns:
            if pattern in answer:
                analysis["定性"] = pattern
                break

        prison_patterns = [
            r"(\\d+)年以下.*有期徒刑",
            r"三年以下.*有期徒刑",
            r"(\\d+)个月.*有期徒刑",
            r"缓刑",
            r"无期徒刑",
            r"死刑",
        ]
        for pattern in prison_patterns:
            match = re.search(pattern, answer)
            if match:
                analysis["量刑范围"] = match.group(0)
                break

        if "高" in answer or "置信度：高" in answer or "plausible" in answer.lower():
            analysis["置信度"] = "high"
        elif "中" in answer or "不确定" in answer:
            analysis["置信度"] = "medium"
        else:
            analysis["置信度"] = "unknown"

        return analysis
