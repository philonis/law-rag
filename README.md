# 法律问答 RAG 系统

一个面向律师工作流的 MVP：左侧录入案件事实与假设，中间进行 Copilot 式法律分析，右侧生成标准文书与维护案件时间线。

## 当前 MVP 闭环

- 案件创建、切换、案情保存
- Copilot 对话分析（基于 `/api/cases/{id}/chat`）
- 假设创建、验证、删除
- 文书生成、编辑、导出 Word
- 案件时间线新增、查看、删除

## 项目结构

- `service/`：FastAPI 后端、RAG 检索、案件/文书/假设/时间线能力
- `web/`：Vite + React 前端工作台
- `docs/`：PRD、设计与规划文档
- `requirements.txt`：后端 Python 依赖

## 本地运行

### 1) 安装后端依赖

```bash
cd ~/projects/law-rag
python3 -m pip install -r requirements.txt
```

可选快速验证：

```bash
cd ~/projects/law-rag
python3 -c "from service.main import app; print('ok')"
```

### 2) 启动后端

```bash
cd ~/projects/law-rag
python3 -m uvicorn service.main:app --reload --port 8000
```

默认监听 `http://localhost:8000`。

### 3) 启动前端

```bash
cd ~/projects/law-rag/web
npm install
npm run dev
```

默认前端地址：`http://localhost:5173`

Vite 已配置将 `/api` 代理到 `http://localhost:8000`。

## 前后端入口说明

- 前端唯一入口：`web/index.html`
- 根目录 `index.html` 已废弃，仅作为占位提示，不再作为运行入口
- 后端根路由 `/` 只返回 `web/index.html`

## 联调建议清单

启动前后端后，按以下顺序验证：

1. 打开工作台，确认三栏布局正常显示
2. 新建案件并保存案情
3. 在中栏发起 Copilot 对话，确认返回法律分析
4. 新增一个假设并执行验证
5. 在右栏生成“证据需求/风险评估/风险提示”文书
6. 编辑一份文书并测试 Word 导出
7. 新增、删除时间线事件

## 常见问题

### `ModuleNotFoundError`

说明本机尚未安装后端依赖，请执行：

```bash
python3 -m pip install -r requirements.txt
```

### 前端能打开但接口报错

优先检查：

- 后端是否已启动在 `8000` 端口
- `web/vite.config.js` 代理是否仍指向 `http://localhost:8000`
- Python 依赖和索引文件是否准备齐全

## 参考文档

- `docs/PRD.md`
- `.project/context/01-requirements.md`
- `.project/context/02-architecture.md`

## 免责声明

本系统提供的 AI 输出仅供研究、学习与办案辅助参考，不构成正式法律意见。关键判断请由执业律师复核。
