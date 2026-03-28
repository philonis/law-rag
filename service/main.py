# -*- coding: utf-8 -*-
"""FastAPI 主服务：路由与请求/响应模型。"""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from service import db
from service.config import settings
from service.documents import DocumentManager
from service.faiss_store import get_case_store, get_law_store
from service.hypothesis import HypothesisManager
from service.rag import rag_engine
from service.timeline import TimelineManager


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000, description="用户问题")
    user_type: str = Field(default="public", description="用户类型: public 或 lawyer")
    conversation_id: Optional[str] = Field(None, description="会话 ID，用于多轮对话")


class ChatResponse(BaseModel):
    answer: str
    sources: List[dict]
    related_cases: List[dict]
    conversation_id: str
    elapsed_seconds: float


class LawListItem(BaseModel):
    title: str
    category: str
    issue_date: Optional[str] = None
    chunk_count: int = 0


class LawListResponse(BaseModel):
    laws: List[LawListItem]
    total: int


class LawDetailResponse(BaseModel):
    title: str
    category: str
    content: str
    chapters: List[dict]


class HealthResponse(BaseModel):
    status: str
    indexes_loaded: dict
    llm_available: bool


class IndexesStatusResponse(BaseModel):
    law_index: dict
    case_index: dict


class CaseCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    facts: str = Field(default="", max_length=10000)
    tags: List[str] = Field(default_factory=list)


class CaseResponse(BaseModel):
    id: str
    title: str
    description: str = ""
    tags: List[str] = []
    facts: str = ""
    created_at: str
    updated_at: str


class CaseUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    facts: Optional[str] = None
    tags: Optional[List[str]] = None


class HypothesisCreateRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)
    description: str = Field(default="", max_length=2000)


class HypothesisUpdateRequest(BaseModel):
    content: Optional[str] = Field(default=None, min_length=1, max_length=2000)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[str] = Field(default=None, max_length=32)


class HypothesisResponse(BaseModel):
    id: str
    case_id: str
    content: str
    description: str
    status: str
    verification_result: Optional[dict] = None
    created_at: str


class VerifyRequest(BaseModel):
    context: Optional[str] = Field(None, max_length=5000)


class DocumentGenerateRequest(BaseModel):
    document_type: str = Field(default="all")


class DocumentUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    content: Optional[str] = Field(default=None, max_length=50000)


class DocumentResponse(BaseModel):
    case_id: str
    documents: List[dict]


class TimelineEntryRequest(BaseModel):
    content: str = Field(..., max_length=2000)
    date: Optional[str] = Field(None, description="事件日期，ISO 格式或自由文本")


class TimelineEntryResponse(BaseModel):
    id: str
    case_id: str
    content: str
    date: str
    created_at: str


app = FastAPI(
    title="法律问答 RAG 系统",
    description="基于 FAISS + LLM 的法律问答服务 + 案例管理",
    version="1.0.0",
)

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

hypothesis_manager = HypothesisManager()
timeline_manager = TimelineManager()
document_manager = DocumentManager()


@app.on_event("startup")
async def startup_event():
    db.init_db()
    llm_ok = await rag_engine.llm_service.is_available()
    if not llm_ok:
        print("[Startup] WARNING: LLM not available, running in mock mode")


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    try:
        law_store = get_law_store()
        from service.faiss_store import _case_store

        case_loaded = _case_store is not None and _case_store.is_loaded()
        llm_available = await rag_engine.llm_service.is_available()

        return HealthResponse(
            status="healthy",
            indexes_loaded={"law": law_store.is_loaded(), "case": case_loaded},
            llm_available=llm_available,
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.get("/api/indexes/status", response_model=IndexesStatusResponse)
async def get_indexes_status():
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
    if request.user_type not in ("public", "lawyer"):
        raise HTTPException(status_code=400, detail="user_type 必须是 public 或 lawyer")

    try:
        result = await rag_engine.answer(
            question=request.question,
            user_type=request.user_type,
            conversation_id=request.conversation_id,
        )
        return ChatResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"处理失败: {exc}")


@app.post("/api/cases", response_model=CaseResponse)
async def create_case(request: CaseCreateRequest):
    now = datetime.now().isoformat()
    case = {
        "id": str(uuid.uuid4()),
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
    cases = db.db_list_cases()
    return [CaseResponse(**c) for c in cases]


@app.get("/api/cases/{case_id}", response_model=CaseResponse)
async def get_case(case_id: str):
    case = db.db_get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")
    return CaseResponse(**case)


@app.put("/api/cases/{case_id}", response_model=CaseResponse)
async def update_case(case_id: str, request: CaseUpdateRequest):
    case = db.db_get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")

    updates = request.model_dump(exclude_none=True)
    if not updates:
        return CaseResponse(**case)

    updated = db.db_update_case(case_id, updates)
    return CaseResponse(**updated)


@app.post("/api/cases/{case_id}/chat")
async def case_chat(case_id: str, request: ChatRequest):
    case = db.db_get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail=f"案例不存在: {case_id}")

    facts = case.get("facts", "") or case.get("description", "") or ""
    context = f"【案例标题】{case['title']}\n【案情】{facts}\n"
    full_question = f"{context}\n【用户问题】{request.question}"

    try:
        result = await rag_engine.answer(
            question=full_question,
            user_type=request.user_type,
            conversation_id=request.conversation_id,
        )
        law_sources = [s for s in result.get("sources", []) if s.get("type") == "law"]
        case_sources = [s for s in result.get("sources", []) if s.get("type") == "case"]

        return {
            "answer": result["answer"],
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
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"处理失败: {exc}")


