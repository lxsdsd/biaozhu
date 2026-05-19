#!/usr/bin/env python3
import argparse
import functools
import http.server
import json
import random
import subprocess
import threading
import time
import urllib.parse
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATE = (
    ROOT_DIR
    / "label_studio"
    / "annotation_templates"
    / "audio-speech-processing"
    / "english-study-asr"
    / "config.xml"
)
DEFAULT_OUTPUT_DIR = ROOT_DIR / "artifacts" / "endurance"
SUPPORTED_SUFFIXES = {".wav", ".mp3", ".m4a", ".flac", ".ogg"}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run endurance tests against the ML backend with real audio samples.")
    parser.add_argument("--sample-dir", required=True)
    parser.add_argument("--duration-seconds", type=int, default=300)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--sample-count", type=int, default=5)
    parser.add_argument("--seed", type=int, default=20260405)
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--container", default="")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE))
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--summary-window-seconds", type=int, default=60)
    parser.add_argument("--output", default="")
    return parser.parse_args()


def run_command(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=True, check=False)


def detect_backend_container(explicit_name: str) -> str:
    if explicit_name:
        return explicit_name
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
    if names:
        return names[0]
    raise RuntimeError("未检测到 ml-backend 容器，请先启动语音标注工具。")


def detect_backend_image(container: str) -> str:
    proc = run_command(["docker", "inspect", "--format", "{{.Config.Image}}", container])
    value = proc.stdout.strip()
    if not value:
        raise RuntimeError("无法识别 ml-backend 镜像名称。")
    return value


def detect_backend_network(container: str) -> str:
    proc = run_command(["docker", "inspect", "--format", "{{range $k, $v := .NetworkSettings.Networks}}{{$k}}{{end}}", container])
    value = proc.stdout.strip()
    if not value:
        raise RuntimeError("无法识别 ml-backend 网络名称。")
    return value


def detect_compose_project(container: str) -> str:
    proc = run_command(["docker", "inspect", "--format", '{{ index .Config.Labels "com.docker.compose.project" }}', container])
    value = proc.stdout.strip()
    if not value:
        raise RuntimeError("无法识别 Docker Compose 项目名称。")
    return value


def collect_audio_files(sample_dir: Path) -> list[Path]:
    files = [path for path in sample_dir.iterdir() if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES]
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


