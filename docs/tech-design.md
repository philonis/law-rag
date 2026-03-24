# 小律宝 · 技术设计文档

**版本：** v1.2
**日期：** 2026-03-24
**状态：** 草稿

---

## 一、变更日志

| 版本 | 日期 | 变更 |
|------|------|------|
| v1.0 | 2026-03-24 | 初稿 |
| v1.1 | 2026-03-24 | 对齐 UI 设计文档：配色系统、时间线、组件清单 |
| v1.2 | 2026-03-24 | Engineering Review 修改：分离 Hypothesis API、API 路径统一、错误处理、索引说明 |
| v1.3 | 2026-03-24 | LLM 改用 API+Key 外部接口；配置统一到 config.json |

---

## 二、系统架构

```
┌─────────────────────────────────────────────────────────┐
│                     前端（三栏工作台）                       │
│              Vue 3 + Vite + TailwindCSS                   │
│              本地运行（localhost:5173）                  │
└─────────────────────────┬───────────────────────────────┘
                           │ HTTP / WebSocket
                           ▼
┌─────────────────────────────────────────────────────────┐
│                   FastAPI 后端服务                         │
│                   localhost:8000                         │
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  Hypothesis  │  │  RAG 检索    │  │  文档生成    │ │
│  │  Manager     │  │  (FAISS)    │  │  (LLM)     │ │
│  │  (独立模块)  │  │             │  │              │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  Timeline    │  │  文档模板    │  │  案例详情    │ │
│  │  Manager    │  │  Templates  │  │  CaseDetail │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────┬───────────────────────────────┘
                           │
        ┌─────────────────┼─────────────────┐
        ▼                 ▼                 ▼
 ┌────────────┐  ┌──────────────┐  ┌──────────────┐
 │   SQLite   │  │  FAISS 索引   │  │  LLM API    │
 │ Case /     │  │ (law+case)  │  │ (one-api /  │
 │ Hypothesis │  │              │  │  DashScope)  │
 │ Timeline   │  └──────────────┘  └──────────────┘
 │ 元数据       │
 └────────────┘
```

**模块说明：**
- `Hypothesis Manager`：独立模块，调用 RAG 检索，不依赖 RAG 模块内部实现
- `RAG 检索`：专注向量检索，对外只暴露 `search(query, top_k)` 接口
- `Timeline Manager`：管理时间线条目
- `文档生成`：调用 LLM 生成文档草稿

---

## 三、设计系统（与 UI 文档对齐）

### 3.1 配色方案

```css
:root {
  --color-primary: #1a1a2e;   /* 深藏蓝 */
  --color-bg: #f8f9fa;        /* 浅灰白 */
  --color-card: #ffffff;       /* 纯白 */
  --color-accent: #2563eb;     /* 正蓝 */
  --color-muted: #64748b;     /* 灰蓝 */
  --color-success: #16a34a;   /* 绿 */
  --color-warning: #ea580c;    /* 橙 */
  --color-error: #dc2626;     /* 红 */
  --color-border: #e2e8f0;
}
```

### 3.2 布局规格

| 区域 | 宽度 | 说明 |
|------|------|------|
| 左侧 | 固定 280px | Case 列表 + 案情输入 + 时间线 |
| 中间 | 弹性 45% | Copilot 对话 + 案例卡片 + 假设列表 |
| 右侧 | 弹性 35%，最大 480px | 三份标准文档 |

### 3.3 响应式断点

| 断点 | 布局 |
|------|------|
| >1200px | 三栏并排 |
| 768-1200px | 左侧收为图标栏 64px |
| <768px | 提示"请使用电脑访问" |

---

## 四、数据模型

### 4.1 核心实体

