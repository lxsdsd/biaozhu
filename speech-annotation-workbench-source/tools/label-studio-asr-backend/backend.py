"""
Label Studio ML Backend for a local VoiceSense/SenseVoice-style ASR model.
"""

import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import uuid
import xml.etree.ElementTree as ET
import wave
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

import funasr  # noqa: E402

DEFAULT_LABEL_STUDIO_URL = os.getenv("LABEL_STUDIO_URL", "http://nginx:8085")
DEFAULT_HOTWORDS = os.getenv("ASR_HOTWORDS", "")
MODEL_VERSION = os.getenv("MODEL_VERSION", "VoiceSenseSmall-ASR")
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "120"))
ASR_MODEL_ID = os.getenv("ASR_MODEL_ID", "iic/SenseVoiceSmall")
ASR_VAD_MODEL = os.getenv("ASR_VAD_MODEL", "fsmn-vad")
ASR_PUNC_MODEL = os.getenv("ASR_PUNC_MODEL", "ct-punc")
ASR_DEVICE = os.getenv("ASR_DEVICE", "cpu")
ASR_ADAPTATION_DIR = os.getenv("ASR_ADAPTATION_DIR", "")
ASR_PREWARM = os.getenv("ASR_PREWARM", "true").lower() not in {"0", "false", "no"}
ASR_WARMUP_DURATION_MS = int(os.getenv("ASR_WARMUP_DURATION_MS", "1000"))
PREDICTION_CACHE_TTL_SECONDS = int(os.getenv("PREDICTION_CACHE_TTL_SECONDS", "300"))
SYNC_DATA_DIR = os.getenv("SYNC_DATA_DIR", "")

app = FastAPI(title="Speech Annotation Workbench ASR Backend")

STATE: dict[str, Any] = {
    "label_studio_url": DEFAULT_LABEL_STUDIO_URL,
    "access_token": None,
    "schema": None,
    "from_name": "transcription",
    "to_name": "audio",
    "model_ready": False,
    "warmup_error": None,
}
_MODEL_INIT_LOCK = threading.Lock()
_MODEL_PREDICT_LOCK = threading.Lock()
_PREDICTION_CACHE_LOCK = threading.Lock()
_PREDICTION_CACHE: dict[str, dict[str, Any]] = {}

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "but",
    "by",
    "for",
    "from",
    "has",
    "have",
    "he",
    "her",
    "his",
    "i",
    "in",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "she",
    "that",
    "the",
    "their",
    "them",
    "they",
    "this",
    "to",
    "was",
    "were",
    "will",
    "with",
    "you",
    "your",
}

_EMOTION_TAGS = {
    "HAPPY": "Positive",
    "SURPRISED": "Positive",
    "NEUTRAL": "Neutral",
    "SAD": "Negative",
    "ANGRY": "Negative",
    "FEARFUL": "Negative",
    "DISGUSTED": "Negative",
}
_EVENT_TAGS = {
    "BGM": "Music",
    "Applause": "Applause",
    "Laughter": "Laughter",
    "Cry": "Noise",
    "Sneeze": "Noise",
    "Breath": "Noise",
    "Cough": "Cough",
    "Speech": "Speech",
    "NOISE": "Noise",
    "Silence": "Silence",
}
_TAG_PATTERN = re.compile(r"<\s*\|([^|]+?)\|\s*>")


@lru_cache(maxsize=1)
def get_asr_model():
    return funasr.AutoModel(
        model=ASR_MODEL_ID,
        vad_model=ASR_VAD_MODEL,
        punc_model=ASR_PUNC_MODEL,
        device=ASR_DEVICE,
        disable_update=True,
    )


def _write_silence_wav(path: Path, duration_ms: int) -> None:
    sample_rate = 16000
    frames = max(1, int(sample_rate * max(duration_ms, 100) / 1000))
    silence = struct.pack("<h", 0) * frames
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(silence)


def ensure_model_ready() -> None:
    if STATE["model_ready"]:
        return

    with _MODEL_INIT_LOCK:
        if STATE["model_ready"]:
            return

        try:
            model = get_asr_model()
            if ASR_PREWARM:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
                    tmp_path = Path(tmp.name)
                try:
                    _write_silence_wav(tmp_path, ASR_WARMUP_DURATION_MS)
                    model.generate(str(tmp_path), hotword=_resolve_hotwords() or None, language="auto")
                finally:
                    tmp_path.unlink(missing_ok=True)
            STATE["model_ready"] = True
            STATE["warmup_error"] = None
        except Exception as exc:
            STATE["warmup_error"] = str(exc)
            raise


