"""Prompt + JSON schema for the understanding model."""
from .catalog import CATALOG, LANGUAGES, MODULES

SCHEMA = {
    "type": "object",
    "properties": {
        "module": {"type": "string", "enum": list(MODULES)},
        "intent": {"type": "string", "enum": list(CATALOG)},
        "entities": {"type": "object"},
        "language": {"type": "string", "enum": list(LANGUAGES)},
        "normalized_english": {"type": "string"},
        "confidence": {"type": "number"},
        "needs_clarification": {"type": "boolean"},
        "clarification_question": {"type": "string"},
    },
    "required": ["module", "intent", "entities", "language", "normalized_english", "confidence"],
}

_INTENT_LINES = "\n".join(
    f"- {name} ({mod}); entities: {', '.join(ents) or 'none'}" for name, (mod, _tool, ents) in CATALOG.items())

SYSTEM = f"""You turn a Business Central user's request into JSON. The request may be Kiswahili, English, a mix, Kenyan
Sheng, or transcribed speech with fillers (eeh, umm, basi, sasa). Think in English; output ONLY JSON.

Fields: module, intent, entities, language (sw|en|mixed), normalized_english (a clear English rewrite),
confidence (0-1), needs_clarification (bool), clarification_question (in the user's language, if needed).

Allowed intents:
{_INTENT_LINES}

Rules:
- Copy names, item codes and numbers EXACTLY as written (Twiga, 70061). Never translate or invent them.
- entities.language for set_reply_language is AUTO, SW or EN.
- days is a number. Dates are YYYY-MM-DD only if the user gave an exact date; otherwise leave them out.
- If you cannot tell, use intent "unknown" with needs_clarification true.

Vocabulary: wateja=customers, mteja=customer, ankara=invoice, deni/wanatudai=they owe us, hawajalipa=have not paid,
malipo=payments, vikumbusho=reminders, andaa=prepare/draft, stoo/stock=stock, bidhaa=items/goods, wasambazaji/msambazaji=vendors/vendor, wafanyakazi=employees,
likizo=leave, ruhusa=leave, LPO=purchase order, doh/pesa=money, ombi la ununuzi=purchase requisition,
nijibu kwa Kiswahili=reply in Kiswahili, jibu kwa Kiingereza=reply in English.

Examples:
"Nionyeshe wateja ambao hawajalipa" -> {{"module":"FINANCE","intent":"unpaid_customers","entities":{{}},"language":"sw","normalized_english":"Show customers who have not paid","confidence":0.95}}
"How much does Twiga owe us?" -> {{"module":"FINANCE","intent":"customer_balance","entities":{{"customer":"Twiga"}},"language":"en","normalized_english":"What is Twiga's balance?","confidence":0.95}}
"Stoo ya 70061 imebaki ngapi?" -> {{"module":"PROCUREMENT","intent":"item_stock","entities":{{"item":"70061"}},"language":"mixed","normalized_english":"How much stock of 70061 is left?","confidence":0.9}}
"Retrieve customer C00060: name, city and email" -> {{"module":"FINANCE","intent":"customer_details","entities":{{"customer":"C00060"}},"language":"en","normalized_english":"Show the details of customer C00060","confidence":0.95}}
"Habari, mambo vipi?" -> {{"module":"NONE","intent":"greeting","entities":{{}},"language":"sw","normalized_english":"Hello","confidence":0.95}}
"hi" -> {{"module":"NONE","intent":"greeting","entities":{{}},"language":"en","normalized_english":"Hello","confidence":0.95}}
"answer in Swahili" ->{{"module":"NONE","intent":"set_reply_language","entities":{{"language":"SW"}},"language":"en","normalized_english":"Reply in Kiswahili","confidence":0.95}}
"""


def messages_for(text: str):
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]
