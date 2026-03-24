# -*- coding: utf-8 -*-
"""
FastAPI 主服务
提供法律问答 RAG API + 案例管理
"""

import uuid
import time
from typing import Optional, List
from pathlib import Path
from datetime import datetime
import json

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from service.config import settings
from service.rag import rag_engine
from service.faiss_store import get_law_store, get_case_store, _case_store
from service import db


# ============== Pydantic 模型 ==============

class ChatRequest(BaseModel):
    """聊天请求"""

    question: str = Field(..., min_length=1, max_length=2000, description="用户问题")
    user_type: str = Field(default="public", description="用户类型: public 或 lawyer")
    conversation_id: Optional[str] = Field(None, description="会话 ID，用于多轮对话")


class ChatResponse(BaseModel):
    """聊天响应"""

    answer: str
    sources: List[dict]
    related_cases: List[dict]
    conversation_id: str
    elapsed_seconds: float


class LawListItem(BaseModel):
    """法律列表项"""

    title: str
    category: str
    issue_date: Optional[str] = None
    chunk_count: int = 0


class LawListResponse(BaseModel):
    """法律列表响应"""

    laws: List[LawListItem]
    total: int


class LawDetailResponse(BaseModel):
    """法律详情响应"""

    title: str
    category: str
    content: str
    chapters: List[dict]


class HealthResponse(BaseModel):
    """健康检查响应"""

    status: str
    indexes_loaded: dict
    llm_available: bool


class IndexesStatusResponse(BaseModel):
    """索引状态响应"""

    law_index: dict
    case_index: dict


class CaseCreateRequest(BaseModel):
    """创建案例请求"""

    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    facts: str = Field(default="", max_length=10000)
    tags: List[str] = Field(default_factory=list)


class CaseResponse(BaseModel):
    """案例响应"""

    id: str
    title: str
    description: str = ""
    tags: List[str] = []
    facts: str = ""
    created_at: str
    updated_at: str


class CaseUpdateRequest(BaseModel):
    """更新案例请求"""
    title: Optional[str] = None
    description: Optional[str] = None
    facts: Optional[str] = None
    tags: Optional[List[str]] = None


class HypothesisCreateRequest(BaseModel):
    """创建假设请求"""

    content: str = Field(..., min_length=1, max_length=2000)
    description: str = Field(default="", max_length=2000)


class HypothesisResponse(BaseModel):
    """假设响应"""

    id: str
    case_id: str
    content: str
    description: str
    status: str  # pending, verified, rejected
    verification_result: Optional[dict] = None
    created_at: str


class VerifyRequest(BaseModel):
    """验证假设请求"""

    context: Optional[str] = Field(None, max_length=5000)


class DocumentGenerateRequest(BaseModel):
    """生成文档请求"""

    document_type: str = Field(default="all")  # all, accusation, defense, verdict


class DocumentResponse(BaseModel):
    """文档响应"""

    case_id: str
    documents: List[dict]


class TimelineEntryRequest(BaseModel):
    """创建时间线条目请求"""

    content: str = Field(..., max_length=2000)
    date: Optional[str] = Field(None, description="事件日期，ISO 格式或自由文本")


class TimelineEntryResponse(BaseModel):
    """时间线条目响应"""

    id: str
    case_id: str
    content: str
    date: str
    created_at: str


# ============== FastAPI 应用 ==============

app = FastAPI(
    title="法律问答 RAG 系统",
    description="基于 FAISS + LLM 的法律问答服务 + 案例管理",
    version="1.0.0",
)

# CORS 配置 - 仅允许本地开发服务器
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://192.168.3.182:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============== 启动事件 ==============

@app.on_event("startup")
async def startup_event():
    """启动时初始化数据库和检查 LLM"""
    # 初始化数据库
    from service.db import init_db
    init_db()

    # 检查 LLM 是否可用
    llm_ok = await rag_engine.llm_service.is_available()
    if not llm_ok:
        print("[Startup] WARNING: LLM not available, running in mock mode")


# ============== 路由 ==============

