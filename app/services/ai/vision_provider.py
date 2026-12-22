from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image, ImageStat

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError


class VisionAnalysisResult:
    def __init__(
        self,
        model_name: str,
        model_version: str,
        observations: List[Dict[str, Any]],
        summary: str,
        limitations: List[str],
        metrics: Dict[str, Any],
    ) -> None:
        self.model_name = model_name
        self.model_version = model_version
        self.observations = observations
        self.summary = summary
        self.limitations = limitations
        self.metrics = metrics
        self.requires_human_review = True


def analyze_image_file(file_path: Path, context: Optional[str] = None) -> VisionAnalysisResult:
    """
    Assistive visual analysis using Pillow image statistics.
    Honest prototype analyzer: does NOT fabricate deep-learning confidence claims or exact measurements.
    """
    settings = get_settings()
    if settings.simulate_ai_outage:
        raise ServiceUnavailableError("Vision provider is temporarily unavailable", code="VISION_UNAVAILABLE")

    with Image.open(file_path) as img:
        rgb = img.convert("RGB")
        width, height = rgb.size
        stat = ImageStat.Stat(rgb)
        gray = rgb.convert("L")
        g_stat = ImageStat.Stat(gray)

        mean_brightness = round(g_stat.mean[0], 1)
        contrast_std = round(g_stat.stddev[0], 1)
        r_mean, g_mean, b_mean = [round(x, 1) for x in stat.mean]

        # Sample pixels to estimate dark-patch ratio (e.g. asphalt/shadows/pothole regions)
        small = gray.resize((64, 64))
        pixels = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
        dark_ratio = round(sum(1 for p in pixels if p < 70) / len(pixels), 3)
        bright_ratio = round(sum(1 for p in pixels if p > 200) / len(pixels), 3)

    observations: List[Dict[str, Any]] = []
    ctx = (context or "").lower()

    if any(k in ctx for k in ["حفرة", "pothole", "hole"]):
        observations.append({
            "label": "possible_road_surface_anomaly_context_match",
            "confidence": None,
            "details": "Context mentions a pothole; local analyzer extracted image lighting/contrast metrics for reviewer triage.",
        })
    elif any(k in ctx for k in ["مية", "مياه", "flood", "water"]):
        observations.append({
            "label": "possible_reflective_water_context_match",
            "confidence": None,
            "details": "Context mentions water accumulation; verify reflections and curb drainage visually.",
        })
    elif any(k in ctx for k in ["سلك", "كابل", "cable", "wire"]):
        observations.append({
            "label": "urgent_utility_review_recommended",
            "confidence": None,
            "details": "Context mentions exposed electrical/utility infrastructure — escalate for human safety review.",
        })

    if mean_brightness < 65:
        observations.append({
            "label": "low_light_image",
            "confidence": None,
            "details": "Image brightness is low; hazard details may be harder to verify without a clearer daylight photo.",
        })
    if dark_ratio > 0.35:
        observations.append({
            "label": "significant_dark_regions",
            "confidence": None,
            "details": "Noticeable dark patches detected (could indicate asphalt, shadows, or surface depression).",
        })
    if contrast_std > 55:
        observations.append({
            "label": "high_visual_contrast",
            "confidence": None,
            "details": "Strong contrast variations detected across the frame.",
        })
    if not observations:
        observations.append({
            "label": "general_scene_captured",
            "confidence": None,
            "details": "Image passed format and readability checks; no automated defect classification claimed without external vision API.",
        })

    summary = (
        f"Image ({width}x{height}px) passed validation and lighting inspection "
        f"(brightness={mean_brightness}/255, contrast={contrast_std}). "
        "This local assistive analyzer does not replace a configured vision LLM or human reviewer."
    )

    limitations = [
        "Image analysis cannot confirm exact dimensions, depth, or structural danger.",
        "Local Pillow-based heuristic mode is active (no external vision model key configured).",
        "Human reviewer verification is required before changing report status or severity.",
    ]

    return VisionAnalysisResult(
        model_name="taree2ak-local-image-heuristics",
        model_version="1.0.0",
        observations=observations,
        summary=summary,
        limitations=limitations,
        metrics={
            "width": width,
            "height": height,
            "mean_brightness": mean_brightness,
            "contrast_stddev": contrast_std,
            "dark_pixel_ratio": dark_ratio,
            "bright_pixel_ratio": bright_ratio,
            "rgb_means": {"r": r_mean, "g": g_mean, "b": b_mean},
        },
    )
