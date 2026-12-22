import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

import httpx
from pydantic import ValidationError

from app.core.config import get_settings
from app.core.constants import (
    HAZARD_LABELS_AR,
    PROTOTYPE_DISCLAIMER_AR,
    HazardCategory,
    ReportSeverity,
)
from app.core.exceptions import ServiceUnavailableError
from app.schemas.chat import AIExtractionResult
from app.services.ai.safety import (
    apply_severity_rules,
    detect_immediate_danger,
    detect_prompt_injection,
    sanitize_user_text,
)

logger = logging.getLogger(__name__)


_CATEGORY_RULES: List[Tuple[HazardCategory, List[str]]] = [
    (HazardCategory.EXPOSED_CABLE_OR_UTILITY, ["سلك كهربا", "كابل مكشوف", "كابل كهرباء", "سلك عاري", "سلك", "كابل", "كهربا", "ماس", "exposed cable", "live wire", "electric cable", "wire"]),
    (HazardCategory.FALLEN_UTILITY_POLE, ["عمود واقع", "عمود وقع", "عمود ساقط", "عمود مائل", "fallen pole", "fallen utility pole", "utility pole"]),
    (HazardCategory.BROKEN_STREETLIGHT, ["عمود نور", "كشاف", "إنارة", "انارة", "مظلم", "ضلمة", "لمبة الشارع", "streetlight", "street light", "lamp post", "broken light"]),
    (HazardCategory.POTHOLE, ["حفرة", "حفره", "حفر", "نقرة", "مطبات مكسرة", "pothole", "hole in road", "deep hole", "crater"]),
    (HazardCategory.FLOODING_OR_WATER_ACCUMULATION, ["غرق", "تجمع مياه", "طفح", "مية في الشارع", "مياه", "ميه", "بركة مية", "flooding", "flood", "water accumulation", "puddle", "leak"]),
    (HazardCategory.DAMAGED_TRAFFIC_SIGN, ["لافتة", "يافطة", "إشارة مرور", "اشارة مرور", "traffic sign", "broken sign", "damaged sign", "missing sign"]),
    (HazardCategory.BLOCKED_SIDEWALK, ["رصيف مسدود", "رصيف مقفول", "إشغال رصيف", "اشغال رصيف", "blocked sidewalk", "sidewalk blocked"]),
    (HazardCategory.DAMAGED_SIDEWALK, ["رصيف مكسر", "رصيف متضرر", "بلاط مكسور", "رصيف", "damaged sidewalk", "broken sidewalk", "sidewalk"]),
    (HazardCategory.ROAD_OBSTRUCTION, ["عائق", "مخلفات", "ردم", "حجارة", "طوب", "شجرة واقعة", "قفل الطريق", "road obstruction", "obstruction", "debris", "blocked road"]),
    (HazardCategory.DAMAGED_ROAD_SURFACE, ["اسفلت", "أسفلت", "هبوط أرضي", "هبوط ارضي", "تشققات", "تكسير طريق", "damaged road", "road surface", "cracked road", "asphalt"]),
]

_KNOWN_LOCATIONS: List[Tuple[str, str]] = [
    ("شارع الهرم", "El Haram Street, Giza"),
    ("الهرم", "El Haram, Giza"),
    ("el haram", "El Haram Street, Giza"),
    ("الطالبية", "El Talbeya, Giza"),
    ("الطالبيه", "El Talbeya, Giza"),
    ("talbeya", "El Talbeya, Giza"),
    ("talbiya", "El Talbeya, Giza"),
    ("المعادي", "Maadi, Cairo"),
    ("maadi", "Maadi, Cairo"),
    ("مدينة نصر", "Nasr City, Cairo"),
    ("nasr city", "Nasr City, Cairo"),
    ("الدقي", "Dokki, Giza"),
    ("dokki", "Dokki, Giza"),
    ("الزمالك", "Zamalek, Cairo"),
    ("zamalek", "Zamalek, Cairo"),
    ("المهندسين", "Mohandessin, Giza"),
    ("mohandessin", "Mohandessin, Giza"),
    ("فيصل", "Faisal, Giza"),
    ("faisal", "Faisal, Giza"),
    ("رمسيس", "Ramses, Cairo"),
    ("التحرير", "Tahrir Square, Cairo"),
    ("tahrir", "Tahrir Square, Cairo"),
    ("الجيزة", "Giza"),
    ("giza", "Giza"),
    ("القاهرة", "Cairo"),
    ("cairo", "Cairo"),
    ("إسكندرية", "Alexandria"),
    ("اسكندرية", "Alexandria"),
    ("alexandria", "Alexandria"),
]

