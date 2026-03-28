# 小律宝 · 技术设计文档

**版本：** v1.4
**日期：** 2026-03-25
**状态：** 进行中

---

## 一、变更日志

| 版本 | 日期 | 变更 |
|------|------|------|
| v1.0 | 2026-03-24 | 初稿 |
| v1.1 | 2026-03-24 | 对齐 UI 设计文档：配色系统、时间线、组件清单 |
| v1.2 | 2026-03-24 | Engineering Review 修改：分离 Hypothesis API、API 路径统一、错误处理、索引说明 |
| v1.3 | 2026-03-24 | LLM 改用 API+Key 外部接口；配置统一到 config.json |
| v1.4 | 2026-03-25 | 模块分离完成（hypothesis/timeline/documents 独立 Manager）；前端 API 对接完成（Timeline/假设验证/文书生成）；Word 导出完成（python-docx）；API Base URL 改为 window.location.origin |

---

## 二、系统架构

```
┌─────────────────────────────────────────────────────────┐
│                     前端（三栏工作台）                       │
│              Vue 3 CDN（无构建依赖） + Tailwind CSS CDN     │
│              访问：http://localhost:8000（后端 serve）       │
└─────────────────────────┬───────────────────────────────┘
                           │ HTTP（同源）
                           ▼
┌─────────────────────────────────────────────────────────┐
│                   FastAPI 后端服务                         │
│                   localhost:8000                         │
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  Hypothesis  │  │  RAG 检索    │  │  文档生成    │ │
│  │  Manager     │  │  (FAISS)     │  │  (LLM)       │ │
│  │  (独立模块)  │  │  search()    │  │  python-docx │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  Timeline    │  │  文档模板    │  │  案例详情    │ │
│  │  Manager     │  │  (本地 JSON) │  │              │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
└─────────────────────────┬───────────────────────────────┘
                           │
        ┌─────────────────┼─────────────────┐
        ▼                 ▼                 ▼
 ┌────────────┐  ┌──────────────┐  ┌──────────────┐
 │   SQLite   │  │  FAISS 索引   │  │  LLM API    │
 │ Case /     │  │ (law+case)  │  │ (MiniMax)   │
 │ Hypothesis │  │              │  │              │
 │ Timeline   │  └──────────────┘  └──────────────┘
 │ 元数据       │
 └────────────┘
```

**模块说明：**
- `HypothesisManager`：独立模块，调用 `rag.search()` 做假设验证
- `TimelineManager`：独立模块，管理时间线条目
- `DocumentManager`：独立模块，调用 LLM 生成文书，python-docx 导出
- `RAG 检索`：对外暴露 `search(query)` 接口，返回 law + case 检索结果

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
  ├── title (案件名称)
  ├── description (描述)
  ├── facts (案情描述)
  ├── tags (标签)
  ├── created_at
  └── updated_at

TimelineEntry（时间线条目）
  ├── id (UUID)
  ├── case_id (FK)
  ├── content (内容摘要)
  ├── date (日期)
  └── created_at

Hypothesis（假设）
  ├── id (UUID)
  ├── case_id (FK)
  ├── content (假设内容)
  ├── description (描述)
  ├── status (enum: pending/verified/falsified/uncertain)
  ├── verification_result (验证结论 JSON)
  ├── created_at
  └── updated_at

Document（文档）
  ├── id (UUID)
  ├── case_id (FK)
  ├── type (enum: accusation/defense/verdict)
  ├── title (文书标题)
  ├── content (文书内容)
  ├── generated_at
  └── updated_at