```
Case（案件）
  ├── id (UUID)
  ├── name (案件名称)
  ├── stage (enum: intake/evidence/analysis/filing)
  ├── created_at
  └── updated_at

TimelineEntry（时间线条目）
  ├── id (UUID)
  ├── case_id (FK)
  ├── date (日期)
  ├── content (内容摘要)
  └── created_at

Hypothesis（假设）
  ├── id (UUID)
  ├── case_id (FK)
  ├── content (假设内容)
  ├── status (enum: pending/verified/falsified/uncertain)
  ├── verification_result (验证结论)
  ├── related_cases (相关案例列表)
  ├── created_at
  └── updated_at

Document（文档）
  ├── id (UUID)
  ├── case_id (FK)
  ├── type (enum: evidence_list/risk_report/risk_tips)
  ├── content (JSON string)
  ├── status (enum: draft/modified/sent)
  ├── created_at
  └── updated_at

Message（对话历史）
  ├── id (UUID)
  ├── case_id (FK)
  ├── role (enum: user/assistant)
  ├── content (文本)
  ├── sources (引用来源，JSON string)
  ├── confidence (enum: high/medium/low)
  └── created_at
```

### 4.2 Document 内容格式

```json
{
  "type": "evidence_list",
  "title": "证据需求清单（草稿）",
  "sections": [
    {"category": "物证", "items": ["被盗手机实物", "手机购买发票"]},
    {"category": "书证", "items": ["支付宝转账记录"]}
  ]
}
```

---

## 五、模块边界

### 5.1 Hypothesis Manager（独立模块）

**职责：**管理假设的创建、验证、状态更新

**调用关系：**
```
Hypothesis Manager
    │ 调用
    ▼
RAG 检索模块.search(query, top_k)
    │
    ▼
返回：Top-K 案例列表
    │
    ▼
LLM 验证假设
    │
    ▼
更新 Hypothesis 状态
```

**不对外暴露 RAG 内部实现。**

### 5.2 RAG 检索模块（独立模块）

**职责：**向量检索，对外只暴露 `search(query, top_k)` 接口

**不管理 Hypothesis、Timeline 等业务数据。**

---

## 六、RAG 检索流程

```
用户案情描述 / 假设
        │
        ▼
Embedding 模型（text2vec-base-chinese, 768维, MPS加速）
        │
        ▼
向量检索（FAISS IndexFlatIP）
        │                    │
        ▼                    ▼
Top-K 相似案例          Top-K 相关法条
(case.index)           (law.index)
        │
        ▼
组装 Prompt（案情 + 案例 + 法条）
        │
        ▼
LLM 生成回答（来源 + 置信度标注）
        │
        ▼
返回：回答 + 来源引用 + 置信度
```

### 6.1 索引规模与性能

| 索引 | 规模 | 文件大小估算 |
|------|------|-------------|
| law.index | 1473部 / ~5万chunk | ~150MB |
| case.index | ~90万条 | ~2.4GB |

**检索延迟：** FAISS IndexFlatIP 扫描 ~90万条，约 500ms-2000ms（取决于硬件）

### 6.2 元数据说明

- `law_meta.json`：JSON 数组，已完整加载到内存
- `case_meta.json`：JSON Lines 格式（每行一个 JSON），用于展示案例详情
- **case_meta.json 预估大小：** 90万行 × ~500字节/行 ≈ **450MB+**，读取时需分页/懒加载

---

## 七、API 设计

### 7.1 设计原则

- Collection 资源：`/api/cases`（复数）
- Member 资源：`/api/cases/{id}`（单数）
- Sub-collection：`/api/cases/{id}/messages`
- Action 动词：`/api/cases/{id}/chat`（特例）

### 7.2 核心接口

**Case 管理**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/cases` | 列出所有 Case |
| POST | `/api/cases` | 创建新 Case |
| GET | `/api/cases/{id}` | 获取 Case 详情 |
| PUT | `/api/cases/{id}` | 更新 Case |
| DELETE | `/api/cases/{id}` | 删除 Case |

**时间线**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/cases/{id}/timeline` | 获取时间线列表 |
| POST | `/api/cases/{id}/timeline` | 添加时间线条目 |
| DELETE | `/api/timeline/{id}` | 删除时间线条目 |

**对话**

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/cases/{id}/chat` | 发送消息，获取 Copilot 回答 |
| GET | `/api/cases/{id}/messages` | 获取对话历史 |

**案情分析**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/cases/{id}/analysis` | 获取案情初步分析（不创建对话）|

