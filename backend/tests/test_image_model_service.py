import io

import pytest
from PIL import Image

from app.core.config import get_settings
from app.services import image_model_service
from app.services.image_model_service import (
    CATEGORY_MAP,
    MODEL_CLASSES,
    ImageModelUnavailable,
    interpret,
)


def _make_jpeg_bytes(width: int, height: int, color=(200, 200, 200)) -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_interpret_category_mapping_order():
    assert MODEL_CLASSES == ["garbage", "other", "pothole", "waterlogging"]

    # Index 0 -> garbage -> "Solid Waste & Garbage"
    v0 = interpret([0.8, 0.1, 0.05, 0.05])
    assert v0.accepted is True
    assert v0.category == CATEGORY_MAP["garbage"]
    assert v0.category == "Solid Waste & Garbage"
    assert v0.confidence == pytest.approx(0.8)

    # Index 2 -> pothole -> "Potholes & Road Damage"
    v2 = interpret([0.05, 0.1, 0.8, 0.05])
    assert v2.accepted is True
    assert v2.category == CATEGORY_MAP["pothole"]
    assert v2.category == "Potholes & Road Damage"
    assert v2.confidence == pytest.approx(0.8)

    # Index 3 -> waterlogging -> "Waterlogging & Drainage"
    v3 = interpret([0.05, 0.1, 0.05, 0.8])
    assert v3.accepted is True
    assert v3.category == CATEGORY_MAP["waterlogging"]
    assert v3.category == "Waterlogging & Drainage"
    assert v3.confidence == pytest.approx(0.8)


def test_interpret_rejection_thresholds_and_other():
    # Predicted class "other" is rejected even with high confidence
    v_other = interpret([0.1, 0.7, 0.1, 0.1])
    assert v_other.accepted is False
    assert v_other.category is None
    assert v_other.confidence is None
    assert v_other.needs_review is False
    assert v_other.reason == "not accepted by the model"

    # Top prob 0.55 (< 0.60 threshold) is rejected even for a valid category
    v_low = interpret([0.55, 0.15, 0.15, 0.15])
    assert v_low.accepted is False
    assert v_low.category is None
    assert v_low.confidence is None
    assert v_low.needs_review is False
    assert v_low.reason == "not accepted by the model"

    # Borderline 0.59 rejected
    v_border = interpret([0.59, 0.20, 0.11, 0.10])
    assert v_border.accepted is False
    assert v_border.reason == "not accepted by the model"


def test_interpret_review_margin_and_confidence():
    # Clear winner (0.85 garbage) -> diff 0.85 - 0.05 = 0.80 >= 0.40 -> needs_review False
    v_clear = interpret([0.85, 0.05, 0.05, 0.05], margin=0.4)
    assert v_clear.accepted is True
    assert v_clear.category == "Solid Waste & Garbage"
    assert v_clear.confidence == pytest.approx(0.85)
    assert v_clear.needs_review is False
    assert v_clear.reason == "accepted"

    # Close contest (0.65 garbage vs 0.30 pothole) -> diff 0.35 < 0.40 -> needs_review True
    v_close = interpret([0.65, 0.05, 0.30, 0.00], margin=0.4)
    assert v_close.accepted is True
    assert v_close.category == "Solid Waste & Garbage"
    assert v_close.confidence == pytest.approx(0.65)
    assert v_close.needs_review is True
    assert v_close.reason == "accepted"

    # Margin rule evaluates strictly over the 3 grievance categories, excluding "other"
    # Garbage 0.65, Other 0.30, Pothole 0.03, Waterlogging 0.02
    # If "other" were counted: diff 0.65 - 0.30 = 0.35 (< 0.40) -> would be True.
    # Over 3 categories only: top1=0.65, top2=0.03 -> diff 0.62 (>= 0.40) -> needs_review False!
    v_ignore_other = interpret([0.65, 0.30, 0.03, 0.02], margin=0.4)
    assert v_ignore_other.accepted is True
    assert v_ignore_other.category == "Solid Waste & Garbage"
    assert v_ignore_other.needs_review is False


def test_interpret_wrong_output_length_raises():
    with pytest.raises(ImageModelUnavailable):
        interpret([0.8, 0.1, 0.1])

    with pytest.raises(ImageModelUnavailable):
        interpret([0.2, 0.2, 0.2, 0.2, 0.2])