@app.get("/api/cases/{case_id}/hypotheses", response_model=List[HypothesisResponse])
async def list_hypotheses(case_id: str):
    try:
        hypotheses = hypothesis_manager.list_for_case(case_id)
        return [HypothesisResponse(**h) for h in hypotheses]
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/cases/{case_id}/hypotheses", response_model=HypothesisResponse)
async def create_hypothesis(case_id: str, request: HypothesisCreateRequest):
    try:
        hypothesis = hypothesis_manager.create(case_id, request.content, request.description)
        return HypothesisResponse(**hypothesis)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.put("/api/hypotheses/{hyp_id}", response_model=HypothesisResponse)
async def update_hypothesis(hyp_id: str, request: HypothesisUpdateRequest):
    updates = request.model_dump(exclude_none=True)
    if not updates:
        hypothesis = db.db_get_hypothesis(hyp_id)
        if not hypothesis:
            raise HTTPException(status_code=404, detail=f"假设不存在: {hyp_id}")
        return HypothesisResponse(**hypothesis)

    try:
        hypothesis = hypothesis_manager.update(hyp_id, updates)
        return HypothesisResponse(**hypothesis)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.delete("/api/hypotheses/{hyp_id}")
async def delete_hypothesis(hyp_id: str):
    try:
        hypothesis_manager.delete(hyp_id)
        return {"message": "删除成功", "id": hyp_id}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/hypotheses/{hyp_id}/verify")
async def verify_hypothesis(hyp_id: str, request: Optional[VerifyRequest] = None):
    try:
        return await hypothesis_manager.verify(hyp_id, context=request.context if request else None)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"验证失败: {exc}")


@app.get("/api/cases/{case_id}/timeline", response_model=List[TimelineEntryResponse])
async def list_timeline(case_id: str):
    try:
        entries = timeline_manager.list_for_case(case_id)
        return [TimelineEntryResponse(**entry) for entry in entries]
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/cases/{case_id}/timeline", response_model=TimelineEntryResponse)
async def create_timeline_entry(case_id: str, request: TimelineEntryRequest):
    try:
        entry = timeline_manager.create(case_id, request.content, request.date)
        return TimelineEntryResponse(**entry)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.delete("/api/timeline/{entry_id}")
async def delete_timeline_entry(entry_id: str):
    try:
        timeline_manager.delete(entry_id)
        return {"message": "删除成功", "id": entry_id}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/cases/{case_id}/documents/generate", response_model=DocumentResponse)
async def generate_documents(case_id: str, request: Optional[DocumentGenerateRequest] = None):
    document_type = request.document_type if request else "all"
    try:
        result = await document_manager.generate(case_id, document_type)
        return DocumentResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/cases/{case_id}/documents", response_model=DocumentResponse)
async def get_case_documents(case_id: str):
    try:
        documents = document_manager.get_for_case(case_id)
        return DocumentResponse(case_id=case_id, documents=documents)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.put("/api/documents/{doc_id}")
async def update_document(doc_id: str, request: DocumentUpdateRequest):
    updates = request.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(status_code=400, detail="至少提供一个可更新字段")
    try:
        return document_manager.update(doc_id, updates)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/documents/{doc_id}/export")
async def export_document(doc_id: str):
    try:
        export_path = document_manager.export_word(doc_id)
        return FileResponse(
            path=str(export_path),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=export_path.name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/laws", response_model=LawListResponse)
async def list_laws():
    try:
        law_store = get_law_store()
        meta_path = settings.LAW_INDEX_PATH.with_suffix(".json")

        if not meta_path.exists():
            return LawListResponse(laws=[], total=0)

        with open(meta_path, "r", encoding="utf-8") as fp:
            first_char = fp.read(1)
            fp.seek(0)
            if first_char == "[":
                metadata = json.load(fp)
            else:
                metadata = []
                for line in fp:
                    line = line.strip()
                    if line:
                        metadata.append(json.loads(line))

        law_counts = {}
        for item in metadata:
            title = item.get("title", "未知")
            law_counts[title] = law_counts.get(title, 0) + 1

        laws = [
            LawListItem(title=title, category="法律", chunk_count=count)
            for title, count in law_counts.items()
        ]

        _ = law_store
        return LawListResponse(laws=laws, total=len(laws))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/laws/{law_title:path}", response_model=LawDetailResponse)
async def get_law_detail(law_title: str):
    try:
        law_data_path = settings.LAW_DATA_PATH
        if not law_data_path.exists():
            raise HTTPException(status_code=404, detail="法律数据目录不存在")

        md_files = list(law_data_path.glob("**/*.md"))
        for md_file in md_files:
            if law_title in md_file.stem or md_file.stem in law_title:
                with open(md_file, "r", encoding="utf-8") as fp:
                    content = fp.read()
                return LawDetailResponse(
                    title=law_title,
                    category="法律",
                    content=content,
                    chapters=[],
                )

        raise HTTPException(status_code=404, detail=f"未找到法律: {law_title}")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


web_path = Path(__file__).parent.parent / "web"
if web_path.exists():
    app.mount("/static", StaticFiles(directory=str(web_path)), name="static")


@app.get("/")
async def root():
    web_index = web_path / "index.html"
    root_index = Path(__file__).parent.parent / "index.html"
    if web_index.exists():
        return FileResponse(str(web_index))
    if root_index.exists():
        return FileResponse(str(root_index))
    return {"message": "法律问答 RAG 系统 + 小律宝", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "service.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
