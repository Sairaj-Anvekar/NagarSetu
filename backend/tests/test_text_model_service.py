import pytest

from app.core.config import get_settings
from app.services import text_model_service
from app.services.text_model_service import (
    OUT_OF_SCOPE,
    TextModelUnavailable,
    is_available,
    predict,
    reset_cache,
    set_cached_model_and_tokenizer,
    warm_up,
)


class FakeTokenizer:
    def __init__(self):
        self.last_kwargs = {}
        self.last_text = ""

    def __call__(self, text: str, **kwargs):
        self.last_text = text
        self.last_kwargs = kwargs
        return {"input_ids": [101, 102]}


class FakeConfig:
    def __init__(self, id2label=None):
        self.id2label = id2label if id2label is not None else {
            0: "Streetlight",
            1: "Illegal Encroachment",
            2: "Stray Animals & Pest Control",
            3: OUT_OF_SCOPE,
        }


class FakeModel:
    def __init__(self, logits: list[float], id2label=None):
        self.logits = [logits]
        self.config = FakeConfig(id2label)
        self.eval_called = False

    def eval(self):
        self.eval_called = True

    def __call__(self, **kwargs):
        class Outputs:
            pass

        out = Outputs()
        out.logits = self.logits
        return out


@pytest.fixture(autouse=True)
def cleanup_cache():
    reset_cache()
    yield
    reset_cache()


def test_module_imports_without_torch():
    # text_model_service was imported at the top of this file without requiring torch
    assert hasattr(text_model_service, "predict")
    assert hasattr(text_model_service, "is_available")
    assert text_model_service.OUT_OF_SCOPE == "Out of Scope"


def test_is_available_when_directory_missing(monkeypatch, tmp_path):
    missing_dir = tmp_path / "does_not_exist"
    settings = get_settings().model_copy(
        update={"text_model_path": str(missing_dir), "text_model_enabled": True}
    )
    monkeypatch.setattr("app.services.text_model_service.get_settings", lambda: settings)

    assert is_available() is False


def test_is_available_when_flag_disabled(monkeypatch, tmp_path):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    (model_dir / "model.safetensors").write_text("fake_weights")
    (model_dir / "config.json").write_text("{}")

    settings = get_settings().model_copy(
        update={"text_model_path": str(model_dir), "text_model_enabled": False}
    )
    monkeypatch.setattr("app.services.text_model_service.get_settings", lambda: settings)

    assert is_available() is False


def test_is_available_when_files_present(monkeypatch, tmp_path):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    (model_dir / "model.safetensors").write_text("fake_weights")
    (model_dir / "config.json").write_text("{}")

    settings = get_settings().model_copy(
        update={"text_model_path": str(model_dir), "text_model_enabled": True}
    )
    monkeypatch.setattr("app.services.text_model_service.get_settings", lambda: settings)

    assert is_available() is True


def test_is_available_when_one_file_missing(monkeypatch, tmp_path):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    (model_dir / "config.json").write_text("{}")

    settings = get_settings().model_copy(
        update={"text_model_path": str(model_dir), "text_model_enabled": True}
    )
    monkeypatch.setattr("app.services.text_model_service.get_settings", lambda: settings)

    assert is_available() is False


def test_predict_each_of_the_3_labels():
    tok = FakeTokenizer()

    # Index 0 -> "Streetlight"
    set_cached_model_and_tokenizer(tok, FakeModel([5.0, 1.0, 0.0, -1.0]))
    res0 = predict("the street light is broken")
    assert res0.kind == "category"
    assert res0.category == "Streetlight"
    assert 0.0 <= res0.confidence <= 1.0
    assert res0["kind"] == "category"
    assert res0["category"] == "Streetlight"

    # Index 1 -> "Illegal Encroachment"
    set_cached_model_and_tokenizer(tok, FakeModel([0.5, 6.0, 1.0, 0.0]))
    res1 = predict("vendors blocking pedestrian footpath")
    assert res1.kind == "category"
    assert res1.category == "Illegal Encroachment"
    assert 0.0 <= res1.confidence <= 1.0

    # Index 2 -> "Stray Animals & Pest Control"
    set_cached_model_and_tokenizer(tok, FakeModel([-1.0, 0.0, 7.0, 1.0]))
    res2 = predict("stray dogs aggressive near park")
    assert res2.kind == "category"
    assert res2.category == "Stray Animals & Pest Control"
    assert 0.0 <= res2.confidence <= 1.0


def test_predict_out_of_scope():
    tok = FakeTokenizer()
    # Index 3 -> "Out of Scope"
    set_cached_model_and_tokenizer(tok, FakeModel([0.0, 0.5, 0.2, 8.0]))
    res = predict("Can I get a trade license renewed online?")
    assert res.kind == "out_of_scope"
    assert res.category is None
    assert 0.0 <= res.confidence <= 1.0
    assert res["kind"] == "out_of_scope"
    assert res["category"] is None


def test_predict_string_keys_in_id2label():
    tok = FakeTokenizer()
    id2label_str = {
        "0": "Streetlight",
        "1": "Illegal Encroachment",
        "2": "Stray Animals & Pest Control",
        "3": OUT_OF_SCOPE,
    }
    set_cached_model_and_tokenizer(tok, FakeModel([6.0, 0.0, 0.0, 0.0], id2label=id2label_str))
    res = predict("dark street")
    assert res.kind == "category"
    assert res.category == "Streetlight"


def test_predict_tokenizer_parameters():
    tok = FakeTokenizer()
    set_cached_model_and_tokenizer(tok, FakeModel([1.0, 0.0, 0.0, 0.0]))
    predict("sample input text")
    assert tok.last_kwargs.get("max_length") == 128
    assert tok.last_kwargs.get("truncation") is True


def test_predict_model_error_raises_text_model_unavailable():
    tok = FakeTokenizer()

    class FailingModel:
        def __init__(self):
            self.config = FakeConfig()

        def __call__(self, **kwargs):
            raise RuntimeError("Inference tensor calculation error")

    set_cached_model_and_tokenizer(tok, FailingModel())
    with pytest.raises(TextModelUnavailable) as exc_info:
        predict("test text")
    assert "Inference tensor calculation error" in str(exc_info.value)


def test_predict_when_unloaded_and_unavailable(monkeypatch):
    monkeypatch.setattr("app.services.text_model_service.is_available", lambda: False)
    with pytest.raises(TextModelUnavailable):
        predict("any text")


def test_warm_up_success(monkeypatch):
    tok = FakeTokenizer()
    set_cached_model_and_tokenizer(tok, FakeModel([5.0, 1.0, 0.0, -1.0]))
    monkeypatch.setattr("app.services.text_model_service.is_available", lambda: True)
    assert warm_up() is True


def test_warm_up_failure_returns_false(monkeypatch):
    monkeypatch.setattr("app.services.text_model_service.is_available", lambda: False)
    assert warm_up() is False
