from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

OUT_OF_SCOPE = "Out of Scope"

DEFAULT_ID2LABEL: dict[int, str] = {
    0: "Streetlight",
    1: "Illegal Encroachment",
    2: "Stray Animals & Pest Control",
    3: OUT_OF_SCOPE,
}


class TextModelUnavailable(Exception):
    """Raised when the text model cannot be loaded or executed."""


class OutOfScopeError(Exception):
    """Raised when text classification predicts Out of Scope."""


@dataclass(frozen=True)
class TextPrediction:
    kind: str  # "category" or "out_of_scope"
    category: str | None = None
    confidence: float | None = None

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)


_model_lock = threading.Lock()
_cached_tokenizer: Any = None
_cached_model: Any = None


def is_available() -> bool:
    """Check if the text model is enabled and its required files exist.

    Does not require torch or transformers to be imported.
    """
    settings = get_settings()
    if not settings.text_model_enabled:
        return False
    model_dir = Path(settings.text_model_path)
    if not model_dir.is_dir():
        return False
    return (
        (model_dir / "model.safetensors").is_file()
        and (model_dir / "config.json").is_file()
    )


def reset_cache() -> None:
    """Reset cached model and tokenizer (useful for testing)."""
    global _cached_tokenizer, _cached_model
    with _model_lock:
        _cached_tokenizer = None
        _cached_model = None


def set_cached_model_and_tokenizer(tokenizer: Any, model: Any) -> None:
    """Inject a pre-loaded or mock tokenizer and model (useful for testing)."""
    global _cached_tokenizer, _cached_model
    with _model_lock:
        _cached_tokenizer = tokenizer
        _cached_model = model


def _load_model_and_tokenizer() -> tuple[Any, Any]:
    """Lazy-load the tokenizer and model once in a thread-safe manner."""
    global _cached_tokenizer, _cached_model
    if _cached_tokenizer is not None and _cached_model is not None:
        return _cached_tokenizer, _cached_model

    with _model_lock:
        if _cached_tokenizer is not None and _cached_model is not None:
            return _cached_tokenizer, _cached_model

        if not is_available():
            raise TextModelUnavailable(
                "Text model is disabled or model files are missing"
            )

        settings = get_settings()
        model_dir = Path(settings.text_model_path)

        try:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
        except ImportError as exc:
            raise TextModelUnavailable(
                f"transformers or torch not installed: {exc}"
            ) from exc

        try:
            tokenizer = AutoTokenizer.from_pretrained(
                str(model_dir),
                local_files_only=True,
            )
            # Explicitly load model without loading training_args.bin
            model = AutoModelForSequenceClassification.from_pretrained(
                str(model_dir),
                local_files_only=True,
            )
            model.eval()
            _cached_tokenizer = tokenizer
            _cached_model = model
            return _cached_tokenizer, _cached_model
        except Exception as exc:
            raise TextModelUnavailable(
                f"Failed to load text model: {exc}"
            ) from exc


def warm_up() -> bool:
    """Warm up the model runtime by executing a dummy prediction."""
    if not is_available():
        return False
    try:
        _load_model_and_tokenizer()
        predict("streetlight not working")
        return True
    except TextModelUnavailable as exc:
        logger.warning("Text model warm up failed: %s", exc)
        return False
    except Exception as exc:
        logger.warning("Text model warm up failed: %s", exc)
        return False


def _compute_softmax(logits_raw: Any) -> list[float]:
    """Compute softmax over a 1D sequence of logits in a robust way."""
    if hasattr(logits_raw, "detach"):
        logits_raw = logits_raw.detach().cpu()
    if hasattr(logits_raw, "tolist"):
        logits_list = logits_raw.tolist()
    else:
        logits_list = list(logits_raw)

    if logits_list and isinstance(logits_list[0], list):
        logits_list = logits_list[0]

    max_val = max(logits_list)
    exps = [math.exp(x - max_val) for x in logits_list]
    sum_exps = sum(exps)
    if sum_exps == 0.0:
        return [1.0 / len(logits_list)] * len(logits_list)
    return [x / sum_exps for x in exps]


def predict(text: str) -> TextPrediction:
    """Run inference on the input text using the fine-tuned DistilBERT model.

    Returns:
        TextPrediction with kind="category" or kind="out_of_scope".
    """
    try:
        tokenizer, model = _load_model_and_tokenizer()
    except TextModelUnavailable:
        raise
    except Exception as exc:
        raise TextModelUnavailable(f"Error accessing text model: {exc}") from exc

    try:
        try:
            import torch

            has_torch = True
        except ImportError:
            torch = None
            has_torch = False

        tok_kwargs: dict[str, Any] = {
            "max_length": 128,
            "truncation": True,
        }
        if has_torch:
            tok_kwargs["return_tensors"] = "pt"

        inputs = tokenizer(text, **tok_kwargs)

        if has_torch and torch is not None:
            with torch.no_grad():
                outputs = model(**inputs)
        else:
            outputs = model(**inputs)

        logits = getattr(outputs, "logits", outputs)
        probs = _compute_softmax(logits)

        if len(probs) != 4:
            raise TextModelUnavailable(
                f"Expected 4 class logits, got {len(probs)}"
            )

        top_idx = max(range(len(probs)), key=lambda i: probs[i])
        confidence = float(probs[top_idx])

        raw_id2label = getattr(getattr(model, "config", None), "id2label", None) or {}
        label = (
            raw_id2label.get(top_idx)
            or raw_id2label.get(str(top_idx))
            or DEFAULT_ID2LABEL.get(top_idx, OUT_OF_SCOPE)
        )

        if label == OUT_OF_SCOPE:
            return TextPrediction(
                kind="out_of_scope",
                category=None,
                confidence=confidence,
            )

        return TextPrediction(
            kind="category",
            category=label,
            confidence=confidence,
        )
    except TextModelUnavailable:
        raise
    except Exception as exc:
        raise TextModelUnavailable(f"Prediction failed: {exc}") from exc
