import io
import logging
import threading
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from PIL import Image

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ImageModelUnavailable(Exception):
    """Raised when the image model cannot be loaded, executed, or processed."""


@dataclass(frozen=True)
class ImageVerdict:
    accepted: bool
    category: str | None
    confidence: float | None
    needs_review: bool
    reason: str


MODEL_CLASSES: list[str] = [
    "garbage",
    "other",
    "pothole",
    "waterlogging",
]

CATEGORY_MAP: dict[str, str] = {
    "garbage": "Solid Waste & Garbage",
    "pothole": "Potholes & Road Damage",
    "waterlogging": "Waterlogging & Drainage",
}

_model_lock = threading.Lock()


def is_available() -> bool:
    """Check if the image model is enabled and its weights file exists."""
    settings = get_settings()
    if not settings.image_model_enabled:
        return False
    return Path(settings.image_model_path).is_file()


@lru_cache(maxsize=1)
def _load_model() -> Any:
    """Load the Keras model with caching and thread-safety."""
    with _model_lock:
        settings = get_settings()
        path = settings.image_model_path
        file_name = Path(path).name
        try:
            if not Path(path).is_file():
                raise FileNotFoundError(f"Model file '{file_name}' not found")
            import keras

            try:
                return keras.models.load_model(path, compile=False)
            except TypeError:
                return keras.models.load_model(path)
        except ImageModelUnavailable:
            raise
        except Exception as exc:
            raise ImageModelUnavailable(
                f"Model file '{file_name}' unavailable: {type(exc).__name__}"
            ) from exc


def warm_up() -> bool:
    """Run an initial inference pass to warm up model runtime."""
    if not is_available():
        return False
    try:
        model = _load_model()
        import numpy as np

        zero_img = np.zeros((1, 224, 224, 3), dtype=np.float32)
        try:
            model(zero_img, training=False)
        except Exception:
            model.predict(zero_img, verbose=0)
        return True
    except ImageModelUnavailable as exc:
        logger.warning("Image model warm up failed: %s", type(exc).__name__)
        return False
    except Exception as exc:
        logger.warning("Image model warm up failed: %s", type(exc).__name__)
        return False


def _preprocess(pil_rgb_image: Image.Image) -> Any:
    """Resize image to (224, 224) float32 raw 0-255 pixels shape (1, 224, 224, 3)."""
    import numpy as np

    resized = pil_rgb_image.resize((224, 224))
    return np.array(resized, dtype=np.float32)[np.newaxis, ...]


def interpret(
    probs: list[float],
    margin: float | None = None,
) -> ImageVerdict:
    """Interpret 4-class probabilities into an ImageVerdict."""
    if len(probs) != len(MODEL_CLASSES):
        raise ImageModelUnavailable(
            f"Expected {len(MODEL_CLASSES)} model outputs, got {len(probs)}"
        )

    settings = get_settings()
    reject_threshold = settings.image_reject_threshold
    review_margin = (
        margin if margin is not None else settings.image_review_margin
    )

    top_idx = max(range(len(probs)), key=lambda i: probs[i])
    top_class = MODEL_CLASSES[top_idx]
    top_prob = float(probs[top_idx])

    if top_class == "other" or top_prob < reject_threshold:
        return ImageVerdict(
            accepted=False,
            category=None,
            confidence=None,
            needs_review=False,
            reason="not accepted by the model",
        )

    category = CATEGORY_MAP[top_class]

    # Compute review margin over the THREE category probabilities only
    # (garbage, pothole, waterlogging), not including "other".
    cat_probs = [
        float(probs[i])
        for i, name in enumerate(MODEL_CLASSES)
        if name != "other"
    ]
    sorted_cat_probs = sorted(cat_probs, reverse=True)
    top1 = sorted_cat_probs[0]
    top2 = sorted_cat_probs[1] if len(sorted_cat_probs) > 1 else 0.0

    needs_review = (top1 - top2) < review_margin

    return ImageVerdict(
        accepted=True,
        category=category,
        confidence=top_prob,
        needs_review=needs_review,
        reason="accepted",
    )


def predict(data: bytes) -> ImageVerdict:
    """Run end-to-end inference on raw image bytes."""
    try:
        pil_image = Image.open(io.BytesIO(data))
        pil_image.load()
        pil_rgb = pil_image.convert("RGB")
    except Exception as exc:
        logger.warning("Image decode failed: %s", type(exc).__name__)
        raise ImageModelUnavailable(
            f"Image decode failed: {type(exc).__name__}"
        ) from exc

    settings = get_settings()
    width, height = pil_rgb.size
    if min(width, height) < settings.image_min_side_px:
        return ImageVerdict(
            accepted=False,
            category=None,
            confidence=None,
            needs_review=False,
            reason="image too small",
        )

    try:
        x = _preprocess(pil_rgb)
        model = _load_model()
        try:
            out = model(x, training=False)
        except Exception:
            out = model.predict(x, verbose=0)

        import numpy as np

        probs_arr = np.array(out).reshape(-1)
        if probs_arr.size != len(MODEL_CLASSES):
            raise ImageModelUnavailable(
                f"Expected {len(MODEL_CLASSES)} model outputs, got {probs_arr.size}"
            )
        probs = [float(p) for p in probs_arr]

        return interpret(probs)
    except ImageModelUnavailable:
        raise
    except Exception as exc:
        logger.warning("Image prediction failed: %s", type(exc).__name__)
        raise ImageModelUnavailable(
            f"Image prediction failed: {type(exc).__name__}"
        ) from exc
