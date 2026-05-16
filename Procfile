"""
backend/services/gemini_service.py — Google Gemini AI food photo analysis.

Analyses an uploaded image and returns structured nutrition data.
Falls back gracefully to a "manual" action response on any error.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import types as genai_types
from PIL import Image, ImageOps
import io

log = logging.getLogger(__name__)

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL:   str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

# Confidence thresholds
CONF_LOW = 0.50   # below this → clarify
CONF_MAN = 0.25   # below this → manual

# Max image dimension sent to Gemini (pixels)
MAX_IMAGE_DIM = 1024


# ─────────────────────────────────────────────────────────────────────────────
# Result dataclass
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class AnalysisResult:
    food_name:        str
    calories:         float | None = None
    protein_g:        float | None = None
    carbs_g:          float | None = None
    fat_g:            float | None = None
    fiber_g:          float | None = None
    serving_g:        float | None = None
    confidence_score: float        = 0.0
    portion_estimate: str | None   = None
    action:           str          = "log"   # "log" | "clarify" | "manual"

    def to_api_dict(self) -> dict[str, Any]:
        return {
            "food_name":        self.food_name,
            "calories":         self.calories,
            "protein_g":        self.protein_g,
            "carbs_g":          self.carbs_g,
            "fat_g":            self.fat_g,
            "fiber_g":          self.fiber_g,
            "serving_g":        self.serving_g,
            "confidence_score": self.confidence_score,
            "portion_estimate": self.portion_estimate,
            "action":           self.action,
        }


# ─────────────────────────────────────────────────────────────────────────────
# Gemini service
# ─────────────────────────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are a nutrition analysis AI. When given a food photo, identify the food(s) and
estimate their nutritional content for the visible portion.

Respond ONLY with valid JSON — no markdown fences, no extra text. Use this exact schema:
{
  "food_name": "<concise food name>",
  "calories": <number or null>,
  "protein_g": <number or null>,
  "carbs_g": <number or null>,
  "fat_g": <number or null>,
  "fiber_g": <number or null>,
  "serving_g": <number or null>,
  "confidence_score": <0.0–1.0>,
  "portion_estimate": "<e.g. '1 cup', '200g serving'>"
}

Rules:
- confidence_score = 1.0 means you are certain; 0.0 means you cannot identify the food.
- If multiple foods are visible, name the main dish or list up to 3 items separated by " + ".
- Provide per-serving estimates based on what is visible in the image.
- Never fabricate data; use null for values you cannot reasonably estimate.
"""


class GeminiService:
    def __init__(self) -> None:
        self._client = None

    def _get_client(self):
        if self._client is None:
            if not GEMINI_API_KEY:
                raise RuntimeError("GEMINI_API_KEY not configured")
            self._client = genai.Client(api_key=GEMINI_API_KEY)
        return self._client

    async def analyze_image(self, image_bytes: bytes, mime_type: str = "image/jpeg") -> AnalysisResult:
        if not GEMINI_API_KEY:
            log.warning("GEMINI_API_KEY not set — returning placeholder result")
            return AnalysisResult(food_name="Unknown Food", action="manual")
        try:
            processed = _preprocess_image(image_bytes)
            return await self._call_gemini(processed, mime_type)
        except Exception as exc:
            log.error("Gemini analysis failed: %s", exc)
            return AnalysisResult(food_name="Unknown Food", action="manual")

    async def _call_gemini(self, image_bytes: bytes, mime_type: str) -> AnalysisResult:
        client = self._get_client()
        prompt = _SYSTEM_PROMPT + "\n\nAnalyse this food image and return JSON only."

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[
                genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                genai_types.Part.from_text(text=prompt),
            ],
            config=genai_types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=512,
            ),
        )
        raw_text = response.text or ""
        return _parse_response(raw_text)


def _preprocess_image(data: bytes) -> bytes:
    """Resize oversized images to reduce API payload."""
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
        img = ImageOps.exif_transpose(img)
        if max(img.size) > MAX_IMAGE_DIM:
            img.thumbnail((MAX_IMAGE_DIM, MAX_IMAGE_DIM), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85, optimize=True)
        return buf.getvalue()
    except Exception:
        return data   # return original if PIL fails


def _parse_response(text: str) -> AnalysisResult:
    """Extract JSON from Gemini response and map to AnalysisResult."""
    # Strip any accidental markdown fences
    cleaned = re.sub(r"```(?:json)?", "", text).strip()

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        # Try to extract first {...} block
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                data = json.loads(m.group())
            except json.JSONDecodeError:
                return AnalysisResult(food_name="Unknown Food", action="manual")
        else:
            return AnalysisResult(food_name="Unknown Food", action="manual")

    conf = float(data.get("confidence_score") or 0.0)

    if conf < CONF_MAN:
        action = "manual"
    elif conf < CONF_LOW:
        action = "clarify"
    else:
        action = "log"

    return AnalysisResult(
        food_name        = data.get("food_name")        or "Unknown Food",
        calories         = _safe_float(data.get("calories")),
        protein_g        = _safe_float(data.get("protein_g")),
        carbs_g          = _safe_float(data.get("carbs_g")),
        fat_g            = _safe_float(data.get("fat_g")),
        fiber_g          = _safe_float(data.get("fiber_g")),
        serving_g        = _safe_float(data.get("serving_g")),
        confidence_score = conf,
        portion_estimate = data.get("portion_estimate"),
        action           = action,
    )


def _safe_float(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Singleton
# ─────────────────────────────────────────────────────────────────────────────

gemini_service = GeminiService()
