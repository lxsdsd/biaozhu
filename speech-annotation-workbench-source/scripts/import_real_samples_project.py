#!/usr/bin/env python3
import argparse
import functools
import http.server
import json
import random
import socket
import subprocess
import threading
import time
import urllib.parse
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import requests


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT_DIR / "artifacts" / "imports"
SUPPORTED_SUFFIXES = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".wma"}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Import a local audio folder into a Label Studio project.")
    parser.add_argument("--sample-dir", required=True)
    parser.add_argument("--project-id", type=int, default=1)
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--seed", type=int, default=20260405)
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--workbench-url", default="http://127.0.0.1:8080/")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--clear-project", action="store_true")
    parser.add_argument("--recursive", action="store_true", help="Recursively collect audio files from subdirectories")
    parser.add_argument("--output", default="")
    return parser.parse_args()


def collect_audio_files(sample_dir: Path, recursive: bool = False) -> list[Path]:
    iterator = sample_dir.rglob("*") if recursive else sample_dir.iterdir()
    files = [path for path in iterator if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES]
    if not files:
        raise RuntimeError(f"目录中未找到支持的音频文件: {sample_dir}")
    return sorted(files)


def sample_audio_files(files: list[Path], count: int, seed: int) -> list[Path]:
    random.seed(seed)
    if count >= len(files):
        return files
    return random.sample(files, count)


@contextmanager
def http_server(directory: Path, port: int):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("0.0.0.0", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def run_command(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=True, check=False)


def detect_backend_container() -> str | None:
    proc = run_command(
        [
            "docker",
            "ps",
            "--filter",
            "label=com.speech-annotation.delivery.role=ml-backend",
            "--format",
            "{{.Names}}",
        ]
    )
    names = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    return names[0] if names else None


def host_candidates() -> list[str]:
    values: list[str] = []
    proc = run_command(["hostname", "-I"])
    values.extend(proc.stdout.split())
    values.append("host.docker.internal")
    try:
        values.append(socket.gethostbyname(socket.gethostname()))
    except Exception:
        pass
    unique = []
    for value in values:
        if value and value not in unique:
            unique.append(value)
    return unique


def local_http_ok(url: str) -> bool:
    try:
        response = requests.get(url, timeout=5)
        return response.status_code == 200
    except Exception:
        return False


def container_http_ok(container: str, url: str) -> bool:
    code = (
        "import requests, sys; "
        "resp = requests.get(sys.argv[1], timeout=5); "
        "resp.raise_for_status(); "
        "print(resp.status_code)"
    )
    proc = run_command(["docker", "exec", container, "python3", "-c", code, url])
    return proc.returncode == 0 and proc.stdout.strip() == "200"


def resolve_host_base_url(port: int) -> str:
    container = detect_backend_container()
    for host in host_candidates():
        base_url = f"http://{host}:{port}"
        if not local_http_ok(f"{base_url}/"):
            continue
        if container and not container_http_ok(container, f"{base_url}/"):
            continue
        return base_url
    raise RuntimeError("未找到同时可被宿主机和 ml-backend 访问的样本服务地址。")


def login(session: requests.Session, workbench_url: str, email: str, password: str) -> None:
    response = session.post(
        urllib.parse.urljoin(workbench_url, "user/login"),
        data={"email": email, "password": password},
        timeout=15,
        allow_redirects=False,
    )
    if response.status_code not in (200, 302):
        raise RuntimeError(f"登录失败，状态码: {response.status_code}")


def project_accessible(session: requests.Session, workbench_url: str, project_id: int) -> None:
    response = session.get(urllib.parse.urljoin(workbench_url, f"api/projects/{project_id}/"), timeout=15)
    response.raise_for_status()


def delete_project_tasks(session: requests.Session, workbench_url: str, project_id: int) -> None:
    response = session.delete(urllib.parse.urljoin(workbench_url, f"api/projects/{project_id}/tasks/"), timeout=60)
    if response.status_code != 204:
        raise RuntimeError(f"清空项目任务失败，状态码: {response.status_code}, 响应: {response.text[:300]}")


def import_tasks(session: requests.Session, workbench_url: str, project_id: int, tasks: list[dict]) -> dict:
    response = session.post(
        urllib.parse.urljoin(workbench_url, f"api/projects/{project_id}/import?return_task_ids=true"),
        json=tasks,
        timeout=600,
    )
    response.raise_for_status()
    return response.json()


def default_output_path() -> Path:
    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return DEFAULT_OUTPUT_DIR / f"real-sample-import-{stamp}.json"


def main() -> int:
    args = parse_args()
    sample_dir = Path(args.sample_dir).resolve()
    output_path = Path(args.output).resolve() if args.output else default_output_path()
    workbench_url = args.workbench_url.rstrip("/") + "/"

    if not sample_dir.is_dir():
        raise SystemExit(f"样本目录不存在: {sample_dir}")

    files = collect_audio_files(sample_dir, recursive=args.recursive)
    selected_files = sample_audio_files(files, args.count, args.seed)
    session = requests.Session()

    with http_server(sample_dir, args.port):
        time.sleep(0.5)
        host_base_url = resolve_host_base_url(args.port)
        tasks = [
            {
                "audio": f"{host_base_url}/{urllib.parse.quote(path.name)}",
                "source_file": path.name,
            }
            for path in selected_files
        ]

        login(session, workbench_url, args.email, args.password)
        project_accessible(session, workbench_url, args.project_id)

        if args.clear_project:
            delete_project_tasks(session, workbench_url, args.project_id)

        started = time.perf_counter()
        import_result = import_tasks(session, workbench_url, args.project_id, tasks)
        elapsed = round(time.perf_counter() - started, 3)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project_id": args.project_id,
        "sample_dir": str(sample_dir),
        "ephemeral_source_urls": True,
        "note": "该脚本通过临时 HTTP 文件服务导入任务，适用于回归测试，不适合作为长期项目数据保留。",
        "requested_count": args.count,
        "selected_count": len(selected_files),
        "clear_project": args.clear_project,
        "workbench_url": workbench_url,
        "host_base_url": host_base_url,
        "duration_sec": elapsed,
        "import_result": import_result,
        "sample_files": [path.name for path in selected_files],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"批量导入报告已生成: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
