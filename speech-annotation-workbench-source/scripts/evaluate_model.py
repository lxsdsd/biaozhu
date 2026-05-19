#!/usr/bin/env python3
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


TAG_PATTERN = re.compile(r"<\s*\|([^|]+?)\|\s*>")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate ASR predictions on a JSONL manifest.")
    parser.add_argument("--manifest", required=True, help="JSONL manifest with audio_filepath and text fields")
    parser.add_argument("--output", required=True, help="Output JSON report path")
    parser.add_argument("--model-id", default="iic/SenseVoiceSmall")
    parser.add_argument("--vad-model", default="fsmn-vad")
    parser.add_argument("--punc-model", default="ct-punc")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--hotwords-file", default="")
    parser.add_argument("--limit", type=int, default=0, help="Optional max sample count")
    return parser.parse_args()


def normalize_text(value: str) -> str:
    value = TAG_PATTERN.sub(" ", value or "")
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def tokenize(value: str) -> list[str]:
    return normalize_text(value).lower().split()


def wer(reference: str, hypothesis: str) -> float:
    ref = tokenize(reference)
    hyp = tokenize(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0

    rows = len(ref) + 1
    cols = len(hyp) + 1
    dp = [[0] * cols for _ in range(rows)]

    for i in range(rows):
        dp[i][0] = i
    for j in range(cols):
        dp[0][j] = j

    for i in range(1, rows):
        for j in range(1, cols):
            cost = 0 if ref[i - 1] == hyp[j - 1] else 1
            dp[i][j] = min(
                dp[i - 1][j] + 1,
                dp[i][j - 1] + 1,
                dp[i - 1][j - 1] + cost,
            )

    return dp[-1][-1] / len(ref)


def load_hotwords(path: str) -> str:
    if not path:
        return ""
    hotwords_path = Path(path)
    if not hotwords_path.exists():
        return ""
    values = [line.strip() for line in hotwords_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return ",".join(values)


def load_manifest(path: Path, limit: int) -> list[dict[str, Any]]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


def main() -> int:
    args = parse_args()
    manifest_path = Path(args.manifest).resolve()
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    import funasr

    model = funasr.AutoModel(
        model=args.model_id,
        vad_model=args.vad_model,
        punc_model=args.punc_model,
        device=args.device,
        disable_update=True,
    )
    manifest_rows = load_manifest(manifest_path, args.limit)
    hotwords = load_hotwords(args.hotwords_file)

    sample_reports = []
    total_wer = 0.0
    for row in manifest_rows:
        audio_path = row.get("audio_filepath")
        reference = row.get("text", "")
        raw_results = model.generate(audio_path, hotword=hotwords or None, language="auto")
        raw_text = raw_results[0]["text"] if raw_results else ""
        prediction = normalize_text(raw_text)
        sample_wer = wer(reference, prediction)
        total_wer += sample_wer
        sample_reports.append(
            {
                "audio_filepath": audio_path,
                "reference": reference,
                "prediction": prediction,
                "wer": sample_wer,
            }
        )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": len(sample_reports),
        "average_wer": 0.0 if not sample_reports else total_wer / len(sample_reports),
        "hotwords_enabled": bool(hotwords),
        "samples": sample_reports,
    }
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
