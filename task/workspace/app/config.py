"""运行配置与业务常量。

运营时区固定为 UTC+08:00（Asia/Shanghai，无夏令时）：
预约的展示、按日筛选、月度结算与 CSV 导出都按运营时区的自然日计算。
"""
from __future__ import annotations

import os
from datetime import timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# 运营时区：UTC+08:00（Asia/Shanghai，无夏令时）
BUSINESS_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")
BUSINESS_TZ_NAME = "Asia/Shanghai"

# 预约时长限制（分钟）
MIN_DURATION_MINUTES = 30
MAX_DURATION_MINUTES = 7 * 24 * 60

# 列表分页
DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 100

# 客户名称长度上限
MAX_CUSTOMER_NAME_LENGTH = 40


def db_path() -> Path:
    """SQLite 数据库路径，可用环境变量 APP_DB_PATH 覆盖。"""
    return Path(os.environ.get("APP_DB_PATH", str(BASE_DIR / "data" / "spacebook.db")))


def seed_path() -> Path:
    """初始数据文件路径，可用环境变量 APP_SEED_FILE 覆盖。"""
    return Path(os.environ.get("APP_SEED_FILE", str(BASE_DIR / "data" / "seed.json")))
