"""Classification service for citizen grievances.

This module provides grievance classification with a keyword-based heuristic stub
(model name: 'stub-keywords-v1') that does NOT inspect image pixels; the image stub
only reads the optional hint (photo caption). Real ML/vision models can be registered
at runtime via set_image_classifier and set_text_classifier.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from app.core.categories import CATEGORIES
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ImageNotAccepted(Exception):
    """Raised when an uploaded photo cannot be processed or accepted by the classifier."""


class TextOutOfScope(Exception):
    """Raised when text is classified as Out of Scope by the text classifier."""

    def __init__(
        self,
        message: str = "Text is out of scope",
        confidence: float | None = None,
    ) -> None:
        super().__init__(message)
        self.confidence = confidence
        self.out_of_scope = True


ClassifierCallable = Callable[..., tuple[str, float]]

_image_classifier: ClassifierCallable | None = None
_text_classifier: ClassifierCallable | None = None

IMAGE_KEYWORDS: dict[str, list[str]] = {
    "Solid Waste & Garbage": ["garbage", "waste", "trash", "dump", "litter", "bin"],
    "Potholes & Road Damage": ["pothole", "road", "crack", "damage", "asphalt"],
    "Waterlogging & Drainage": ["water", "flood", "drain", "sewage", "overflow", "waterlog"],
}

TEXT_KEYWORDS: dict[str, list[str]] = {
    "Streetlight": [
        "streetlight",
        "street light",
        "lamp",
        "light",
        "power",
        "electric",
        "transformer",
        "wire",
    ],
    "Illegal Encroachment": ["encroach", "hawker", "footpath", "stall", "vendor", "illegal"],
    "Stray Animals & Pest Control": [
        "stray",
        "dog",
        "cattle",
        "cow",
        "monkey",
        "pest",
        "mosquito",
        "rat",
        "snake",
    ],
}


@dataclass(frozen=True)
class Prediction:
    category: str
    confidence: float
    source: str
    model: str
    needs_review: bool = False
    out_of_scope: bool = False


def set_image_classifier(fn_or_none: ClassifierCallable | None) -> None:
    global _image_classifier
    _image_classifier = fn_or_none


def set_text_classifier(fn_or_none: ClassifierCallable | None) -> None:
    global _text_classifier
    _text_classifier = fn_or_none


def categories_for(input_type: str) -> list[str]:
    return [name for name, info in CATEGORIES.items() if info.input_type == input_type]


def is_confident(pred: Prediction) -> bool:
    if pred.needs_review:
        return False
    settings = get_settings()
    return pred.confidence >= settings.ai_confidence_threshold


def _stub_classify(raw_text: str | None, input_type: str) -> Prediction:
    allowed_cats = categories_for(input_type)
    default_cat = allowed_cats[0]

    if not raw_text or not raw_text.strip():
        return Prediction(
            category=default_cat,
            confidence=0.30,
            source=input_type,
            model="stub-keywords-v1",
        )

    text_lower = raw_text.lower()
    keyword_map = IMAGE_KEYWORDS if input_type == "image" else TEXT_KEYWORDS

    best_cat = default_cat
    max_hits = 0

    for cat in allowed_cats:
        kws = keyword_map.get(cat, [])
        hits = sum(1 for kw in kws if kw in text_lower)
        if hits > max_hits:
            max_hits = hits
            best_cat = cat

    if max_hits == 0:
        return Prediction(
            category=default_cat,
            confidence=0.30,
            source=input_type,
            model="stub-keywords-v1",
        )

    conf = min(0.95, 0.80 + 0.05 * (max_hits - 1))
    return Prediction(
        category=best_cat,
        confidence=round(conf, 4),
        source=input_type,
        model="stub-keywords-v1",
    )


def classify_image(data: bytes, hint: str | None = None) -> Prediction:
    if _image_classifier is not None:
        try:
            try:
                res = _image_classifier(data, hint)
            except TypeError:
                res = _image_classifier(data)

            if (
                isinstance(res, tuple)
                and len(res) == 2
                and isinstance(res[0], str)
                and isinstance(res[1], (int, float))
            ):
                cat, conf = res[0], float(res[1])
                if cat in categories_for("image") and 0.0 <= conf <= 1.0:
                    return Prediction(
                        category=cat,
                        confidence=conf,
                        source="image",
                        model="custom",
                    )
            logger.warning("Custom image classifier returned invalid output: %r", res)
        except Exception as exc:
            logger.warning("Custom image classifier raised exception: %s", exc)

    from app.services import image_model_service

    if image_model_service.is_available():
        try:
            verdict = image_model_service.predict(data)
            if not verdict.accepted:
                raise ImageNotAccepted(verdict.reason)
            return Prediction(
                category=verdict.category,  # type: ignore[arg-type]
                confidence=verdict.confidence,  # type: ignore[arg-type]
                source="image",
                model="mobilenetv2-v2",
                needs_review=verdict.needs_review,
            )
        except ImageNotAccepted:
            raise
        except image_model_service.ImageModelUnavailable as exc:
            logger.warning(
                "Image model unavailable, falling back to stub: %s",
                type(exc).__name__,
            )
        except Exception as exc:
            logger.warning(
                "Unexpected error in image model, falling back to stub: %s",
                type(exc).__name__,
            )

    return _stub_classify(hint, "image")


def classify_text(text: str) -> Prediction:
    if _text_classifier is not None:
        try:
            res = _text_classifier(text)

            # Check for TextPrediction or dict result
            if getattr(res, "kind", None) == "out_of_scope" or (
                isinstance(res, dict) and res.get("kind") == "out_of_scope"
            ):
                raise TextOutOfScope(confidence=getattr(res, "confidence", None))

            if getattr(res, "kind", None) == "category":
                cat = getattr(res, "category", None)
                conf = float(getattr(res, "confidence", 0.0))
                if cat in categories_for("text") and 0.0 <= conf <= 1.0:
                    return Prediction(
                        category=cat,
                        confidence=conf,
                        source="text",
                        model="distilbert",
                    )
                logger.warning(
                    "Custom text classifier returned invalid category: %r", cat
                )
                return _stub_classify(text, "text")

            # Check for tuple (category, confidence)
            if (
                isinstance(res, tuple)
                and len(res) == 2
                and isinstance(res[0], str)
                and isinstance(res[1], (int, float))
            ):
                cat, conf = res[0], float(res[1])
                if cat == "Out of Scope":
                    raise TextOutOfScope(confidence=conf)
                if cat in categories_for("text") and 0.0 <= conf <= 1.0:
                    return Prediction(
                        category=cat,
                        confidence=conf,
                        source="text",
                        model="custom",
                    )
            logger.warning("Custom text classifier returned invalid output: %r", res)
        except TextOutOfScope:
            raise
        except Exception as exc:
            logger.warning("Custom text classifier raised exception: %s", exc)

    return _stub_classify(text, "text")
