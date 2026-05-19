#!/usr/bin/env python3
import argparse
import json
import math
import wave
from pathlib import Path


SUPPORTED_SUFFIXES = {".wav"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Split long WAV audio into fixed-duration segment tasks.")
    parser.add_argument("--input", required=True, help="WAV file or directory")
    parser.add_argument("--segment-seconds", type=int, required=True, help="Segment duration in seconds (1-60)")
    parser.add_argument("--output-dir", required=True, help="Directory for generated segment WAV files")
    parser.add_argument("--manifest", required=True, help="Output import JSON path")
    parser.add_argument("--recursive", action="store_true", help="Recursively search WAV files in subdirectories")
    return parser.parse_args()


def collect_audio_files(source: Path, recursive: bool) -> list[Path]:
    if source.is_file():
        if source.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise ValueError(f"Unsupported audio file: {source}")
        return [source]

    if not source.is_dir():
        raise ValueError(f"Input path does not exist: {source}")

    iterator = source.rglob("*") if recursive else source.iterdir()
    files = [path for path in iterator if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES]
    if not files:
        raise ValueError(f"No WAV files found in: {source}")
    return sorted(files)


def split_wav(path: Path, output_dir: Path, segment_seconds: int) -> list[dict]:
    rows: list[dict] = []
    with wave.open(str(path), "rb") as stream:
        params = stream.getparams()
        frame_rate = stream.getframerate()
        total_frames = stream.getnframes()
        total_duration = total_frames / float(frame_rate)
        frames_per_segment = int(segment_seconds * frame_rate)
        segment_count = max(1, math.ceil(total_frames / frames_per_segment))

        for index in range(segment_count):
            start_frame = index * frames_per_segment
            end_frame = min((index + 1) * frames_per_segment, total_frames)
            segment_frames = end_frame - start_frame
            if segment_frames <= 0:
                continue

            stream.setpos(start_frame)
            payload = stream.readframes(segment_frames)
            segment_name = f"{path.stem}_seg_{index + 1:04d}.wav"
            segment_path = output_dir / segment_name

            with wave.open(str(segment_path), "wb") as segment_stream:
                segment_stream.setparams(params)
                segment_stream.writeframes(payload)

            start_sec = round(start_frame / float(frame_rate), 3)
            end_sec = round(end_frame / float(frame_rate), 3)
            rows.append(
                {
                    "audio": str(segment_path.resolve()),
                    "source_file": path.name,
                    "segment_file": segment_name,
                    "segment_index": index + 1,
                    "segment_start": start_sec,
                    "segment_end": end_sec,
                    "segment_duration": round(end_sec - start_sec, 3),
                    "source_duration": round(total_duration, 3),
                }
            )
    return rows


def main() -> int:
    args = parse_args()
    if args.segment_seconds < 1 or args.segment_seconds > 60:
        raise SystemExit("--segment-seconds must be between 1 and 60")

    source = Path(args.input).resolve()
    output_dir = Path(args.output_dir).resolve()
    manifest_path = Path(args.manifest).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    files = collect_audio_files(source, args.recursive)
    tasks: list[dict] = []
    for item in files:
        tasks.extend(split_wav(item, output_dir, args.segment_seconds))

    manifest_path.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "input": str(source),
                "output_dir": str(output_dir),
                "manifest": str(manifest_path),
                "file_count": len(files),
                "task_count": len(tasks),
                "segment_seconds": args.segment_seconds,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