```

### 4.2 Document 内容格式

```json
{
  "id": "uuid",
  "case_id": "uuid",
  "type": "accusation",
  "title": "证据需求清单",
  "content": "1. 物证...",
  "generated_at": "2026-03-25T...",
  "updated_at": "2026-03-25T..."
}
```

### 4.3 Document 类型映射

| type | 名称 | 说明 |
|------|------|------|
| accusation | 证据需求清单 | 基于案情的证据需求 |
| defense | 风险评估报告 | 诉讼风险分析 |
| verdict | 诉讼风险提示 | 给当事人的注意事项 |

---

## 五、模块边界

### 5.1 HypothesisManager

**文件：** `service/hypothesis.py`

**职责：**管理假设的创建、验证、状态更新

**公开方法：**
- `create(case_id, content, description)` → Hypothesis
- `list_for_case(case_id)` → List[Hypothesis]
- `update(hyp_id, updates)` → Hypothesis
- `delete(hyp_id)` → bool
- `verify(hyp_id, context)` → VerificationResult（async）

**调用关系：**
```
HypothesisManager.verify(hyp_id)
    │
    ├── rag_engine.search(query) → 获取 law + case 检索结果
    │
    ├── rag_engine.answer(full_prompt) → LLM 验证分析
    │
    └── db.db_update_hypothesis() → 持久化结果
```

### 5.2 TimelineManager

**文件：** `service/timeline.py`

**职责：**管理时间线条目

**公开方法：**
- `create(case_id, content, date)` → TimelineEntry
- `list_for_case(case_id)` → List[TimelineEntry]
- `delete(entry_id)` → bool

### 5.3 DocumentManager

**文件：** `service/documents.py`

**职责：**文书生成、查询、更新、导出

**公开方法：**
- `generate(case_id, document_type)` → List[Document]（async）
- `get_for_case(case_id)` → List[Document]
- `update(doc_id, updates)` → Document
- `export_word(doc_id)` → Path

**文书生成逻辑：**
```
DocumentManager.generate(case_id)
    │
    ├── 加载案情 facts
    │
    ├── 构造三类 prompt（accusation/defense/verdict）
    │
    ├── rag_engine.answer(prompt) → LLM 生成文书内容
    │
    └── 持久化到 data/documents/{case_id}.json
```

### 5.4 RAG 模块

**文件：** `service/rag.py`

**公开方法：**
- `search(query, user_type)` → {laws, cases, law_chunks, case_chunks}
- `answer(question, user_type, conversation_id)` → {answer, sources, related_cases}（async）

---

## 六、API 安全

### 6.1 当前状态

**当前为明文 HTTP，无重放攻击防护。**

MVP 阶段在本地运行，风险可控。生产部署必须加固。

### 6.2 传输层（HTTPS）

生产环境通过 Nginx/Caddy 反向代理启用 HTTPS（TLS 1.2+）。

### 6.3 请求签名 + 时间戳（推荐实现）

**原理：** 每个请求携带签名，服务端验证时间窗口和 nonce。

**请求头：**
```
X-Timestamp: 1743000000        # Unix 秒时间戳
X-Nonce: random-uuid           # 一次性随机数
X-Signature: HMAC-SHA256(timestamp + nonce + body, secret_key)
```

**服务端验证：**
1. 检查 `X-Timestamp` 在 ±5 分钟内（防重放）
2. 检查 `X-Nonce` 未被使用（防重放）
3. 验证 `X-Signature` 正确（防篡改）

**实现方式：**
- 存 nonce：Redis（生产）或内存 dict（单机 MVP）
- 签名密钥：环境变量 `API_SIGNING_KEY`

### 6.4 JWT 短期令牌（未来扩展）

用户认证后下发短效 Token（15 分钟），携带于 `Authorization: Bearer <token>`。

---

## 七、API 设计

### 7.1 设计原则

- Collection 资源：`/api/cases`（复数）
- Member 资源：`/api/cases/{id}`（单数）
- Sub-collection：`/api/cases/{id}/hypotheses`、`/api/cases/{id}/timeline`
- Action 动词：`/api/cases/{id}/chat`、`/api/hypotheses/{id}/verify`

### 7.2 核心接口（已实现）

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
| POST | `/api/chat` | 通用法律问答 |

**假设验证**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/cases/{id}/hypotheses` | 获取假设列表 |
| POST | `/api/cases/{id}/hypotheses` | 添加假设 |
| PUT | `/api/hypotheses/{id}` | 更新假设 |
| DELETE | `/api/hypotheses/{id}` | 删除假设 |
| POST | `/api/hypotheses/{id}/verify` | 验证假设（调用 RAG + LLM）|

