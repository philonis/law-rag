# Phase 2: Architecture

**Phase:** 2
**Status:** In-Review
**Gate:** G2 (pending)
**Updated:** 2026-04-03 18:45:00

## 1. Architecture Goal

在不推翻现有 RAG 与数据资产的前提下，把项目收口成一个围绕 **案件工作流** 的律师工作台。

核心原则：
- 保留已有后端能力和索引资产
- 明确前端唯一主实现
- 用“案件 case”作为主对象组织聊天、假设、文书、时间线
- 允许对错位的旧页面与旧交互做替换式重构

## 2. Recommended Target Architecture

```text
┌──────────────────────────────────────────────┐
│                React/Vite 工作台前端          │
│  左：案件输入   中：Copilot 推理   右：输出文书 │
└──────────────────────┬───────────────────────┘
                       │ HTTP / JSON
┌──────────────────────▼───────────────────────┐
│                FastAPI Application           │
│                                              │
│  Cases API          Chat/RAG API             │
│  Hypotheses API     Documents API            │
│  Timeline API       Health / Index Status    │
└───────────────┬───────────────┬──────────────┘
                │               │
         ┌──────▼──────┐  ┌────▼────────────────┐
         │ SQLite      │  │ RAG Engine          │
         │ cases       │  │ law index           │
         │ hypotheses  │  │ case index          │
         │ timeline    │  │ LLM service         │
         └─────────────┘  └─────────────────────┘
```

## 3. Frontend Decision

### 结论
前端主实现应明确切到：
- `web/`（React + Vite）

### 原因
当前项目存在两套前端：
- 根目录 `index.html`：旧实现 / 原型式页面
- `web/`：更接近现代工作台改造方向

如果继续双轨并存，会产生：
- 页面结构重复
- API 对接重复
- 视觉和交互持续分叉
- 后续所有需求都要做两遍判断

### 处置原则
- `web/` 作为唯一主前端
- 根目录 `index.html` 视为历史原型
- 如需保留，只作为迁移参考；不再继续增强

## 4. Backend Responsibility Split

### 4.1 API Layer（`service/main.py`）
职责：
- 路由组织
- 请求参数校验
- 响应模型定义
- 调用业务模块

要求：
- 保持薄控制器，不在路由里塞业务逻辑

### 4.2 Case Domain
当前已有：
- `cases`
- `hypotheses`
- `timeline`
- `documents`

建议把这些明确视为一个统一案件域：

#### Case
案件主体，存：
- 标题
- 描述
- facts
- tags

#### Hypothesis
案件下的假设验证记录，存：
- 假设内容
- 状态
- 验证结果

#### Timeline
案件工作进展与事件记录

#### Documents
案件输出成果，当前以 JSON 文件存储

### 4.3 RAG Domain
职责：
- 检索法条与案例
- 组织 prompt
- 生成法律分析
- 生成文书草稿

建议保持现有分层：
- `rag.py`
- `faiss_store.py`
- `embed_utils.py`

但要把调用语义从“回答问题”提升为“支持案件工作流”。

## 5. Data Architecture

### 现状
当前数据层是混合式：
- SQLite：案件、假设、时间线
- 文件系统 JSON：documents
- FAISS：laws / cases vector index

### 结论
当前阶段可以接受这个混合架构，不必立即统一。

### 原因
- SQLite 适合结构化案件对象
- FAISS 是现有核心资产，不动
- Documents 目前是小规模草稿，放文件系统可接受

### 但需要约束
后续统一规则应是：
- **Case / Hypothesis / Timeline** → SQLite
- **Document Draft** → 短期文件存储，后续可迁 SQLite
- **检索语料** → FAISS + metadata

## 6. Core Interaction Flow

### 案件主流程
1. 创建 / 打开案件
2. 左侧录入案情与补充事实
3. 中间发起 Copilot 分析
4. 后端执行：检索法律 + 检索案例 + LLM 生成分析
5. 右侧生成文书草稿
6. 律师继续修改案情 / 提假设 / 再检索 / 更新文书

### 假设验证流程
1. 律师新增一个假设
2. 后端用假设 + case facts 做检索
3. 基于检索结果生成分析
4. 写回 hypothesis status + verification_result
5. 前端在中间推理区展示

### 文书生成流程
1. 右侧点击生成某类文书
2. 后端读取当前案件 facts
3. 调用 RAG / LLM 生成草稿
4. 保存到 document store
5. 前端可继续编辑、导出

## 7. Refactor Strategy

### A. 保留
- `service/main.py` 作为统一 API 入口
- `service/rag.py` / `service/faiss_store.py` / 索引资产
- `service/db.py` 的案件主表思路
- `service/hypothesis.py` / `service/documents.py` / `service/timeline.py` 这类领域拆分方向

### B. 重构
- `web/` 前端信息架构，要真正收口成三栏工作台
- 后端接口命名和组织，要围绕 case workflow 更一致
- 文书类型映射要从实现细节里抽象出来，不要继续出现 `accusation/defense/verdict` 这种错位命名

### C. 淘汰 / 冻结
- 根目录 `index.html`
- 任何继续把产品当成“大众法律问答页”的旧文案与页面逻辑
- 与当前律师工作台方向不一致的双实现代码

## 8. Proposed Module Boundaries

### Frontend modules
- `case-store`：当前案件状态
- `input-panel`：案情录入 / 案件列表
- `copilot-panel`：聊天、检索、引用、假设验证
- `output-panel`：文书生成与编辑
- `api-client`：统一请求层

### Backend modules
- `case_service`
- `chat_service`
- `hypothesis_service`
- `document_service`
- `timeline_service`
- `rag_service`

当前不一定要立即重命名全部 Python 文件，但架构上要先按这个边界思考。

## 9. Migration Path

### Phase A：收口前端入口
- 选 `web/` 为主
- 把三栏页面和案件流真正接到现有 API
- 停止维护旧 `index.html`

### Phase B：打通案件主闭环
- 创建案件
- 录入案情
- 聊天分析
- 假设验证
- 生成两份文书

### Phase C：修正领域命名和数据归档
- 文书类型命名改正
- documents 存储策略整理
- 为后续扩展留出清晰边界

## 10. Key Technical Decisions

1. **前端唯一入口**：`web/`
2. **产品主对象**：`case`
3. **后端主栈不换**：FastAPI + SQLite + FAISS
4. **允许替换式重构旧前端与错位模块**
5. **优先实现工作流闭环，而非继续做检索演示站**

---

**G2 请求审批**

如果你认可这个架构方向，我下一步进入 `P3/P4` 的实现规划与落地，具体会开始：
- 列出实际改造任务
- 决定哪些文件保留，哪些替换
- 开始进入实现阶段

可回复：
- `通过 G2`
- `拒绝 G2`
- `补充：...`