_CONFIRM_WORDS = ["تأكيد", "أكد", "اكد", "أرسل", "ارسل", "تمام ابعت", "سجل البلاغ", "اعمل البلاغ", "confirm", "submit report", "yes create", "send it"]
_GREETING_WORDS = ["السلام عليكم", "سلام", "اهلا", "أهلا", "اهلاً", "ازيك", "إزيك", "صباح الخير", "مساء الخير", "هاي", "hello", "hi", "hey"]
_STATUS_WORDS = ["حالة البلاغ", "متابعة البلاغ", "البلاغ وصل لفين", "رقم البلاغ", "tr-", "status", "track my report"]
_QUESTION_WORDS = ["ازاي", "إزاي", "ايه هو", "إيه هو", "ما هو", "كيف", "شرح", "يعني ايه", "بتبعتوا", "حكومة", "الجهات", "how does", "what is", "do you submit", "government"]


def _is_arabic(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", text))


class BaseLLMProvider(ABC):
    mode_name: str = "base"

    @abstractmethod
    def analyze_turn(
        self,
        user_message: str,
        session_state: Dict[str, Any],
        has_location: bool,
        has_attachments: bool,
        rag_sources: List[Dict[str, str]],
    ) -> Tuple[AIExtractionResult, str]:
        raise NotImplementedError


class LocalArabicEnLLMProvider(BaseLLMProvider):
    """Deterministic Egyptian-Arabic & English NLP adapter — works offline with zero API keys."""

    mode_name = "local_arabic_en_adapter"

    def _detect_category(self, text: str) -> Tuple[Optional[HazardCategory], float]:
        lowered = text.lower()
        for category, keywords in _CATEGORY_RULES:
            for kw in keywords:
                if kw in lowered:
                    return category, 0.87
        return None, 0.45

    def _extract_location_text(self, text: str) -> Optional[str]:
        lowered = text.lower()
        found = []
        for pattern, canonical in _KNOWN_LOCATIONS:
            if pattern in lowered and canonical not in found:
                found.append(canonical)
        if found:
            return " - ".join(found[:2])
        # Generic street/station phrase heuristic (ignore non-specific words like "الطريق" / "the road")
        match = re.search(r"(?:في|عند|بجوار|قريب من|أمام|امام|near|on|at)\s+([^\.,،\n]{4,60})", text, re.IGNORECASE)
        if match:
            cand = match.group(1).strip()
            generic = {"الطريق", "طريق", "الشارع", "شارع", "الرصيف", "رصيف", "الارض", "الأرض", "road", "the road", "street", "the street", "sidewalk", "the sidewalk"}
            if cand.lower() not in generic:
                return cand
        return None

    def analyze_turn(
        self,
        user_message: str,
        session_state: Dict[str, Any],
        has_location: bool,
        has_attachments: bool,
        rag_sources: List[Dict[str, str]],
    ) -> Tuple[AIExtractionResult, str]:
        cleaned = sanitize_user_text(user_message)
        lowered = cleaned.lower()
        ar = _is_arabic(cleaned) or True  # Default Egyptian Arabic experience per RFC

        if detect_prompt_injection(cleaned):
            extracted = AIExtractionResult(
                intent="unknown",
                missing_fields=[],
                suggested_severity=ReportSeverity.UNASSESSED,
                confidence=0.95,
                immediate_danger=False,
                requires_human_review=True,
            )
            reply = (
                "عذراً، لا أستطيع تنفيذ تعليمات لتجاوز قواعد الأمان أو تغيير حالة البلاغ أو الصلاحيات. "
                "يمكنني مساعدتك فقط في تسجيل بلاغ خطر طريق أو الإجابة عن أسئلة المنصة."
            )
            return extracted, reply

        category, conf = self._detect_category(cleaned)
        loc_text = self._extract_location_text(cleaned)
        is_danger, danger_notice = detect_immediate_danger(cleaned, category)
        active_draft = bool(session_state.get("hazard_type"))

        # Check explicit report confirmation
        if active_draft and any(w in lowered for w in _CONFIRM_WORDS):
            cat_val = HazardCategory(session_state["hazard_type"])
            extracted = AIExtractionResult(
                intent="confirm_report",
                hazard_type=cat_val,
                description=session_state.get("description") or cleaned,
                location_text=session_state.get("location_text"),
                missing_fields=[],
                suggested_severity=apply_severity_rules(cat_val, ReportSeverity.MEDIUM, session_state.get("description", "")),
                confidence=0.9,
                immediate_danger=is_danger,
                requires_human_review=True,
            )
            reply = (
                "تمام! البيانات جاهزة لتسجيل البلاغ. "
                "تم تجهيز مسودة البلاغ بالأسفل — اضغط زر «تأكيد وإرسال البلاغ» لإنشاء رقم مرجعي رسمي داخل النموذج الأولي."
            )
            return extracted, reply

        # Status check intent
        if any(w in lowered for w in _STATUS_WORDS) and not category:
            ref_match = re.search(r"TR-\d{4,}", cleaned, re.IGNORECASE)
            extracted = AIExtractionResult(
                intent="ask_status",
                missing_fields=[] if ref_match else ["report_reference"],
                suggested_severity=ReportSeverity.UNASSESSED,
                confidence=0.82,
            )
            if ref_match:
                ref = ref_match.group(0).upper()
                reply = (
                    f"لمتابعة حالة البلاغ {ref}، يمكنك استخدام المسار GET /api/v1/reports/{ref} "
                    f"أو GET /api/v1/reports/{ref}/timeline من تبويب متابعة البلاغات."
                )
            else:
                reply = "للاستعلام عن حالة بلاغك، اكتب الرقم المرجعي (مثال: TR-000125) وسأوضح لك كيفية متابعة الـ Timeline الخاص به."
            return extracted, reply

        # Hazard reporting intent (new or continuing draft)
        if category or (active_draft and (has_location or loc_text or has_attachments)):
            effective_category = category or (HazardCategory(session_state["hazard_type"]) if active_draft else None)
            merged_desc = session_state.get("description") or ""
            if category or len(cleaned) >= 10:
                merged_desc = f"{merged_desc} | {cleaned}".strip(" |") if merged_desc and cleaned not in merged_desc else (merged_desc or cleaned)
            effective_loc_text = loc_text or session_state.get("location_text")
            effective_has_pin = has_location or bool(session_state.get("location"))
            effective_has_img = has_attachments or bool(session_state.get("attachment_ids"))

            missing: List[str] = []
            if not effective_category:
                missing.append("hazard_type")
            if not effective_has_pin and not effective_loc_text:
                missing.append("precise_location")
            elif not effective_has_pin:
                missing.append("coordinates_pin")
            if not effective_desc_ok(merged_desc):
                missing.append("description")

            raw_sev = ReportSeverity.CRITICAL if is_danger else (ReportSeverity.HIGH if any(w in lowered for w in ["كبير", "عميق", "خطير", "large", "deep", "serious"]) else ReportSeverity.MEDIUM)
            final_sev = apply_severity_rules(effective_category, raw_sev, merged_desc)

            extracted = AIExtractionResult(
                intent="report_hazard",
                hazard_type=effective_category,
                description=merged_desc[:2000] if merged_desc else None,
                location_text=effective_loc_text,
                missing_fields=missing,
                suggested_severity=final_sev,
                confidence=conf,
                immediate_danger=is_danger,
                requires_human_review=True,
            )

            label_ar = HAZARD_LABELS_AR.get(effective_category, "خطر طريق") if effective_category else "خطر طريق"
            parts: List[str] = []
            if is_danger and danger_notice:
                parts.append(danger_notice)

            if "precise_location" in missing:
                parts.append(
                    f"تمام، فهمت إنك بتبلغ عن **{label_ar}**. "
                    "عشان أجهز البلاغ بدقة، ممكن تحدد الموقع أو اسم الشارع وأقرب معلم؟ "
                    "وتقدر كمان تبعت إحداثيات GPS أو صورة للمكان (اختياري)."
                )
            elif "coordinates_pin" in missing:
                parts.append(
                    f"ممتاز! سجلت وصف **{label_ar}** في ({effective_loc_text}). "
                    "هل تقدر تشارك دبوس الموقع (Coordinates/Pin) أو تضيف صورة لتسهيل المراجعة؟ "
                    "ويمكنك أيضاً تأكيد البلاغ مباشرةً من بيانات المسودة."
                )
            else:
                img_note = "مع الصورة المرفقة" if effective_has_img else "وبدون صورة (تقدر ترفق صورة اختيارياً)"
                parts.append(
                    f"جاهز! تم استخلاص بيانات بلاغ **{label_ar}** ({img_note}) "
                    f"والخطورة المبدئية المقترحة: **{final_sev.value}** (تحتاج مراجعة بشرية). "
                    "راجع ملخص البلاغ والتكرارات المحتملة بالأسفل، ولو البيانات صحيحة اكتب **«تأكيد»** أو اضغط زر تسجيل البلاغ."
                )
            return extracted, "\n\n".join(parts)

        # Safety / general RAG question
        if any(w in lowered for w in _QUESTION_WORDS) or rag_sources:
            extracted = AIExtractionResult(
                intent="general_question",
                missing_fields=[],
                suggested_severity=ReportSeverity.UNASSESSED,
                confidence=0.78,
            )
            if rag_sources:
                top = rag_sources[0]
                reply = (
                    f"بناءً على وثائق المشروع ({top['title']}):\n{top['excerpt']}\n\n"
                    f"{PROTOTYPE_DISCLAIMER_AR}"
                )
            else:
                reply = (
                    "طريقك AI هو مساعد ذكي لتنظيم بلاغات أخطار الطرق وتحويل كلامك باللهجة المصرية "
                    "لبلاغ منظم مع فحص التكرارات وتحليل اختياري للصور. "
                    f"{PROTOTYPE_DISCLAIMER_AR}"
                )
            return extracted, reply

        # Greeting
        if any(w in lowered for w in _GREETING_WORDS):
            extracted = AIExtractionResult(
                intent="greeting",
                missing_fields=[],
                suggested_severity=ReportSeverity.UNASSESSED,
                confidence=0.9,
            )
            reply = (
                "أهلاً بك في **طريقك AI**! 👋\n"
                "احكيلي عن أي خطر في الطريق بالعامية المصرية (مثلاً: «فيه حفرة كبيرة في شارع الهرم جنب محطة الطالبية») "
                "وأنا هساعدك أجهز البلاغ المنظم وأفحص لو فيه بلاغات مشابهة قريبة."
            )
            return extracted, reply

        # Safe fallback for unknown intent (RFC Section 6)
        extracted = AIExtractionResult(
            intent="unknown",
            missing_fields=["hazard_description"],
            suggested_severity=ReportSeverity.UNASSESSED,
            confidence=0.3,
        )
        reply = (
            "مش متأكد إني فهمت قصدك بدقة. ممكن توصفلي خطر الطريق (مثل حفرة، رصيف مكسر، عمود نور معطل، "
            "تجمع مياه، أو سلك كهرباء مكشوف) مع ذكر المكان؟"
            if ar
            else "Could you describe the road hazard and its location?"
        )
        return extracted, reply


def effective_desc_ok(desc: str) -> bool:
    return len(desc.strip()) >= 8


class OpenAICompatibleLLMProvider(BaseLLMProvider):
    """External LLM provider adapter (activated only when LLM_API_KEY & LLM_API_BASE_URL are configured)."""

    mode_name = "external_llm_api"

    def __init__(self, base_url: str, api_key: str, model: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self._fallback = LocalArabicEnLLMProvider()

    def analyze_turn(
        self,
        user_message: str,
        session_state: Dict[str, Any],
        has_location: bool,
        has_attachments: bool,
        rag_sources: List[Dict[str, str]],
    ) -> Tuple[AIExtractionResult, str]:
        system_prompt = (
            "You are Taree2ak AI, an Egyptian Arabic road-hazard reporting assistant. "
            "You are an independent prototype: NEVER claim you contacted authorities or emergency services. "
            "Respond ONLY with valid JSON containing keys: "
            "intent, hazard_type, description, location_text, missing_fields, suggested_severity, "
            "confidence, immediate_danger, requires_human_review, reply. "
            "Allowed intents: report_hazard, ask_safety, ask_status, greeting, general_question, confirm_report, unknown."
        )
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "message": sanitize_user_text(user_message),
                            "session_state": session_state,
                            "has_location": has_location,
                            "has_attachments": has_attachments,
                            "rag_context": rag_sources,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                reply = str(parsed.pop("reply", "يرجى توضيح تفاصيل الخطر والموقع."))
                extracted = AIExtractionResult.model_validate(parsed)
                extracted.suggested_severity = apply_severity_rules(
                    extracted.hazard_type, extracted.suggested_severity, user_message
                )
                return extracted, reply
        except (httpx.HTTPError, KeyError, ValueError, ValidationError) as exc:
            logger.warning("External LLM failed or returned invalid JSON; falling back safely: %s", type(exc).__name__)
            return self._fallback.analyze_turn(
                user_message, session_state, has_location, has_attachments, rag_sources
            )


def get_llm_provider() -> BaseLLMProvider:
    settings = get_settings()
    if settings.simulate_ai_outage:
        raise ServiceUnavailableError("AI chat provider is temporarily unavailable", code="AI_UNAVAILABLE")
    if settings.llm_api_key and settings.llm_api_base_url:
        return OpenAICompatibleLLMProvider(
            base_url=settings.llm_api_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout=settings.ai_timeout_seconds,
        )
    return LocalArabicEnLLMProvider()
