# 使用官方轻量级 Python 镜像
FROM python:3.12-slim

# 设置工作目录
WORKDIR /app

# 设置环境变量，防止 Python 写 .pyc 文件，并强制 stdout 无缓冲
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 1. 安装强大的底层构建工具 uv
RUN pip install --no-cache-dir uv

# 2. 拷贝依赖描述文件 (注意：由于使用 uv，我们不需要 requirements.txt)
# 将 pyproject.toml 和 uv.lock 拷贝到容器内
COPY pyproject.toml uv.lock ./

# 3. 使用 uv 安装所有依赖到系统环境 (不使用虚拟环境，因为容器本身就是隔离的)
RUN uv pip install --system -r pyproject.toml

# 4. 拷贝你的 FastAPI 业务代码
# 这一步会把你本地的 app 目录拷贝到容器的 /app/app 里
COPY ./app ./app

# 5. 拷贝 Alembic 相关文件
COPY ./alembic ./alembic
COPY ./alembic.ini ./alembic.ini
COPY ./scripts ./scripts

# 暴露 8000 端口给 ALB 访问
EXPOSE 8000

# 5. 启动 FastAPI 服务
# 假设你的 FastAPI 实例对象叫 app，在 app/main.py 文件里
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
