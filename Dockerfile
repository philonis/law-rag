FROM python:3.11-slim

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    git \
    wget \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 下载 embedding 模型（首次构建时下载，约 400MB）
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('shibing624/text2vec-base-chinese')"

# 复制项目文件
COPY . .

# 创建索引目录
RUN mkdir -p /app/data/indexes

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "service.main:app", "--host", "0.0.0.0", "--port", "8000"]
