"""verifier 的 pytest 夹具：启动被测提交的独立服务实例、提供 HTTP 客户端与浏览器。

约定：
- 被测提交目录由环境变量 VERIFIER_SUBMISSION_DIR 指定（由 run_verifier.py 或手动运行时设置）。
- 每个测试模块使用独立的临时 SQLite 与 verifier 自带的种子文件（verifier/data/ 或运行时生成），
  不读取 workspace 的演示种子文件；把演示数据写死的实现会被属性/性能/E2E 与动态写入用例拦下。
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest

VERIFIER_DIR = Path(__file__).resolve().parent
DATA_DIR = VERIFIER_DIR / "data"
if str(VERIFIER_DIR) not in sys.path:
    sys.path.insert(0, str(VERIFIER_DIR))

SUBMISSION_DIR = Path(os.environ.get("VERIFIER_SUBMISSION_DIR", "")).resolve()
ARTIFACT_DIR = Path(os.environ["VERIFIER_ARTIFACT_DIR"]).resolve() if os.environ.get("VERIFIER_ARTIFACT_DIR") else None


def load_seed(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@dataclass
class ServerHandle:
    name: str
    url: str
    proc: subprocess.Popen
    tmpdir: Path
    log_path: Path
    log_file: Any
    _closed: bool = False

    def client(self, timeout: float = 20.0) -> httpx.Client:
        # trust_env=False：本机回环请求不走环境代理（代理/NO_PROXY 配置可能干扰 127.0.0.1 访问）
        return httpx.Client(base_url=self.url, timeout=timeout, trust_env=False)

    def logs(self) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
        except OSError:
            return ""

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                try:
                    self.proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        try:
            self.log_file.close()
        except Exception:
            pass


def start_server(seed: dict | Path, name: str = "server") -> ServerHandle:
    """以子进程方式启动被测提交的 `python run.py`（黑盒，不 import 被测代码）。"""
    if not SUBMISSION_DIR.exists():
        raise RuntimeError(f"被测提交目录不存在：{SUBMISSION_DIR}")
    if not (SUBMISSION_DIR / "run.py").exists():
        raise RuntimeError(f"被测提交缺少启动入口 run.py：{SUBMISSION_DIR / 'run.py'}")
    tmpdir = Path(tempfile.mkdtemp(prefix=f"spacebook-{name}-"))
    if isinstance(seed, dict):
        seed_file = tmpdir / "seed.json"
        seed_file.write_text(json.dumps(seed, ensure_ascii=False), encoding="utf-8")
    else:
        seed_file = Path(seed)
    port = _free_port()
    env = os.environ.copy()
    env.update(
        {
            "PORT": str(port),
            "APP_HOST": "127.0.0.1",
            "APP_DB_PATH": str(tmpdir / "spacebook.db"),
            "APP_SEED_FILE": str(seed_file),
            "APP_LOG_LEVEL": "warning",
            "PYTHONUNBUFFERED": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    log_path = tmpdir / "server.log"
    log_file = open(log_path, "wb")
    proc = subprocess.Popen(
        [sys.executable, "run.py"],
        cwd=str(SUBMISSION_DIR),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 40
    last_error = ""
    while time.time() < deadline:
        if proc.poll() is not None:
            log_file.flush()
            raise RuntimeError(
                f"被测服务启动失败（exit {proc.returncode}）：\n"
                + log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
            )
        try:
            resp = httpx.get(url + "/api/health", timeout=1.0, trust_env=False)
            if resp.status_code == 200:
                return ServerHandle(
                    name=name, url=url, proc=proc, tmpdir=tmpdir, log_path=log_path, log_file=log_file
                )
        except Exception as exc:  # 服务尚未就绪
            last_error = str(exc)
            time.sleep(0.15)
    proc.kill()
    log_file.flush()
    raise RuntimeError(
        f"被测服务 40 秒内未就绪（{last_error}）：\n"
        + log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
    )


@pytest.fixture(scope="session")
def server_factory():
    handles: list[ServerHandle] = []

    def _start(seed: dict | Path, name: str = "server") -> ServerHandle:
        handle = start_server(seed, name)
        handles.append(handle)
        return handle

    yield _start
    for handle in handles:
        handle.close()


# ---- 各测试模块独立的被测服务（每个模块一份全新数据库） -------------------------

@pytest.fixture(scope="module")
def api_server(server_factory):
    return server_factory(load_seed("seed_api.json"), "api")


@pytest.fixture(scope="module")
def api_client(api_server):
    with api_server.client() as client:
        yield client


@pytest.fixture(scope="module")
def e2e_server(server_factory):
    return server_factory(load_seed("seed_e2e.json"), "e2e")


@pytest.fixture(scope="module")
def e2e_seed() -> dict:
    return load_seed("seed_e2e.json")


@pytest.fixture(scope="module")
def property_seed_data():
    from data.generators import property_seed

    return property_seed()


@pytest.fixture(scope="module")
def property_server(server_factory, property_seed_data):
    return server_factory(property_seed_data, "property")


@pytest.fixture(scope="module")
def property_client(property_server):
    with property_server.client() as client:
        yield client


@pytest.fixture(scope="module")
def property_mutation_server(server_factory, property_seed_data):
    """独立实例：供动态写入用例使用，避免污染只读属性对照用例的数据库。"""
    return server_factory(property_seed_data, "property-mutation")


@pytest.fixture(scope="module")
def property_mutation_client(property_mutation_server):
    with property_mutation_server.client() as client:
        yield client


@pytest.fixture(scope="module")
def perf_seed_data():
    from data.generators import perf_seed

    return perf_seed(3000)


@pytest.fixture(scope="module")
def perf_server(server_factory, perf_seed_data):
    return server_factory(perf_seed_data, "perf")


@pytest.fixture(scope="module")
def perf_client(perf_server):
    with perf_server.client() as client:
        yield client


# ---- 浏览器（Playwright） -----------------------------------------------------

@pytest.fixture(scope="session")
def playwright_browser():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover
        pytest.fail(
            "未安装 playwright。请先运行：python -m pip install -r verifier/requirements.txt "
            "&& python -m playwright install chromium"
        )
    with sync_playwright() as p:
        try:
            # --no-proxy-server：页面请求本地被测服务，避免系统/环境代理干扰 127.0.0.1
            browser = p.chromium.launch(headless=True, args=["--no-proxy-server"])
        except Exception as exc:  # pragma: no cover
            pytest.fail(
                f"无法启动 Chromium（请运行 python -m playwright install chromium）：{exc}"
            )
        yield browser
        browser.close()


@pytest.fixture()
def open_ui(playwright_browser, e2e_server):
    """返回 open_ui(timezone_id) -> (context, page)，页面打开 e2e 服务的根路径。"""
    contexts = []

    def _open(timezone_id: str = "Asia/Shanghai"):
        context = playwright_browser.new_context(
            timezone_id=timezone_id,
            locale="zh-CN",
            viewport={"width": 1440, "height": 1000},
        )
        contexts.append(context)
        page = context.new_page()
        page.set_default_timeout(12000)
        page.goto(e2e_server.url + "/", wait_until="domcontentloaded")
        page.wait_for_selector('[data-testid="booking-row"]', timeout=12000)
        # 页面初始化会先加载列表、再加载默认月结，之后才绑定筛选/翻页等事件；
        # 等默认月结渲染完成（笔数非 0）再交互，避免「点击早于事件绑定」的时序竞态。
        try:
            page.wait_for_function(
                """() => {
                    const el = document.querySelector('[data-testid="report-total-count"]');
                    return el && el.textContent.trim() !== '' && el.textContent.trim() !== '0';
                }""",
                timeout=12000,
            )
        except Exception:
            pass
        page.wait_for_timeout(150)
        return context, page

    yield _open
    for context in contexts:
        try:
            context.close()
        except Exception:
            pass


def save_screenshot(page, filename: str) -> None:
    """若设置了 VERIFIER_ARTIFACT_DIR，则把页面截图落盘（用于视觉留档）。"""
    if ARTIFACT_DIR is None:
        return
    try:
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(ARTIFACT_DIR / filename), full_page=True)
    except Exception:
        pass


def parse_money(text: str) -> int:
    """把页面上的金额文本（如 ¥1,234.50）解析为分。"""
    cleaned = text.replace("¥", "").replace("￥", "").replace(",", "").replace(" ", "").strip()
    return int(round(float(cleaned) * 100))
