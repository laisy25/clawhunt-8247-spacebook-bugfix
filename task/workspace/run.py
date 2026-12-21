"""启动脚本：python run.py

环境变量：
- PORT       监听端口，默认 8000
- APP_HOST   监听地址，默认 127.0.0.1
- APP_DB_PATH    SQLite 数据库文件路径，默认 data/spacebook.db
- APP_SEED_FILE  初始数据 JSON 路径，默认 data/seed.json（数据库为空时导入）
"""
from __future__ import annotations

import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=os.environ.get("APP_HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        log_level=os.environ.get("APP_LOG_LEVEL", "warning"),
    )