**文档**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/cases/{id}/documents` | 获取文档列表 |
| POST | `/api/cases/{id}/documents/generate` | 生成全部三份文档 |
| PUT | `/api/documents/{id}` | 更新文档 |
| GET | `/api/documents/{id}/export` | 导出 Word（.docx）|

**系统**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/indexes/status` | 索引状态 |

**法律库**

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/laws` | 法律列表 |
| GET | `/api/laws/{title}` | 法律详情 |

### 7.3 Chat 请求体

```json
// POST /api/cases/{id}/chat
{
  "question": "对方趁我不注意拿走了我的手机",
  "user_type": "lawyer",
  "conversation_id": "可选"
}
```

### 7.4 Chat 响应体

```json
{
  "answer": "根据相似案例分析...",
  "sources": [...],
  "related_cases": [...],
  "conversation_id": "uuid",
  "elapsed_seconds": 1.23
}
```

---

## 八、错误处理

### 8.1 LLM 不可用

```json
// GET /api/health
{
  "status": "degraded",
  "llm_available": false,
  "indexes_loaded": {"law": true, "case": true}
}
```

### 8.2 索引未加载

```json
{
  "error": "index_not_ready",
  "message": "案例索引未加载"
}
```

---

## 九、前端架构

### 9.1 组件结构

**实际文件：** `index.html`（Vue 3 CDN 单文件，无构建依赖）

**技术栈：**
- Vue 3（CDN prod）
- Tailwind CSS（CDN）
- 无构建工具、无 npm

**目录结构：**
```
web/                          # ⚠️ 未使用（React 旧项目）
index.html                    # ✅ 当前使用的主前端（Vue3 CDN）
vendor/                       # 备用的 React 库文件
```

### 9.2 API 对接现状

| 功能 | 前端状态 | 后端 API |
|------|---------|---------|
| 案件列表 | ✅ 对接完成 | GET /api/cases |
| 创建案件 | ✅ 对接完成 | POST /api/cases |
| 选择案件 | ✅ 对接完成 | GET /api/cases/{id} |
| 保存案情 | ✅ 对接完成 | PUT /api/cases/{id} |
| 开始分析（Chat） | ✅ 对接完成 | POST /api/cases/{id}/chat |
| 假设列表 | ✅ 对接完成 | GET /api/cases/{id}/hypotheses |
| 添加假设 | ✅ 对接完成 | POST /api/cases/{id}/hypotheses |
| 验证假设 | ✅ 对接完成 | POST /api/hypotheses/{id}/verify |
| 时间线加载 | ✅ 对接完成 | GET /api/cases/{id}/timeline |
| 添加时间线 | ✅ 对接完成 | POST /api/cases/{id}/timeline |
| 删除时间线 | ✅ 对接完成 | DELETE /api/timeline/{id} |
| 生成文书 | ✅ 对接完成 | POST /api/cases/{id}/documents/generate |
| Word 导出 | ✅ 对接完成 | GET /api/documents/{id}/export |

**API_BASE：** `window.location.origin + '/api'`（相对路径，同源）

---

## 十、技术选型

| 组件 | 选型 | 说明 |
|------|------|------|
| 前端框架 | Vue 3 CDN | 无构建依赖，单文件 |
| 后端 | FastAPI (Python) | RAG 核心 |
| 数据库 | SQLite | MVP 本地 |
| 向量库 | FAISS | 本地向量检索 |
| Embedding | shibing624/text2vec-base-chinese | 768维，MPS 加速 |
| LLM | MiniMax-M2.5 | API Base: api.minimaxi.com |
| 文档导出 | python-docx | Word .docx 生成 |
| API 密钥 | 环境变量 | MINIMAX_API_KEY |

---

## 十一、本地开发环境

### 11.1 依赖

```bash
# Python
fastapi>=0.109.0
uvicorn>=0.27.0
faiss-cpu>=1.7.4
sentence-transformers>=2.2.2
httpx
pydantic>=2.0.0
pydantic-settings
python-docx>=1.1.2