def test_predict_rejects_small_image_without_loading_model(monkeypatch):
    def fake_load():
        raise AssertionError("_load_model must not be called for small images")

    monkeypatch.setattr(image_model_service, "_load_model", fake_load)

    small_jpeg = _make_jpeg_bytes(90, 300)
    verdict = image_model_service.predict(small_jpeg)
    assert verdict.accepted is False
    assert verdict.category is None
    assert verdict.confidence is None
    assert verdict.needs_review is False
    assert verdict.reason == "image too small"


def test_predict_undecodable_bytes_raises():
    with pytest.raises(ImageModelUnavailable):
        image_model_service.predict(b"not-a-valid-image-bytes")


def test_predict_with_fake_model_accepted(monkeypatch):
    import numpy as np

    def fake_model(x, **kw):
        return np.array([[0.05, 0.1, 0.8, 0.05]])

    monkeypatch.setattr(image_model_service, "_load_model", lambda: fake_model)
    monkeypatch.setattr(
        image_model_service,
        "_preprocess",
        lambda img: np.zeros((1, 224, 224, 3), dtype=np.float32),
    )

    jpeg_bytes = _make_jpeg_bytes(300, 300)
    verdict = image_model_service.predict(jpeg_bytes)
    assert verdict.accepted is True
    assert verdict.category == "Potholes & Road Damage"
    assert verdict.confidence == pytest.approx(0.8)
    assert verdict.needs_review is False
    assert verdict.reason == "accepted"


def test_predict_with_fake_model_rejected_other(monkeypatch):
    import numpy as np

    def fake_model(x, **kw):
        return np.array([[0.1, 0.7, 0.1, 0.1]])

    monkeypatch.setattr(image_model_service, "_load_model", lambda: fake_model)
    monkeypatch.setattr(
        image_model_service,
        "_preprocess",
        lambda img: np.zeros((1, 224, 224, 3), dtype=np.float32),
    )

    jpeg_bytes = _make_jpeg_bytes(300, 300)
    verdict = image_model_service.predict(jpeg_bytes)
    assert verdict.accepted is False
    assert verdict.category is None
    assert verdict.confidence is None
    assert verdict.reason == "not accepted by the model"


def test_predict_with_fake_model_rejected_low_prob(monkeypatch):
    import numpy as np

    def fake_model(x, **kw):
        return np.array([[0.55, 0.15, 0.15, 0.15]])

    monkeypatch.setattr(image_model_service, "_load_model", lambda: fake_model)
    monkeypatch.setattr(
        image_model_service,
        "_preprocess",
        lambda img: np.zeros((1, 224, 224, 3), dtype=np.float32),
    )

    jpeg_bytes = _make_jpeg_bytes(300, 300)
    verdict = image_model_service.predict(jpeg_bytes)
    assert verdict.accepted is False
    assert verdict.category is None
    assert verdict.confidence is None
    assert verdict.reason == "not accepted by the model"


def test_predict_with_fake_model_wrong_length_raises(monkeypatch):
    import numpy as np

    def fake_model(x, **kw):
        return np.array([[0.5, 0.5]])

    monkeypatch.setattr(image_model_service, "_load_model", lambda: fake_model)
    monkeypatch.setattr(
        image_model_service,
        "_preprocess",
        lambda img: np.zeros((1, 224, 224, 3), dtype=np.float32),
    )

    jpeg_bytes = _make_jpeg_bytes(300, 300)
    with pytest.raises(ImageModelUnavailable):
        image_model_service.predict(jpeg_bytes)


def test_is_available_checks(monkeypatch):
    # False because IMAGE_MODEL_ENABLED="false" in conftest
    assert image_model_service.is_available() is False

    # False when enabled but path does not exist
    settings = get_settings()
    monkeypatch.setattr(settings, "image_model_enabled", True)
    monkeypatch.setattr(
        settings, "image_model_path", "/app/non_existent_model_file.keras"
    )
    assert image_model_service.is_available() is False


def test_preprocess_contract():
    white_img = Image.new("RGB", (300, 300), (255, 255, 255))
    x = image_model_service._preprocess(white_img)
    assert x.shape == (1, 224, 224, 3)
    assert str(x.dtype) == "float32"
    assert x.min() >= 0.0 and x.max() <= 255.0
    assert x.max() > 250.0


def test_warm_up_when_unavailable():
    assert image_model_service.warm_up() is False
