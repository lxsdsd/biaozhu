FROM asr-module:latest

WORKDIR /srv/backend

ARG ASR_MODEL_ID=iic/SenseVoiceSmall
ARG ASR_VAD_MODEL=fsmn-vad
ARG ASR_PUNC_MODEL=ct-punc
ENV ASR_MODEL_ID=${ASR_MODEL_ID}
ENV ASR_VAD_MODEL=${ASR_VAD_MODEL}
ENV ASR_PUNC_MODEL=${ASR_PUNC_MODEL}
ENV HF_ENDPOINT=https://hf-mirror.com

RUN python3 - <<'PY'
import funasr
import os

funasr.AutoModel(
    model=os.environ.get("ASR_MODEL_ID", "iic/SenseVoiceSmall"),
    vad_model=os.environ.get("ASR_VAD_MODEL", "fsmn-vad"),
    punc_model=os.environ.get("ASR_PUNC_MODEL", "ct-punc"),
    device="cpu",
    disable_update=True,
)
PY

COPY backend.py /srv/backend/backend.py
COPY README.md /srv/backend/README.md

EXPOSE 9090

CMD ["python3", "-m", "uvicorn", "backend:app", "--host", "0.0.0.0", "--port", "9090"]