**假设验证**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/cases/{id}/hypotheses` | 获取假设列表 |
| POST | `/api/cases/{id}/hypotheses` | 添加假设 |
| POST | `/api/hypotheses/{id}/verify` | 验证假设（调用 RAG + LLM）|
| PATCH | `/api/hypotheses/{id}` | 更新假设（修改内容/状态）|
| DELETE | `/api/hypotheses/{id}` | 删除假设 |

**文档**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/cases/{id}/documents` | 获取文档列表 |
| POST | `/api/cases/{id}/documents/generate` | 生成全部三份文档 |
| POST | `/api/cases/{id}/documents/generate/{type}` | 生成指定类型文档 |
| PUT | `/api/documents/{id}` | 更新文档内容 |
| DELETE | `/api/documents/{id}` | 删除文档 |
| GET | `/api/documents/{id}/export` | 导出 Word（python-docx）|

**案例**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/cases/detail/{case_id}` | 获取案例详情（CAIL 数据，需分页）|

**系统**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/indexes/status` | 索引状态 + 记录数 |

### 7.3 Chat 请求体

```json
// POST /api/cases/{id}/chat
{
  "message": "对方趁我不注意拿走了我的手机"
}
```

### 7.4 Chat 响应体

```json
{
  "answer": "根据相似案例分析...",
  "legal_analysis": {
    "定性": "盗窃罪",
    "量刑范围": "3年以下",
    "置信度": "high"
  },
  "sources": [
    {
      "type": "case",
      "case_id": "CAIL-2023-xxxxx",
      "fact": "案情摘要...",
      "result": "判决结果...",
      "similarity": 0.82,
      "confidence": "high"
    }
  ],
  "progress": {
    "retrieved_cases": 72341,
    "total_cases": 900000
  }
}
```

### 7.5 假设验证请求体

```json
// POST /api/hypotheses/{id}/verify
{
  "message": "如果对方有监控录像"
}
```

**响应：** 同 Chat 响应体，包含假设验证结果。

---

## 八、错误处理

### 8.1 LLM 不可用

```json
// GET /api/health
{
  "status": "degraded",
  "llm": "unavailable",
  "message": "LLM 服务未配置，请检查 one-api 或 DashScope 配置"
}
```

**API 响应：** 返回友好的错误信息，而非 500 堆栈。

### 8.2 FAISS 索引不存在

**API 响应：**
```json
{
  "error": "index_not_ready",
  "message": "案例索引正在构建中，请稍后再试",
  "status": "case_index_building"
}
```

### 8.3 索引构建中

**GET /api/indexes/status**
```json
{
  "law_index": {"loaded": true, "records": 50000},
  "case_index": {"loaded": false, "status": "building", "progress": 45}
}
```

---

## 九、前端架构

### 9.1 组件结构

```
src/
├── components/
│   ├── layout/
│   │   ├── ThreeColumnLayout.vue
│   │   └── WelcomeGuide.vue
│   ├── left/
│   │   ├── LeftPanel.vue
│   │   ├── CaseList.vue
│   │   ├── CaseCard.vue
│   │   ├── CaseInput.vue
│   │   ├── Timeline.vue
│   │   └── TimelineEntry.vue
│   ├── center/
│   │   ├── CenterPanel.vue
│   │   ├── ChatWindow.vue
│   │   ├── ChatMessage.vue
│   │   ├── ChatInput.vue
│   │   ├── CaseCards.vue
│   │   ├── CaseCard.vue
│   │   ├── SourceHighlight.vue
│   │   ├── HypothesisList.vue
│   │   ├── HypothesisCard.vue
│   │   └── LoadingIndicator.vue
│   ├── right/
│   │   ├── RightPanel.vue
│   │   ├── DocumentTabs.vue
│   │   ├── DocumentEditor.vue
│   │   ├── EvidenceListDoc.vue
│   │   ├── RiskReportDoc.vue
│   │   ├── RiskTipsDoc.vue
│   │   └── DocumentActions.vue
│   └── common/
│       ├── Modal.vue
│       ├── Button.vue
│       └── Tooltip.vue
├── stores/
│   ├── caseStore.ts
│   ├── chatStore.ts
│   ├── hypothesisStore.ts
│   └── documentStore.ts
├── services/
│   └── api.ts
└── styles/
    └── tokens.css
```

