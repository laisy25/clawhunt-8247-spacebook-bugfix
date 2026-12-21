"""交付物级验收测试的公共工具：调用 verifier、起停被测服务、HTTP（直连回环，不走代理）。"""
from __future__ import annotations

import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TASK_DIR = REPO_ROOT / "task"
WORKSPACE = TASK_DIR / "workspace"
VERIFIER = REPO_ROOT / "verifier" / "run_verifier.py"
REF_PATCH = TASK_DIR / "reference_solution" / "solution.patch"
VARIANTS = TASK_DIR / "reference_solution" / "variants"
EMPTY_SUBMISSION = TASK_DIR / "empty_submission"
EVIDENCE = REPO_ROOT / "evidence"
DOCS = REPO_ROOT / "docs"


def clean_env() -> dict:
    env = os.environ.copy()
    for key in list(env):
        if key.lower() in {"http_proxy", "https_proxy", "all_proxy", "no_proxy", "node_use_env_proxy"}:
            env.pop(key, None)
    env.update(
        {
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "NO_PROXY": "127.0.0.1,localhost,::1",
            "no_proxy": "127.0.0.1,localhost,::1",
        }
    )
    return env


def run_verifier(
    workspace: Path,
    *,
    patch: Path | None = None,
    no_e2e: bool = False,
    artifact_dir: Path | None = None,
    timeout: int = 900,
) -> tuple[int, str, dict]:
    """运行 verifier，返回 (exit_code, 原始输出, JSON 报告)。"""
    json_path = Path(tempfile.mkdtemp(prefix="accept-verify-")) / "report.json"
    cmd = [sys.executable, str(VERIFIER), "--workspace", str(workspace), "--json", str(json_path)]
    if patch is not None:
        cmd += ["--patch", str(patch)]
    if no_e2e:
        cmd.append("--no-e2e")
    if artifact_dir is not None:
        cmd += ["--artifact-dir", str(artifact_dir)]
    proc = subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=clean_env(),
        timeout=timeout,
    )
    report = json.loads(json_path.read_text(encoding="utf-8")) if json_path.exists() else {}
    return proc.returncode, (proc.stdout or "") + (proc.stderr or ""), report


def copy_workspace(dest: Path) -> Path:
    shutil.copytree(
        WORKSPACE,
        dest,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", "*.db", ".git"),
    )
    return dest


def apply_patch(target_dir: Path, patch: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-c", "core.autocrlf=false", "apply", "-p1", "--whitespace=nowarn", str(patch)],
        cwd=str(target_dir),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class AppProcess:
    def __init__(self, url: str, port: int, proc: subprocess.Popen, tmpdir: Path, log_path: Path, log_file):
        self.url = url
        self.port = port
        self.proc = proc
        self.tmpdir = tmpdir
        self.log_path = log_path
        self.log_file = log_file

    def get(self, path: str) -> tuple[int, bytes, dict]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        try:
            conn.request("GET", path, headers={"Accept": "*/*"})
            resp = conn.getresponse()
            body = resp.read()
            headers = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, body, headers
        finally:
            conn.close()

    def get_json(self, path: str):
        status, body, _ = self.get(path)
        assert status == 200, f"GET {path} -> {status}: {body[:300]!r}"
        return json.loads(body.decode("utf-8"))

    def logs(self) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
        except OSError:
            return ""

    def stop(self) -> None:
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


@contextmanager
def start_app(app_dir: Path, seed_file: Path | None = None):
    """以 `python run.py` 启动 app_dir 下的应用（独立临时 DB + 指定 seed）。"""
    tmpdir = Path(tempfile.mkdtemp(prefix="accept-app-"))
    port = free_port()
    env = clean_env()
    env.update(
        {
            "PORT": str(port),
            "APP_HOST": "127.0.0.1",
            "APP_DB_PATH": str(tmpdir / "spacebook.db"),
            "APP_SEED_FILE": str(seed_file or (app_dir / "data" / "seed.json")),
            "APP_LOG_LEVEL": "warning",
            "PYTHONUNBUFFERED": "1",
        }
    )
    log_path = tmpdir / "server.log"
    log_file = open(log_path, "wb")
    proc = subprocess.Popen(
        [sys.executable, "run.py"], cwd=str(app_dir), env=env, stdout=log_file, stderr=subprocess.STDOUT
    )
    url = f"http://127.0.0.1:{port}"
    app = AppProcess(url, port, proc, tmpdir, log_path, log_file)
    deadline = time.time() + 40
    ready = False
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"应用启动失败（exit {proc.returncode}）：{app.logs()}")
        try:
            status, body, _ = app.get("/api/health")
            if status == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.15)
    if not ready:
        app.stop()
        raise RuntimeError(f"应用 40 秒内未就绪：{app.logs()}")
    try:
        yield app
    finally:
        app.stop()