def resolve_host_base_url(container: str, port: int) -> str:
    code = (
        "import requests, sys; "
        "resp = requests.get(sys.argv[1], timeout=5); "
        "resp.raise_for_status(); "
        "print(resp.status_code)"
    )
    for host in ["host.docker.internal"]:
        url = f"http://{host}:{port}/"
        proc = subprocess.run(
            ["docker", "exec", container, "python3", "-c", code, url],
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip() == "200":
            return f"http://{host}:{port}"
    raise RuntimeError("容器无法访问宿主机样本目录服务。")


def default_output_path() -> Path:
    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return DEFAULT_OUTPUT_DIR / f"real-sample-endurance-{stamp}.json"


def collect_compose_container_snapshot(project_name: str) -> dict[str, dict]:
    proc = run_command(
        [
            "docker",
            "ps",
            "-a",
            "--filter",
            f"label=com.docker.compose.project={project_name}",
            "--format",
            "{{.Names}}",
        ]
    )
    names = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    snapshots: dict[str, dict] = {}
    for name in names:
        inspect = run_command(
            [
                "docker",
                "inspect",
                "--format",
                '{{.Name}}|{{.RestartCount}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}|{{.State.Status}}|{{ index .Config.Labels "com.docker.compose.service" }}',
                name,
            ]
        )
        line = inspect.stdout.strip()
        if not line:
            continue
        raw_name, restart_count, health_status, state_status, service_name = line.split("|", 4)
        snapshots[raw_name.lstrip("/")] = {
            "service_name": service_name,
            "restart_count": int(restart_count),
            "health_status": health_status,
            "state_status": state_status,
        }
    return snapshots


def build_restart_deltas(before: dict[str, dict], after: dict[str, dict]) -> dict[str, int]:
    deltas: dict[str, int] = {}
    for name in sorted(set(before) | set(after)):
        before_restart = before.get(name, {}).get("restart_count", 0)
        after_restart = after.get(name, {}).get("restart_count", 0)
        deltas[name] = after_restart - before_restart
    return deltas


def all_containers_healthy(snapshot: dict[str, dict]) -> bool:
    if not snapshot:
        return False
    for row in snapshot.values():
        if row.get("state_status") != "running":
            return False
        if row.get("health_status") not in {"healthy", "running"}:
            return False
    return True


def main() -> int:
    args = parse_args()
    sample_dir = Path(args.sample_dir).resolve()
    template_path = Path(args.template).resolve()
    output_path = Path(args.output).resolve() if args.output else default_output_path()

    if not sample_dir.is_dir():
        raise SystemExit(f"样本目录不存在: {sample_dir}")
    if not template_path.is_file():
        raise SystemExit(f"模板文件不存在: {template_path}")

    container = detect_backend_container(args.container)
    backend_image = detect_backend_image(container)
    network_name = detect_backend_network(container)
    project_name = detect_compose_project(container)
    backend_url = f"http://{container}:9090/predict"
    label_config = template_path.read_text(encoding="utf-8")

    files = collect_audio_files(sample_dir)
    selected_files = sample_audio_files(files, args.sample_count, args.seed)

    with http_server(sample_dir, args.port):
        time.sleep(0.5)
        host_base_url = resolve_host_base_url(container, args.port)

        base_cases = []
        for path in selected_files:
            audio_url = f"{host_base_url}/{urllib.parse.quote(path.name)}"
            base_cases.append(
                {
                    "id": len(base_cases) + 1,
                    "file": path.name,
                    "payload": {"tasks": [{"data": {"audio": audio_url}}], "label_config": label_config},
                }
            )

        temp_dir = output_path.parent / ".tmp-endurance"
        temp_dir.mkdir(parents=True, exist_ok=True)
        cases_path = temp_dir / f"{output_path.stem}-cases.json"
        result_path = temp_dir / f"{output_path.stem}-result.json"
        cases_path.write_text(json.dumps(base_cases, ensure_ascii=False), encoding="utf-8")

        snapshot_before = collect_compose_container_snapshot(project_name)
        command = [
            "docker",
            "run",
            "--rm",
            "--network",
            network_name,
            "-v",
            f"{ROOT_DIR}:/workspace",
            "-w",
            "/workspace",
            backend_image,
            "python3",
            "/workspace/scripts/load_test_worker.py",
            "--backend-url",
            backend_url,
            "--cases",
            f"/workspace/{cases_path.relative_to(ROOT_DIR)}",
            "--output",
            f"/workspace/{result_path.relative_to(ROOT_DIR)}",
            "--concurrency",
            str(args.concurrency),
            "--timeout",
            str(args.timeout),
            "--duration-seconds",
            str(args.duration_seconds),
            "--summary-window-seconds",
            str(args.summary_window_seconds),
        ]
        proc = subprocess.run(command, text=True, capture_output=True, check=False)
        if not result_path.is_file():
            detail = proc.stderr.strip() or proc.stdout.strip() or "endurance worker failed"
            raise SystemExit(detail)

        report = json.loads(result_path.read_text(encoding="utf-8"))
        snapshot_after = collect_compose_container_snapshot(project_name)
        report.update(
            {
                "sample_dir": str(sample_dir),
                "sample_count": len(selected_files),
                "selected_files": [path.name for path in selected_files],
                "duration_seconds": args.duration_seconds,
                "summary_window_seconds": args.summary_window_seconds,
                "host_base_url": host_base_url,
                "backend_container": container,
                "backend_image": backend_image,
                "network_name": network_name,
                "compose_project_name": project_name,
                "container_snapshot_before": snapshot_before,
                "container_snapshot_after": snapshot_after,
                "restart_deltas": build_restart_deltas(snapshot_before, snapshot_after),
                "all_services_healthy_after": all_containers_healthy(snapshot_after),
                "worker_exit_code": proc.returncode,
            }
        )
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(
            json.dumps(
                {
                    "report": str(output_path),
                    "executed_count": report["executed_count"],
                    "success_count": report["success_count"],
                    "failure_count": report["failure_count"],
                    "average_elapsed_sec": report["average_elapsed_sec"],
                    "p95_elapsed_sec": report["p95_elapsed_sec"],
                    "max_elapsed_sec": report["max_elapsed_sec"],
                    "all_services_healthy_after": report["all_services_healthy_after"],
                    "restart_deltas": report["restart_deltas"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        print(f"真实样本耐久报告已生成: {output_path}")
        return 0 if proc.returncode == 0 else proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