# Node.js（前端构建工具，非必需）
node >= 18
```

### 11.2 启动命令

```bash
cd ~/projects/law-rag

# 设置 API Key
export MINIMAX_API_KEY="你的key"

# 启动后端
HF_HUB_OFFLINE=1 .venv/bin/python -m uvicorn service.main:app --reload --port 8000

# 访问
open http://localhost:8000
```

### 11.3 目录结构

```
~/projects/law-rag/
├── index.html              # Vue3 前端（主）
├── web/                    # ⚠️ React 旧项目（未使用）
├── vendor/                 # 备用 React 库
├── service/
│   ├── main.py           # FastAPI 路由层
│   ├── rag.py            # RAG 引擎
│   ├── hypothesis.py       # HypothesisManager ✅
│   ├── timeline.py         # TimelineManager ✅
│   ├── documents.py       # DocumentManager ✅
│   ├── faiss_store.py
│   ├── db.py
│   └── config.py
├── scripts/
│   ├── build_case_index.py
│   ├── build_law_index.py
│   └── embed_utils.py
├── data/
│   ├── indexes/
│   │   ├── law.index     ✅ 48,951 chunks
│   │   └── case.index    ✅ 853,238 条
│   ├── documents/        # 文书存储
│   ├── exports/           # Word 导出目录
│   ├── laws/             # 法规原文 .md
│   └── xiaolvbao.db      # SQLite
├── docs/
└── config.json           # ⚠️ 已加入 .gitignore
```

---

## 十二、索引现状

| 索引 | 状态 | 规模 | 路径 |
|------|------|------|------|
| law.index | ✅ 已就绪 | 48,951 chunks | `data/indexes/law.index` |
| case.index | ✅ 已就绪 | 853,238 条 | `data/indexes/case.index` |

---

## 十三、待完成项

### P0（已完成 ✅）

- [x] law.index / case.index 索引构建
- [x] LLM 接口接入（MiniMax-M2.5）
- [x] hypothesis.py 独立模块
- [x] `/api/cases/{id}/chat` 接入 LLM
- [x] `/api/hypotheses/{id}/verify` 假设验证 API
- [x] `/api/cases/{id}/documents/generate` 文档生成
- [x] 前端三栏基础布局（Vue3 CDN）
- [x] Case 列表 + ChatWindow
- [x] Timeline 前端对接
- [x] Word 导出（python-docx）

### P1（进行中）

- [ ] 前端富文本编辑（tiptap / Quill）
- [ ] OnlyOffice 集成（Docker）
- [ ] WebSocket 流式输出
- [ ] 来源引用悬停卡片

### P2（未来）

- [ ] API 安全：请求签名 + 时间戳（防重放攻击）
- [ ] 用户认证 + JWT
- [ ] Embedding 模型法律数据微调
- [ ] 响应式布局（平板）
- [ ] 云端部署（Docker Compose / K8s）

---

## 十四、安全说明

当前 MVP 前后端通信为明文 HTTP（本地 localhost），存在以下风险：

| 风险 | 等级 | 说明 |
|------|------|------|
| 重放攻击 | 中 | 攻击者截获请求可重放 |
| 中间人窃听 | 低 | 本地 localhost 攻击面小 |
| 请求篡改 | 中 | 无签名验证 |

**生产环境必须实现：**
1. HTTPS 传输加密
2. 请求签名 + 时间戳 + nonce（防重放）
3. 用户认证（JWT）

---

*技术设计文档 v1.4，与 PRD v1.1 / UI Design v1.0 对齐。*