### 9.2 组件状态对照

| 组件 | 状态 | 视觉 |
|------|------|------|
| CaseList | 空 | "创建第一个案件" |
| ChatWindow | 空 | 欢迎语 |
| ChatWindow | 加载中 | 打字效果 + 进度 |
| DocumentTabs | 无文档 | 引导提示 |
| DocumentTabs | 已修改 | Tab 图标蓝色 |

---

## 十、技术选型

| 组件 | 选型 | 说明 |
|------|------|------|
| 前端框架 | Vue 3 + Vite | 轻量，本地开发快 |
| UI 样式 | TailwindCSS | 快速构建 |
| 状态管理 | Pinia | Vue 3 官方推荐 |
| 后端 | FastAPI (Python) | RAG 核心 |
| 数据库 | SQLite | MVP 本地，不需要 PostgreSQL |
| 向量库 | FAISS | 本地向量检索 |
| Embedding | shibing624/text2vec-base-chinese | 768维，MPS 加速 |
| Embedding（后续） | 法律数据微调 | 1000条标注数据即可 |
| LLM | one-api / DashScope | 统一接口 |
| 文档编辑 | tiptap / quill | MVP 富文本编辑 |
| 文档导出 | python-docx | 后端生成 .docx |
| 文档编辑（扩展） | OnlyOffice | Docker 自建，替换富文本组件 |

---

## 十一、本地开发环境

### 11.1 依赖

```bash
# Python
fastapi
uvicorn
faiss-cpu
sentence-transformers
httpx
pydantic-settings
python-docx

# Node.js
node >= 18
vue@3
vite
tailwindcss
pinia
@vueuse/core
@tiptap/vue-3  # 富文本编辑
```

### 11.2 启动命令

```bash
# 后端
cd ~/projects/law-rag
source .venv/bin/activate
python -m uvicorn service.main:app --reload --port 8000

# 前端
cd ~/projects/law-rag/web
npm install && npm run dev
```

### 11.3 目录结构

```
~/projects/law-rag/
├── service/              # FastAPI 后端
│   ├── main.py
│   ├── rag.py           # RAG 检索（独立接口）
│   ├── hypothesis.py     # Hypothesis Manager（独立）
│   ├── timeline.py       # Timeline Manager
│   ├── documents.py     # 文档生成
│   ├── faiss_store.py
│   ├── config.py
│   └── templates/       # 文档模板
├── scripts/
│   ├── build_case_index.py
│   └── embed_utils.py
├── data/
│   ├── indexes/         # FAISS 索引
│   └── laws/
├── web/                # 前端
│   └── src/
└── docs/
```

---

## 十二、索引构建现状

| 索引 | 状态 | 规模 | 路径 |
|------|------|------|------|
| law.index | ✅ 已就绪 | 1473部 / ~5万chunk | `data/indexes/law.index` |
| case.index | 🔄 重建中 | ~90万条 | `data/indexes/case.index` |

---

## 十三、待完成项

### P0

- [ ] case.index 重建完成
- [ ] LLM 接口接入（one-api / DashScope）
- [ ] hypothesis.py 独立模块（调用 RAG）
- [ ] `/api/cases/{id}/chat` 接入 LLM
- [ ] `/api/hypotheses/{id}/verify` 假设验证 API
- [ ] `/api/cases/{id}/documents/generate` 文档生成
- [ ] 三栏前端基础布局
- [ ] Case 列表 + ChatWindow

### P1

- [ ] Timeline 模块
- [ ] DocumentTabs + 富文本编辑（tiptap）
- [ ] Word 导出（python-docx）
- [ ] 来源引用悬停卡片
- [ ] 案例详情分页加载
- [ ] `/api/indexes/status` 索引状态 API
- [ ] 错误处理（LLM 不可用 / 索引构建中）

### P2

- [ ] WebSocket 流式输出
- [ ] OnlyOffice 集成（Docker）
- [ ] 响应式布局（平板）
- [ ] Embedding 模型法律数据微调

---

*技术设计文档 v1.2，与 PRD v1.1 / UI Design v1.0 对齐。*