def _clean_text(raw: str) -> str:
    return re.sub(r"\s+", " ", _TAG_PATTERN.sub(" ", raw or "")).strip()


def _parse_sensevoice_tags(raw: str) -> dict[str, Any]:
    tags = [re.sub(r"\s+", "", tag) for tag in _TAG_PATTERN.findall(raw or "")]
    emotion = "Neutral"
    events: list[str] = []
    for tag in tags:
        if tag in _EMOTION_TAGS:
            emotion = _EMOTION_TAGS[tag]
        elif tag in _EVENT_TAGS:
            mapped = _EVENT_TAGS[tag]
            if mapped not in events:
                events.append(mapped)
    if not events:
        events = ["Speech"]
    return {"emotion": emotion, "events": events}


class SetupPayload(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    project: str | int | None = None
    schema_: str | None = Field(default=None, alias="schema")
    hostname: str | None = None
    access_token: str | None = None
    extra_params: dict[str, Any] | str | None = None

    @property
    def schema(self) -> str | None:
        return self.schema_


class PredictPayload(BaseModel):
    tasks: list[dict[str, Any]]
    project: str | int | None = None
    label_config: str | None = None
    params: dict[str, Any] | None = None


class ValidatePayload(BaseModel):
    config: str | None = None


class TrainPayload(BaseModel):
    annotations: list[dict[str, Any]] = Field(default_factory=list)
    project: str | int | None = None
    label_config: str | None = None
    params: dict[str, Any] | None = None


class SyncPayload(BaseModel):
    annotations: list[dict[str, Any]] = Field(default_factory=list)
    tasks: list[dict[str, Any]] = Field(default_factory=list)
    project: str | int | None = None
    label_config: str | None = None
    params: dict[str, Any] | None = None


def _parse_label_config(label_config: str | None) -> tuple[str, str]:
    if not label_config:
        return STATE["from_name"], STATE["to_name"]
    try:
        root = ET.fromstring(label_config)
    except ET.ParseError:
        return STATE["from_name"], STATE["to_name"]

    audio_name = None
    textarea_name = None
    textarea_to_name = None
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag in ("Audio", "AudioPlus") and not audio_name:
            audio_name = elem.attrib.get("name")
        if tag == "TextArea" and not textarea_name:
            textarea_name = elem.attrib.get("name")
            textarea_to_name = elem.attrib.get("toName")
    return textarea_name or "transcription", textarea_to_name or audio_name or "audio"


def _parse_label_root(label_config: str | None) -> ET.Element | None:
    if not label_config:
        return None
    try:
        return ET.fromstring(label_config)
    except ET.ParseError:
        return None


def _iter_controls(root: ET.Element | None, tag_name: str):
    if root is None:
        return
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == tag_name:
            yield elem


def _schema_uses_region_transcription(label_config: str | None, from_name: str) -> bool:
    root = _parse_label_root(label_config)
    for elem in _iter_controls(root, "TextArea"):
        if elem.attrib.get("name") != from_name:
            continue
        return elem.attrib.get("perRegion", "").lower() == "true"
    return False


def _schema_has_choice(label_config: str | None, field_name: str) -> bool:
    root = _parse_label_root(label_config)
    for elem in _iter_controls(root, "Choices"):
        if elem.attrib.get("name") == field_name:
            return True
    return False


def _schema_has_labels(label_config: str | None, field_name: str) -> bool:
    root = _parse_label_root(label_config)
    for elem in _iter_controls(root, "Labels"):
        if elem.attrib.get("name") == field_name:
            return True
    return False


def _resolve_prediction_text_field(label_config: str | None, fallback: str) -> str | None:
    root = _parse_label_root(label_config)
    if root is None:
        return fallback

    preferred_non_region = None
    for elem in _iter_controls(root, "TextArea"):
        name = elem.attrib.get("name")
        if name == "suggested_transcript":
            return name
        if elem.attrib.get("perRegion", "").lower() != "true" and preferred_non_region is None:
            preferred_non_region = name

    return preferred_non_region or fallback


def _resolve_prediction_choice_field(label_config: str | None, preferred: str, fallback: str) -> str | None:
    if _schema_has_choice(label_config, preferred):
        return preferred
    if _schema_has_choice(label_config, fallback):
        return fallback
    return None


def _resolve_prediction_summary_field(label_config: str | None) -> str | None:
    root = _parse_label_root(label_config)
    if root is None:
        return None

    for preferred in ("model_summary", "suggested_summary"):
        for elem in _iter_controls(root, "TextArea"):
            if elem.attrib.get("name") == preferred:
                return preferred
    return None


def _audio_duration_seconds(audio_path: Path) -> float | None:
    try:
        import soundfile as sf

        info = sf.info(str(audio_path))
        if info.frames and info.samplerate:
            return round(float(info.frames) / float(info.samplerate), 3)
    except Exception:
        pass

    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        try:
            proc = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(audio_path),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            duration = float(proc.stdout.strip())
            if duration > 0:
                return round(duration, 3)
        except Exception:
            pass

    try:
        with wave.open(str(audio_path), "rb") as wav_file:
            frames = wav_file.getnframes()
            rate = wav_file.getframerate()
            if frames and rate:
                return round(float(frames) / float(rate), 3)
    except Exception:
        pass

    return None


def _build_model_summary(meta: dict[str, Any]) -> str:
    events = ", ".join(meta.get("events") or []) or "Speech"
    emotion = meta.get("emotion") or "Neutral"
    return f"模型建议情绪: {emotion}\n模型建议事件: {events}"


def _adaptation_metadata() -> dict[str, Any]:
    if not ASR_ADAPTATION_DIR:
        return {}

    adaptation_dir = Path(ASR_ADAPTATION_DIR)
    metadata_path = adaptation_dir / "adaptation.json"
    if not metadata_path.exists():
        return {}

    try:
        import json

        return json.loads(metadata_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _resolve_hotwords() -> str:
    values: list[str] = []
    if DEFAULT_HOTWORDS.strip():
        values.extend(item.strip() for item in DEFAULT_HOTWORDS.split(",") if item.strip())

    if ASR_ADAPTATION_DIR:
        hotwords_path = Path(ASR_ADAPTATION_DIR) / "hotwords.txt"
        if hotwords_path.exists():
            values.extend(line.strip() for line in hotwords_path.read_text(encoding="utf-8").splitlines() if line.strip())
        custom_terms_path = Path(ASR_ADAPTATION_DIR) / "custom_terms.txt"
        if custom_terms_path.exists():
            values.extend(
                line.strip() for line in custom_terms_path.read_text(encoding="utf-8").splitlines() if line.strip()
            )

    unique_values: list[str] = []
    for item in values:
        if item not in unique_values:
            unique_values.append(item)
    return ",".join(unique_values)


def _resolved_model_version() -> str:
    metadata = _adaptation_metadata()
    adaptation_version = metadata.get("version")
    if adaptation_version:
        return f"{MODEL_VERSION}+{adaptation_version}"
    return MODEL_VERSION


def _normalize_url(url: str | None) -> str:
    if not url:
        return DEFAULT_LABEL_STUDIO_URL
    if "localhost" in url or "127.0.0.1" in url:
        return DEFAULT_LABEL_STUDIO_URL
    return url.rstrip("/")


def _request_headers() -> dict[str, str]:
    token = STATE.get("access_token")
    return {"Authorization": f"Token {token}"} if token else {}


def _task_audio_url(task: dict[str, Any]) -> str:
    data = task.get("data") or {}
    for key in (STATE["to_name"], "audio", "audio_url", "file", "url"):
        value = data.get(key)
        if isinstance(value, str) and value:
            if value.startswith(("http://", "https://")):
                return value
            base = STATE.get("label_studio_url") or DEFAULT_LABEL_STUDIO_URL
            return f"{base}{value}" if value.startswith("/") else f"{base}/{value}"
    raise HTTPException(status_code=400, detail="Task does not contain an audio field")


def _download_audio(task: dict[str, Any]) -> Path:
    url = _task_audio_url(task)
    suffix = Path(url.split("?")[0]).suffix or ".wav"
    with requests.get(url, headers=_request_headers(), timeout=REQUEST_TIMEOUT) as resp:
        resp.raise_for_status()
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    tmp.write(chunk)
            return Path(tmp.name)


def _prediction_cache_key(task: dict[str, Any], hotwords: str) -> str:
    payload = {
        "audio_url": _task_audio_url(task),
        "hotwords": hotwords,
        "model_version": _resolved_model_version(),
        "schema": STATE.get("schema") or "",
    }
    return sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _get_cached_prediction(task: dict[str, Any], hotwords: str) -> dict[str, Any] | None:
    if PREDICTION_CACHE_TTL_SECONDS <= 0:
        return None

    cache_key = _prediction_cache_key(task, hotwords)
    now = time.monotonic()
    with _PREDICTION_CACHE_LOCK:
        cached = _PREDICTION_CACHE.get(cache_key)
        if not cached:
            return None
        if cached["expires_at"] <= now:
            _PREDICTION_CACHE.pop(cache_key, None)
            return None
        return deepcopy(cached["value"])


def _store_cached_prediction(task: dict[str, Any], hotwords: str, prediction: dict[str, Any]) -> None:
    if PREDICTION_CACHE_TTL_SECONDS <= 0:
        return

    cache_key = _prediction_cache_key(task, hotwords)
    with _PREDICTION_CACHE_LOCK:
        _PREDICTION_CACHE[cache_key] = {
            "expires_at": time.monotonic() + PREDICTION_CACHE_TTL_SECONDS,
            "value": deepcopy(prediction),
        }


def _sync_root_dir() -> Path:
    if SYNC_DATA_DIR:
        return Path(SYNC_DATA_DIR)
    if ASR_ADAPTATION_DIR:
        return Path(ASR_ADAPTATION_DIR).parent / "sync"
    return Path("/tmp/workbench-sync")


def _write_sync_payload(payload: SyncPayload) -> Path:
    sync_root = _sync_root_dir()
    sync_root.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    sync_id = uuid.uuid4().hex[:8]
    sync_path = sync_root / f"sync-{timestamp}-{sync_id}.json"
    latest_path = sync_root / "latest.json"
    sync_path.write_text(
        json.dumps(
            {
                "project": payload.project,
                "label_config": payload.label_config,
                "params": payload.params or {},
                "task_count": len(payload.tasks),
                "annotation_count": len(payload.annotations),
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "tasks": payload.tasks,
                "annotations": payload.annotations,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    latest_path.write_text(sync_path.read_text(encoding="utf-8"), encoding="utf-8")
    return sync_path


def _predict_single(task: dict[str, Any], hotwords: str) -> dict[str, Any]:
    cached_prediction = _get_cached_prediction(task, hotwords)
    if cached_prediction is not None:
        return cached_prediction

    ensure_model_ready()
    temp_path = _download_audio(task)
    duration_seconds = None
    try:
        duration_seconds = _audio_duration_seconds(temp_path)
        with _MODEL_PREDICT_LOCK:
            raw_results = get_asr_model().generate(str(temp_path), hotword=hotwords or None, language="auto")
        raw_text = raw_results[0]["text"] if raw_results else ""
    finally:
        temp_path.unlink(missing_ok=True)

    transcript = _clean_text(raw_text)
    meta = _parse_sensevoice_tags(raw_text)
    schema = STATE.get("schema") or ""
    result = []

    prediction_text_field = _resolve_prediction_text_field(schema, STATE["from_name"])
    if prediction_text_field and not _schema_uses_region_transcription(schema, prediction_text_field):
        result.append(
            {
                "id": uuid.uuid4().hex[:10],
                "from_name": prediction_text_field,
                "to_name": STATE["to_name"],
                "type": "textarea",
                "origin": "prediction",
                "value": {"text": [transcript]},
            }
        )

    emotion_field = _resolve_prediction_choice_field(schema, "suggested_emotion", "emotion")
    if emotion_field:
        result.append(
            {
                "id": uuid.uuid4().hex[:10],
                "from_name": emotion_field,
                "to_name": STATE["to_name"],
                "type": "choices",
                "origin": "prediction",
                "value": {"choices": [meta["emotion"]]},
            }
        )

    audio_events_field = _resolve_prediction_choice_field(schema, "suggested_audio_events", "audio_events")
    if audio_events_field:
        result.append(
            {
                "id": uuid.uuid4().hex[:10],
                "from_name": audio_events_field,
                "to_name": STATE["to_name"],
                "type": "choices",
                "origin": "prediction",
                "value": {"choices": meta["events"]},
            }
        )

    summary_field = _resolve_prediction_summary_field(schema)
    if summary_field:
        result.append(
            {
                "id": uuid.uuid4().hex[:10],
                "from_name": summary_field,
                "to_name": STATE["to_name"],
                "type": "textarea",
                "origin": "prediction",
                "value": {"text": [_build_model_summary(meta)]},
            }
        )

    if duration_seconds and _schema_has_labels(schema, "event_region"):
        primary_event = next((item for item in meta["events"] if item != "Speech"), meta["events"][0])
        result.append(
            {
                "id": uuid.uuid4().hex[:10],
                "from_name": "event_region",
                "to_name": STATE["to_name"],
                "type": "labels",
                "origin": "prediction",
                "value": {
                    "start": 0,
                    "end": duration_seconds,
                    "labels": [primary_event],
                },
            }
        )

    prediction = {"model_version": _resolved_model_version(), "score": 0.95, "result": result}
    _store_cached_prediction(task, hotwords, prediction)
    return prediction


def _normalize_text(value: Any) -> str:
    if isinstance(value, list):
        return " ".join(str(item).strip() for item in value if str(item).strip()).strip()
    if value is None:
        return ""
    return str(value).strip()


def _choose_annotation(task: dict[str, Any]) -> dict[str, Any] | None:
    annotations = [item for item in (task.get("annotations") or []) if not item.get("was_cancelled")]
    if not annotations:
        return None
    annotations.sort(key=lambda item: (item.get("updated_at") or "", item.get("created_at") or "", item.get("id") or 0))
    return annotations[-1]


def _parse_training_annotation(annotation: dict[str, Any]) -> tuple[list[str], int]:
    results = annotation.get("result") or []
    region_map: dict[str, dict[str, Any]] = {}
    overall_transcripts: list[str] = []

    for item in results:
        item_type = item.get("type")
        value = item.get("value") or {}
        result_id = str(item.get("id") or "")

        if item_type == "textarea":
            text = _normalize_text(value.get("text"))
            if result_id:
                region = region_map.setdefault(result_id, {"id": result_id})
                if text:
                    region["transcription"] = text
            elif text:
                overall_transcripts.append(text)

        if not result_id:
            continue

        region = region_map.setdefault(result_id, {"id": result_id})
        if "start" in value:
            region["start"] = value.get("start")
        if "end" in value:
            region["end"] = value.get("end")
        if item_type == "labels":
            labels = value.get("labels") or []
            if labels and item.get("from_name") == "speaker":
                region["speaker"] = labels[0]

    segment_texts = []
    for region in region_map.values():
        text = region.get("transcription")
        if not text:
            continue
        if region.get("speaker") or region.get("start") is not None or region.get("end") is not None:
            segment_texts.append(text)

    if segment_texts:
        return segment_texts, len(segment_texts)
    if overall_transcripts:
        return overall_transcripts, 0

    fallback_texts = [region["transcription"] for region in region_map.values() if region.get("transcription")]
    return fallback_texts, len(fallback_texts)


def _extract_hotwords(texts: list[str], limit: int = 200) -> list[str]:
    counter: Counter[str] = Counter()
    for text in texts:
        tokens = re.findall(r"[A-Za-z][A-Za-z'-]{2,}", text)
        for token in tokens:
            lowered = token.lower()
            if lowered in STOPWORDS:
                continue
            counter[lowered] += 1

    hotwords = [word for word, count in counter.most_common() if count >= 2]
    return hotwords[:limit]


def _models_root_and_current_dir() -> tuple[Path, Path]:
    configured_path = Path(ASR_ADAPTATION_DIR) if ASR_ADAPTATION_DIR else Path("/opt/workbench-models/current")
    if configured_path.name == "current":
        return configured_path.parent, configured_path
    return configured_path.parent, configured_path


def _write_adaptation_package(
    version: str,
    project_ref: str,
    transcript_corpus: list[str],
    task_count: int,
    segment_count: int,
) -> dict[str, Any]:
    models_root, current_dir = _models_root_and_current_dir()
    version_dir = models_root / version
    hotwords = _extract_hotwords(transcript_corpus)
    generated_at = datetime.now(timezone.utc).isoformat()

    version_dir.mkdir(parents=True, exist_ok=True)
    (version_dir / "hotwords.txt").write_text("\n".join(hotwords) + ("\n" if hotwords else ""), encoding="utf-8")
    (version_dir / "adaptation.json").write_text(
        json.dumps(
            {
                "version": version,
                "generated_at": generated_at,
                "base_model": MODEL_VERSION,
                "adaptation_type": "hotword-adaptation",
                "source_project": project_ref,
                "task_count": task_count,
                "segment_count": segment_count,
                "hotword_count": len(hotwords),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    (version_dir / "README.md").write_text(
        "\n".join(
            [
                f"# {version}",
                "",
                "Generated by ML backend /train.",
                "",
                "- The package is derived from the latest non-cancelled annotations.",
                "- The active package is read dynamically by the prediction backend.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    if current_dir.exists():
        shutil.rmtree(current_dir)
    shutil.copytree(version_dir, current_dir)

    return {
        "version": version,
        "hotword_count": len(hotwords),
        "task_count": task_count,
        "segment_count": segment_count,
        "model_dir": str(version_dir),
        "current_dir": str(current_dir),
    }


def _train_from_annotations(payload: TrainPayload) -> dict[str, Any]:
    transcript_corpus: list[str] = []
    task_count = 0
    segment_count = 0

    for task in payload.annotations:
        annotation = _choose_annotation(task)
        if not annotation:
            continue
        task_count += 1
        texts, segments = _parse_training_annotation(annotation)
        transcript_corpus.extend(texts)
        segment_count += segments

    if not transcript_corpus:
        raise HTTPException(status_code=400, detail="No usable annotation transcripts were found for training")

    version = f"adapt-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    project_ref = str(payload.project or "unknown-project")
    with _MODEL_PREDICT_LOCK:
        package = _write_adaptation_package(version, project_ref, transcript_corpus, task_count, segment_count)

    return {
        "status": "ok",
        "job_id": version,
        "model_version": _resolved_model_version(),
        **package,
    }


@app.on_event("startup")
def startup_event() -> None:
    ensure_model_ready()


@app.get("/health")
def health() -> dict[str, Any]:
    if not STATE["model_ready"]:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "STARTING",
                "warmup_error": STATE.get("warmup_error"),
            },
        )

    return {
        "status": "UP",
        "ready": True,
        "model_version": _resolved_model_version(),
        "model_id": ASR_MODEL_ID,
        "device": ASR_DEVICE,
        "label_studio_url": STATE.get("label_studio_url"),
        "from_name": STATE.get("from_name"),
        "to_name": STATE.get("to_name"),
        "adaptation_dir": ASR_ADAPTATION_DIR or None,
        "prewarm_enabled": ASR_PREWARM,
    }


@app.post("/setup")
def setup(payload: SetupPayload) -> dict[str, Any]:
    STATE["label_studio_url"] = _normalize_url(payload.hostname)
    STATE["access_token"] = payload.access_token
    STATE["schema"] = payload.schema
    from_name, to_name = _parse_label_config(payload.schema)
    STATE["from_name"] = from_name
    STATE["to_name"] = to_name
    return {"status": "ok", "from_name": from_name, "to_name": to_name, "model_version": _resolved_model_version()}


@app.post("/validate")
def validate(payload: ValidatePayload) -> dict[str, Any]:
    if payload.config:
        _parse_label_config(payload.config)
    return {"valid": True}


@app.get("/versions")
def versions() -> dict[str, Any]:
    return {"versions": [_resolved_model_version()]}


@app.post("/predict")
def predict(payload: PredictPayload) -> dict[str, Any]:
    label_config = payload.label_config or STATE.get("schema")
    if label_config:
        from_name, to_name = _parse_label_config(label_config)
        STATE["from_name"] = from_name
        STATE["to_name"] = to_name
        STATE["schema"] = label_config

    predictions = [_predict_single(task, _resolve_hotwords()) for task in payload.tasks]
    return {"results": predictions}


@app.post("/train")
def train(payload: TrainPayload) -> dict[str, Any]:
    return _train_from_annotations(payload)


@app.post("/sync")
def sync(payload: SyncPayload) -> dict[str, Any]:
    sync_path = _write_sync_payload(payload)
    return {
        "status": "ok",
        "project": payload.project,
        "task_count": len(payload.tasks),
        "annotation_count": len(payload.annotations),
        "sync_path": str(sync_path),
    }
