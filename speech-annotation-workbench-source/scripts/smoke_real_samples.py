#!/usr/bin/env python3
import argparse
import functools
import http.server
import json
import os
import random
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import wave
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATE = (
    ROOT_DIR
    / "label_studio"
    / "annotation_templates"
    / "audio-speech-processing"
    / "english-study-asr"
    / "config.xml"
)
DEFAULT_BACKEND_URL = "http://127.0.0.1:9090/predict"
DEFAULT_OUTPUT_DIR = ROOT_DIR / "artifacts" / "smoke"
SUPPORTED_SUFFIXES = {".wav", ".mp3", ".m4a", ".flac", ".ogg"}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        return


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run real-sample ASR smoke tests through the ML backend.")
    parser.add_argument("--sample-dir", required=True, help="Directory containing audio samples")
    parser.add_argument("--count", type=int, default=5, help="Number of random samples to test")
    parser.add_argument("--seed", type=int, default=20260404, help="Random seed for stable sampling")
    parser.add_argument("--port", type=int, default=18080, help="Temporary host HTTP port for sample serving")
    parser.add_argument("--container", default="", help="ML backend container name; auto-detected when omitted")
    parser.add_argument("--backend-url", default=DEFAULT_BACKEND_URL, help="Predict endpoint inside the container")
    parser.add_argument("--template", default=str(DEFAULT_TEMPLATE), help="Label config XML path")
    parser.add_argument("--timeout", type=int, default=600, help="Prediction timeout in seconds")
    parser.add_argument("--output", default="", help="Optional JSON output path")
    return parser.parse_args()


def run_command(cmd: list[str], *, input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, input=input_text, text=True, capture_output=True, check=False)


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


def wav_duration_seconds(path: Path) -> float | None:
    if path.suffix.lower() != ".wav":
        return None
    try:
        with wave.open(str(path), "rb") as wav_file:
            frames = wav_file.getnframes()
            rate = wav_file.getframerate()
        if rate <= 0:
            return None
        return round(frames / float(rate), 3)
    except Exception:
        return None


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


def host_candidates() -> list[str]:
    values = ["host.docker.internal"]
    try:
        proc = run_command(["hostname", "-I"])
        values.extend(proc.stdout.split())
    except Exception:
        pass

    try:
        values.append(socket.gethostbyname(socket.gethostname()))
    except Exception:
        pass

    unique_values: list[str] = []
    for item in values:
        if item and item not in unique_values:
            unique_values.append(item)
    return unique_values


def container_can_reach(container: str, url: str) -> bool:
    code = (
        "import sys, requests; "
        "resp = requests.get(sys.argv[1], timeout=5); "
        "resp.raise_for_status(); "
        "print(resp.status_code)"
    )
    proc = run_command(["docker", "exec", container, "python3", "-c", code, url])
    return proc.returncode == 0 and proc.stdout.strip() == "200"


def resolve_host_base_url(container: str, port: int) -> str:
    for host in host_candidates():
        base_url = f"http://{host}:{port}"
        if container_can_reach(container, f"{base_url}/"):
            return base_url
    raise RuntimeError("ml-backend 无法访问宿主机临时音频目录服务，请检查 Docker 网络。")


def predict(container: str, backend_url: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
    code = (
        "import json, sys, requests; "
        "payload = json.loads(sys.stdin.read()); "
        "resp = requests.post(sys.argv[1], json=payload, timeout=int(sys.argv[2])); "
        "resp.raise_for_status(); "
        "print(json.dumps(resp.json(), ensure_ascii=False))"
    )
    proc = run_command(
        ["docker", "exec", "-i", container, "python3", "-c", code, backend_url, str(timeout)],
        input_text=json.dumps(payload, ensure_ascii=False),
    )
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or "unknown docker exec error"
        raise RuntimeError(detail)
    return json.loads(proc.stdout)


def flatten_prediction(body: dict[str, Any]) -> tuple[str | None, dict[str, Any]]:
    predictions = body.get("results") or []
    if not predictions:
        return None, {}

    row = predictions[0]
    flat: dict[str, Any] = {}
    for item in row.get("result") or []:
        item_type = item.get("type")
        from_name = item.get("from_name")
        value = item.get("value") or {}
        if item_type == "textarea":
            flat[from_name] = " ".join(value.get("text") or [])
        elif item_type == "choices":
            flat[from_name] = value.get("choices") or []
        else:
            flat[from_name] = value
    return row.get("model_version"), flat


def default_output_path() -> Path:
    DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return DEFAULT_OUTPUT_DIR / f"real-sample-smoke-{stamp}.json"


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
    label_config = template_path.read_text(encoding="utf-8")
    files = collect_audio_files(sample_dir)
    selected_files = sample_audio_files(files, args.count, args.seed)

    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sample_dir": str(sample_dir),
        "template": str(template_path),
        "container": container,
        "backend_url": args.backend_url,
        "requested_count": args.count,
        "sample_count": len(selected_files),
        "success_count": 0,
        "average_elapsed_sec": 0.0,
        "warm_average_elapsed_sec": 0.0,
        "max_elapsed_sec": 0.0,
        "host_base_url": "",
        "samples": [],
    }

    with http_server(sample_dir, args.port):
        time.sleep(0.5)
        host_base_url = resolve_host_base_url(container, args.port)
        report["host_base_url"] = host_base_url

        elapsed_values: list[float] = []
        for path in selected_files:
            audio_url = f"{host_base_url}/{urllib.parse.quote(path.name)}"
            payload = {"tasks": [{"data": {"audio": audio_url}}], "label_config": label_config}
            item: dict[str, Any] = {
                "file": path.name,
                "audio_url": audio_url,
                "duration_sec": wav_duration_seconds(path),
            }
            started = time.perf_counter()
            try:
                body = predict(container, args.backend_url, payload, args.timeout)
                elapsed = round(time.perf_counter() - started, 3)
                model_version, flat_prediction = flatten_prediction(body)
                item["elapsed_sec"] = elapsed
                item["ok"] = True
                item["model_version"] = model_version
                item["prediction"] = flat_prediction
                elapsed_values.append(elapsed)
            except Exception as exc:
                item["elapsed_sec"] = round(time.perf_counter() - started, 3)
                item["ok"] = False
                item["error"] = str(exc)
            report["samples"].append(item)

    report["success_count"] = sum(1 for item in report["samples"] if item.get("ok"))
    if elapsed_values:
        report["average_elapsed_sec"] = round(sum(elapsed_values) / len(elapsed_values), 3)
        report["max_elapsed_sec"] = round(max(elapsed_values), 3)
        if len(elapsed_values) > 1:
            report["warm_average_elapsed_sec"] = round(sum(elapsed_values[1:]) / len(elapsed_values[1:]), 3)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"真实样本冒烟报告已生成: {output_path}")

    return 0 if report["success_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
