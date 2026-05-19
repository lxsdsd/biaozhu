import importlib.util
import sys
import types
import uuid
from pathlib import Path

BACKEND_PATH = Path(__file__).resolve().parent / 'backend.py'


class FakeModel:
    def __init__(self):
        self.calls = 0

    def generate(self, *args, **kwargs):
        self.calls += 1
        return [{'text': '<|HAPPY|><|BGM|> cached transcript'}]


def load_backend_module(monkeypatch, tmp_path, ttl='300'):
    fake_model = FakeModel()
    monkeypatch.setitem(sys.modules, 'funasr', types.SimpleNamespace(AutoModel=lambda **kwargs: fake_model))
    monkeypatch.setenv('ASR_ADAPTATION_DIR', str(tmp_path / 'models' / 'current'))
    monkeypatch.setenv('SYNC_DATA_DIR', str(tmp_path / 'sync'))
    monkeypatch.setenv('PREDICTION_CACHE_TTL_SECONDS', ttl)

    module_name = f'test_backend_{uuid.uuid4().hex}'
    spec = importlib.util.spec_from_file_location(module_name, BACKEND_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'ensure_model_ready', lambda: None)
    return module, fake_model


def test_predict_single_uses_cache(monkeypatch, tmp_path):
    backend, fake_model = load_backend_module(monkeypatch, tmp_path)
    audio_path = tmp_path / 'sample.wav'
    audio_path.write_bytes(b'RIFF')

    monkeypatch.setattr(backend, '_download_audio', lambda task: audio_path)
    monkeypatch.setattr(backend, '_task_audio_url', lambda task: 'http://example.com/audio.wav')

    task = {'data': {'audio': 'http://example.com/audio.wav'}}
    first = backend._predict_single(task, 'lesson')
    second = backend._predict_single(task, 'lesson')

    assert fake_model.calls == 1
    assert first == second
    assert first['result'][0]['value']['text'] == ['cached transcript']


def test_predict_single_adds_summary_and_event_region(monkeypatch, tmp_path):
    backend, _ = load_backend_module(monkeypatch, tmp_path)
    audio_path = tmp_path / 'sample.wav'
    audio_path.write_bytes(b'RIFF')

    backend.STATE["schema"] = """
    <View>
      <AudioPlus name="audio" value="$audio" />
      <TextArea name="suggested_transcript" toName="audio" />
      <TextArea name="model_summary" toName="audio" />
      <Choices name="emotion" toName="audio" choice="single" />
      <Choices name="suggested_audio_events" toName="audio" choice="multiple" />
      <Labels name="event_region" toName="audio" />
    </View>
    """
    backend.STATE["to_name"] = "audio"

    monkeypatch.setattr(backend, '_download_audio', lambda task: audio_path)
    monkeypatch.setattr(backend, '_task_audio_url', lambda task: 'http://example.com/audio.wav')
    monkeypatch.setattr(backend, '_audio_duration_seconds', lambda path: 12.5)

    prediction = backend._predict_single({'data': {'audio': 'http://example.com/audio.wav'}}, 'lesson')
    result = prediction["result"]
    by_name = {}
    for item in result:
        by_name.setdefault(item["from_name"], []).append(item)

    assert by_name["suggested_transcript"][0]["value"]["text"] == ["cached transcript"]
    assert by_name["emotion"][0]["value"]["choices"] == ["Positive"]
    assert by_name["suggested_audio_events"][0]["value"]["choices"] == ["Music"]
    assert "模型建议情绪: Positive" in by_name["model_summary"][0]["value"]["text"][0]
    assert "模型建议事件: Music" in by_name["model_summary"][0]["value"]["text"][0]
    assert by_name["event_region"][0]["value"]["start"] == 0
    assert by_name["event_region"][0]["value"]["end"] == 12.5
    assert by_name["event_region"][0]["value"]["labels"] == ["Music"]


def test_sync_writes_payload(monkeypatch, tmp_path):
    backend, _ = load_backend_module(monkeypatch, tmp_path)

    payload = backend.SyncPayload(
        project=1,
        tasks=[{'data': {'audio': 'demo.wav'}}],
        annotations=[{'result': [{'id': 'r1'}]}],
        params={'source': 'unit-test'},
    )

    result = backend.sync(payload)
    sync_path = Path(result['sync_path'])

    assert result['status'] == 'ok'
    assert result['task_count'] == 1
    assert result['annotation_count'] == 1
    assert sync_path.exists()
    assert (sync_path.parent / 'latest.json').exists()