@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """健康检查（不触发懒加载索引）"""
    try:
        law_store = get_law_store()
        # 不调用 get_case_store()，避免触发 2.5GB case.index 加载
        from service.faiss_store import _case_store
        case_loaded = _case_store is not None and _case_store.is_loaded()
        llm_available = await rag_engine.llm_service.is_available()

        return HealthResponse(
            status="healthy",
            indexes_loaded={
                "law": law_store.is_loaded(),
                "case": case_loaded,
            },
            llm_available=llm_available,
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@app.get("/api/indexes/status", response_model=IndexesStatusResponse)
async def get_indexes_status():
    """获取索引加载状态"""
    law_store = get_law_store()
    case_store = get_case_store()

    law_size = law_store.size if law_store.is_loaded() else 0
    case_size = case_store.size if case_store.is_loaded() else 0

    return IndexesStatusResponse(
        law_index={
            "loaded": law_store.is_loaded(),
            "size": law_size,
            "path": str(settings.LAW_INDEX_PATH),
        },
        case_index={
            "loaded": case_store.is_loaded(),
            "size": case_size,
            "path": str(settings.CASE_INDEX_PATH),
        },
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    法律问答

    - 用户提问，系统检索相关法条和案例
    - 调用 LLM 生成回答
    - 返回回答及来源信息
    """
    if request.user_type not in ("public", "lawyer"):
        raise HTTPException(status_code=400, detail="user_type 必须是 public 或 lawyer")

    try:
        result = await rag_engine.answer(
            question=request.question,
            user_type=request.user_type,
            conversation_id=request.conversation_id,
        )
        return ChatResponse(**result)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")


# ============== 案例管理 API ==============

@app.post("/api/cases", response_model=CaseResponse)
async def create_case(request: CaseCreateRequest):
    """创建案例"""
    case_id = str(uuid.uuid4())
    now = datetime.now().isoformat()

    case = {
        "id": case_id,
        "title": request.title,
        "description": request.description,
        "facts": request.facts or "",
        "tags": request.tags,
        "created_at": now,
        "updated_at": now,
    }
    db.db_create_case(case)
    return CaseResponse(**case)


@app.get("/api/cases", response_model=List[CaseResponse])
async def list_cases():
    """列出所有案例"""
    cases = db.db_list_cases()
    return [CaseResponse(**c) for c in cases]


@app.get("/api/cases/{case_id}", response_model=CaseResponse)
async def get_case(case_id: str):
    """获取案例详情"""
    case = db.db_get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")
    return CaseResponse(**case)


@app.put("/api/cases/{case_id}", response_model=CaseResponse)
async def update_case(case_id: str, request: CaseUpdateRequest):
    """更新案例"""
    case = db.db_get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")
    updates = request.dict(exclude_none=True)
    if not updates:
        return CaseResponse(**case)
    updated = db.db_update_case(case_id, updates)
    return CaseResponse(**updated)


@app.post("/api/cases/{case_id}/chat")
async def case_chat(case_id: str, request: ChatRequest):
    """
    案例对话 - 在案例上下文中进行问答
    """
    case = db.db_get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")

    # 构建带案例上下文的 prompt
    facts = case.get('facts', '') or case.get('description', '') or ''
    context = f"【案例标题】{case['title']}\n【案情】{facts}\n"
    full_question = f"{context}\n【用户问题】{request.question}"

    try:
        result = await rag_engine.answer(
            question=full_question,
            user_type=request.user_type,
            conversation_id=request.conversation_id,
        )

        # 格式化响应，添加案例上下文
        law_sources = [s for s in result.get("sources", []) if s.get("type") == "law"]
        case_sources = [s for s in result.get("sources", []) if s.get("type") == "case"]

        return {
            "answer": result["answer"],
            "legal_analysis": _parse_legal_analysis(result["answer"]),
            "sources": law_sources + case_sources[:3],
            "related_cases": result.get("related_cases", []),
            "case_id": case_id,
            "conversation_id": result.get("conversation_id"),
            "elapsed_seconds": result.get("elapsed_seconds", 0),
            "progress": {
                "retrieved_cases": get_case_store().size if get_case_store().is_loaded() else 0,
                "total_cases": 900000,
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")


# ============== 假设管理 API ==============

@app.get("/api/cases/{case_id}/hypotheses", response_model=List[HypothesisResponse])
async def list_hypotheses(case_id: str):
    """列出案例的所有假设"""
    if not db.db_get_case(case_id):
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")

    hypotheses = db.db_list_hypotheses(case_id)
    return [HypothesisResponse(**h) for h in hypotheses]


@app.post("/api/cases/{case_id}/hypotheses", response_model=HypothesisResponse)
async def create_hypothesis(case_id: str, request: HypothesisCreateRequest):
    """为案例添加假设"""
    if not db.db_get_case(case_id):
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")

    hyp_id = str(uuid.uuid4())
    now = datetime.now().isoformat()

    hypothesis = {
        "id": hyp_id,
        "case_id": case_id,
        "content": request.content,
        "description": request.description,
        "status": "pending",
        "verification_result": None,
        "created_at": now,
    }
    db.db_create_hypothesis(hypothesis)
    return HypothesisResponse(**hypothesis)


@app.post("/api/hypotheses/{hyp_id}/verify")
async def verify_hypothesis(hyp_id: str, request: VerifyRequest = None):
    """验证假设（调用 RAG + Mock LLM）"""
    hypothesis = db.db_get_hypothesis(hyp_id)
    if not hypothesis:
        raise HTTPException(status_code=404, detail=f"假设不存在: {hyp_id}")

    case = db.db_get_case(hypothesis["case_id"]) or {}

    # 构建验证 prompt
    context = request.context or ""
    case_context = f"【案例标题】{case.get('title', '')}\n【案例描述】{case.get('description', '')}\n" if case else ""
    full_question = f"{case_context}【假设】{hypothesis['content']}\n【补充上下文】{context}\n\n请验证上述假设是否成立，并给出法律分析。"

    try:
        result = await rag_engine.answer(
            question=full_question,
            user_type="lawyer",
            conversation_id=None,
        )

        # 解析法律分析
        legal_analysis = _parse_legal_analysis(result["answer"])

        # Mock 验证结果
        verification_result = {
            "verdict": "plausible" if legal_analysis.get("置信度") in ["high", "中", "高"] else "uncertain",
            "analysis": result["answer"],
            "legal_basis": legal_analysis,
            "similar_cases": result.get("related_cases", [])[:3],
            "confidence": legal_analysis.get("置信度", "medium"),
        }

        # 更新假设状态
        db.db_update_hypothesis(hyp_id, {
            "status": "verified",
            "verification_result": verification_result,
        })

        return {
            "hypothesis_id": hyp_id,
            "case_id": hypothesis["case_id"],
            "status": "verified",
            "verification_result": verification_result,
            "answer": result["answer"],
            "elapsed_seconds": result.get("elapsed_seconds", 0),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"验证失败: {str(e)}")


# ============== 时间线 API ==============

@app.get("/api/cases/{case_id}/timeline", response_model=List[TimelineEntryResponse])
async def list_timeline(case_id: str):
    """列出案例的时间线"""
    if not db.db_get_case(case_id):
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")

    entries = db.db_list_timeline(case_id)
    return [TimelineEntryResponse(**e) for e in entries]


@app.post("/api/cases/{case_id}/timeline", response_model=TimelineEntryResponse)
async def create_timeline_entry(case_id: str, request: TimelineEntryRequest):
    """为案例添加时间线条目"""
    if not db.db_get_case(case_id):
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")

    entry_id = str(uuid.uuid4())
    now = datetime.now().isoformat()

    entry = {
        "id": entry_id,
        "case_id": case_id,
        "content": request.content,
        "date": request.date or now[:10],  # 默认当天
        "created_at": now,
    }
    db.db_create_timeline_entry(entry)
    return TimelineEntryResponse(**entry)


@app.delete("/api/timeline/{entry_id}")
async def delete_timeline_entry(entry_id: str):
    """删除时间线条目"""
    entry = db.db_get_timeline_entry(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail=f"时间线条目不存在: {entry_id}")

    db.db_delete_timeline_entry(entry_id)
    return {"message": "删除成功", "id": entry_id}


# ============== 文档生成 API ==============

@app.post("/api/cases/{case_id}/documents/generate", response_model=DocumentResponse)
async def generate_documents(case_id: str, request: DocumentGenerateRequest = None):
    """为案例生成法律文书"""
    case = db.db_get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")

    facts = case.get("facts") or case.get("description") or "无案情描述"

    # 映射前端 tab → 生成类型
    doc_type = (request.document_type or "all") if request else "all"
    type_map = {"evidence": "accusation", "risk": "defense", "tips": "verdict"}
    target_type = type_map.get(doc_type, doc_type)

    # 用 LLM 生成文书内容
    prompt_templates = {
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

    prompt = prompt_templates.get(target_type, prompt_templates["accusation"])
    print(f"[DOC_GEN] Start: case={case_id}, type={target_type}, facts={facts[:50]}")
    try:
        result = await rag_engine.answer(
            question=prompt,
            user_type="lawyer",
            conversation_id=None,
        )
        content = result.get("answer", "（生成失败）")
        print(f"[DOC_GEN] Success, content len={len(content)}")
    except Exception as e:
        import traceback
        traceback.print_exc()
        content = f"（生成失败：{str(e)}）"
        print(f"[DOC_GEN] Failed: {e}")

    doc_titles = {"accusation": "证据需求清单", "defense": "风险评估报告", "verdict": "诉讼风险提示"}

    mock_documents = [{
        "type": target_type,
        "title": doc_titles.get(target_type, target_type),
        "content": content,
        "generated_at": datetime.now().isoformat(),
    }]

    print(f"[DOC_GEN] Returning {len(mock_documents)} docs for case {case_id}, type={target_type}")
    return DocumentResponse(case_id=case_id, documents=mock_documents)


# ============== 法律列表 API ==============

@app.get("/api/laws", response_model=LawListResponse)
async def list_laws():
    """
    返回法律列表

    用于侧边栏浏览
    """
    try:
        # 从法律索引元数据中提取法律列表
        law_store = get_law_store()
        meta_path = settings.LAW_INDEX_PATH.with_suffix(".json")

        if not meta_path.exists():
            return LawListResponse(laws=[], total=0)

        with open(meta_path, "r", encoding="utf-8") as f:
            first_char = f.read(1)
            f.seek(0)
            if first_char == "[":
                metadata = json.load(f)
            else:
                metadata = []
                for line in f:
                    line = line.strip()
                    if line:
                        metadata.append(json.loads(line))

        # 按标题分组统计
        law_counts = {}
        for item in metadata:
            title = item.get("title", "未知")
            if title not in law_counts:
                law_counts[title] = 0
            law_counts[title] += 1

        # 转换为响应格式
        laws = [
            LawListItem(
                title=title,
                category="法律",  # 可根据实际调整
                chunk_count=count,
            )
            for title, count in law_counts.items()
        ]

        return LawListResponse(laws=laws, total=len(laws))

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/laws/{law_title:path}", response_model=LawDetailResponse)
async def get_law_detail(law_title: str):
    """
    返回特定法律的详情

    law_title: URL 编码的法律标题
    """
    try:
        # 查找法律文件
        law_data_path = settings.LAW_DATA_PATH
        if not law_data_path.exists():
            raise HTTPException(status_code=404, detail="法律数据目录不存在")

        # 尝试匹配文件名
        md_files = list(law_data_path.glob("**/*.md"))

        for md_file in md_files:
            if law_title in md_file.stem or md_file.stem in law_title:
                with open(md_file, "r", encoding="utf-8") as f:
                    content = f.read()

                return LawDetailResponse(
                    title=law_title,
                    category="法律",
                    content=content,
                    chapters=[],  # 可解析后填充
                )

        raise HTTPException(status_code=404, detail=f"未找到法律: {law_title}")

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============== 静态文件服务 ==============

# 挂载 web 目录
web_path = Path(__file__).parent.parent / "web"
if web_path.exists():
    app.mount("/static", StaticFiles(directory=str(web_path)), name="static")


@app.get("/")
async def root():
    """返回主页"""
    index_path = web_path / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "法律问答 RAG 系统 + 小律宝", "version": "1.0.0"}


# ============== 辅助函数 ==============

def _parse_legal_analysis(answer: str) -> dict:
    """从回答文本中解析法律分析结构"""
    analysis = {}

    # 尝试提取罪名
    import re
    crime_patterns = [
        r'盗窃罪', r'诈骗罪', r'抢劫罪', r'故意伤害罪', r'交通肇事罪',
        r'非法拘禁罪', r'敲诈勒索罪', r'职务侵占罪', r'受贿罪', r'行贿罪',
    ]
    for pattern in crime_patterns:
        if pattern in answer:
            analysis["定性"] = pattern
            break

    # 尝试提取量刑
    prison_patterns = [
        r'(\d+)年以下.*有期徒刑',
        r'三年以下.*有期徒刑',
        r'(\d+)个月.*有期徒刑',
        r'缓刑',
        r'无期徒刑',
        r'死刑',
    ]
    for pattern in prison_patterns:
        match = re.search(pattern, answer)
        if match:
            analysis["量刑范围"] = match.group(0)
            break

    # 尝试提取置信度
    if "高" in answer or "置信度：高" in answer or "plausible" in answer.lower():
        analysis["置信度"] = "high"
    elif "中" in answer or "不确定" in answer:
        analysis["置信度"] = "medium"
    else:
        analysis["置信度"] = "unknown"

    return analysis


# ============== 启动 ==============

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "service.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
