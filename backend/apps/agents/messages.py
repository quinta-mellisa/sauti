"""Fixed user-facing messages in both languages. Names, numbers and codes are never translated."""
M = {
    "language_set": {"sw": "Sawa, nitajibu kwa {language}.", "en": "Okay, I'll reply in {language}."},
    "not_allowed": {"sw": "Samahani, nafasi yako ({role}) hairuhusiwi kutumia huduma ya {module}.",
                    "en": "Sorry, your role ({role}) is not allowed to use {module}."},
    "greeting": {"sw": "Habari! Mimi ni Sauti. Naweza kukusaidia na Fedha, Ununuzi au Rasilimali Watu. Unataka nini leo?",
                 "en": "Hello! I'm Sauti. I can help with Finance, Procurement or HR. What would you like to do?"},
    "unclear": {"sw": "Samahani, sijaelewa vizuri. Unaweza kueleza tena?", "en": "Sorry, I didn't quite get that. Could you say it again?"},
    "ai_down": {"sw": "Seva ya AI haipatikani kwa sasa. Jaribu tena baadaye.", "en": "The AI server is not reachable right now. Please try again later."},
    "bc_down": {"sw": "Siwezi kufikia Business Central kwa sasa.", "en": "I can't reach Business Central right now."},
    "too_long": {"sw": "Nimeshindwa kukamilisha ombi hili kwa hatua chache. Jaribu kulifanya rahisi.",
                 "en": "I couldn't finish this in a few steps. Please try a simpler request."},
    "pending": {"sw": "Nimetayarisha ombi hili, linasubiri idhini yako (dakika 5): {summary}. Thibitisha au Ghairi?",
                "en": "I've prepared this and it is waiting for your approval (5 minutes): {summary}. Confirm or Cancel?"},
    "confirm_again": {"sw": "Tafadhali jibu ndio (thibitisha) au hapana (ghairi): {summary}",
                      "en": "Please answer yes (confirm) or no (cancel): {summary}"},
    "approved": {"sw": "Imekamilika: {summary}", "en": "Done: {summary}"},
    "cancelled": {"sw": "Nimeghairi. Hakuna kilichobadilishwa: {summary}", "en": "Cancelled. Nothing was changed: {summary}"},
    "failed": {"sw": "Haikufaulu: {error}", "en": "That didn't work: {error}"},
    "expired": {"sw": "Ombi lilikwisha muda (dakika 5). Uliza tena ukipenda.", "en": "That request expired (5 minutes). Ask again if you still want it."},
}


def msg(key, lang, **kw):
    return M[key][lang].format(**kw)
