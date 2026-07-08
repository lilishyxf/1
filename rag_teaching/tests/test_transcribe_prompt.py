import transcribe


class FakeSegment:
    text = "ok"


class FakeWhisperModel:
    def __init__(self):
        self.kwargs = None

    def transcribe(self, path, **kwargs):
        self.kwargs = kwargs
        return [FakeSegment()], None


def test_transcribe_uses_domain_terms_in_initial_prompt(monkeypatch):
    fake_model = FakeWhisperModel()
    monkeypatch.setattr(transcribe, "_get_model", lambda: fake_model)

    result = transcribe.transcribe("NewProduct lesson.mp4")

    assert result == "ok"
    prompt = fake_model.kwargs["initial_prompt"]
    assert "Agent" in prompt
    assert "Claude" in prompt
    assert "Marvis" in prompt
    assert "NewProduct" in prompt
    assert fake_model.kwargs["language"] == "zh"
    assert fake_model.kwargs["task"] == "transcribe"


def test_transcribe_includes_runtime_course_terms_in_initial_prompt(monkeypatch):
    fake_model = FakeWhisperModel()
    monkeypatch.setattr(transcribe, "_get_model", lambda: fake_model)

    result = transcribe.transcribe("lesson.mp4", extra_terms=["热机效率", "柴油机"])

    assert result == "ok"
    prompt = fake_model.kwargs["initial_prompt"]
    assert "热机效率" in prompt
    assert "柴油机" in prompt
