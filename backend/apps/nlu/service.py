"""Understanding layer: free text (sw/en/mixed/Sheng, typed or transcribed) -> validated structured intent."""
from apps.llm.providers import OllamaProvider, Role

from .catalog import CATALOG, LANGUAGES
from .prompt import SCHEMA, messages_for


def validate(raw: dict) -> dict:
    """Never trust model output: force the intent into the catalog and take the module from the catalog."""
    intent = raw.get("intent") if raw.get("intent") in CATALOG else "unknown"
    module, _tool, allowed = CATALOG[intent]
    entities = raw.get("entities") if isinstance(raw.get("entities"), dict) else {}
    entities = {k: v for k, v in entities.items() if k in allowed and v not in (None, "")}
    if intent == "set_reply_language":
        lang = str(entities.get("language", "")).upper()
        entities["language"] = lang if lang in ("AUTO", "SW", "EN") else "AUTO"
    try:
        confidence = min(1.0, max(0.0, float(raw.get("confidence", 0))))
    except (TypeError, ValueError):
        confidence = 0.0
    language = raw.get("language") if raw.get("language") in LANGUAGES else "en"
    needs = bool(raw.get("needs_clarification")) or intent == "unknown"
    return {
        "module": module, "intent": intent, "entities": entities, "language": language,
        "normalized_english": str(raw.get("normalized_english", "")),
        "confidence": confidence, "needs_clarification": needs,
        "clarification_question": str(raw.get("clarification_question", "")),
    }


def understand(text: str, provider: OllamaProvider = None, model: str = None):
    """Returns (intent_dict, seconds). Raises ValueError if the model returns invalid JSON twice."""
    provider = provider or OllamaProvider()
    raw, seconds = provider.chat_json(messages_for(text), SCHEMA, role=Role.UNDERSTANDING, model=model)
    return validate(raw), seconds


# ---- reply language -------------------------------------------------------------------------------------------
def resolve_reply_language(preference: str, detected: str) -> str:
    """Which language to answer in: 'sw' or 'en'.

    SW / EN are fixed choices. AUTO follows the user's latest message; mixed input gets Kiswahili
    (with common English business terms kept as the user wrote them).
    """
    if preference == "SW":
        return "sw"
    if preference == "EN":
        return "en"
    return "en" if detected == "en" else "sw"


def should_ask_language(has_saved_preference: bool, detected: str) -> bool:
    """Ask the 'Kiswahili or English?' question once, the first time someone writes Kiswahili or mixed."""
    return (not has_saved_preference) and detected in ("sw", "mixed")


LANGUAGE_QUESTION = ("Ungependa nikujibu kwa Kiswahili au English? / "
                     "Would you like replies in Kiswahili or English?")
LANGUAGE_BUTTONS = [("Kiswahili", "SW"), ("English", "EN"), ("Match how I write", "AUTO")]
