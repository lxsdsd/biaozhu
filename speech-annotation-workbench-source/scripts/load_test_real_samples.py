#!/usr/bin/env python3
import argparse
import functools
import http.server
import itertools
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
DEFAULT_OUTPUT_DIR = ROOT_DIR / "artifacts" / "load-tests"
SUPPORTED_SUFFIXES = {".wav", ".mp3", ".m4a", ".flac", ".ogg"}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run concurrent real-sample load tests against the ML backend.")
    parser.add_argument("--sample-dir", required=True)
    parser.add_argument("--requests", type=int, default=20)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--sample-count", type=int, default=5)
    parser.add_argument("--seed", type=int, default=20260404)
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--container", default="")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE))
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
    return DEFAULT_OUTPUT_DIR / f"real-sample-load-test-{stamp}.json"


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
                    "file": path.name,
                    "payload": {"tasks": [{"data": {"audio": audio_url}}], "label_config": label_config},
                }
            )

        request_cases = []
        for index, case in zip(range(args.requests), itertools.cycle(base_cases)):
            request_cases.append({"id": index + 1, "file": case["file"], "payload": case["payload"]})

        temp_dir = output_path.parent / ".tmp-load-test"
        temp_dir.mkdir(parents=True, exist_ok=True)
        cases_path = temp_dir / f"{output_path.stem}-cases.json"
        result_path = temp_dir / f"{output_path.stem}-result.json"
        cases_path.write_text(json.dumps(request_cases, ensure_ascii=False), encoding="utf-8")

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
        ]
        proc = subprocess.run(command, text=True, capture_output=True, check=False)
        if proc.returncode != 0:
            detail = proc.stderr.strip() or proc.stdout.strip() or "load test worker failed"
            raise SystemExit(detail)

        report = json.loads(result_path.read_text(encoding="utf-8"))
        report.update(
            {
                "sample_dir": str(sample_dir),
                "sample_count": len(selected_files),
                "requested_total": args.requests,
                "host_base_url": host_base_url,
                "backend_container": container,
                "backend_image": backend_image,
                "network_name": network_name,
            }
        )
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        print(f"真实样本负载报告已生成: {output_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
