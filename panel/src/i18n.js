// Panel labels in both languages. Names, numbers and codes coming from Business Central are never translated.
export const T = {
  en: {
    title: "Sauti", replyIn: "Reply in", auto: "Auto", sw: "Kiswahili", en: "English", placeholder: "Type a request...",
    send: "Send", stop: "Stop", stopped: "Stopped.", chat: "Chat", approvals: "Approvals", thinking: "Working on it...", offline: "Offline. Reconnecting...",
    aiDown: "The AI server is not reachable right now.", confirm: "Confirm", cancel: "Cancel", waiting: "Waiting for your approval",
    paused: "Task paused until you confirm or cancel.", expires: "expires in", noQueue: "Nothing is waiting for approval.",
    approve: "Approve", deny: "Deny", suggested: "Try asking", about: "About", rows: "rows", empty: "No rows.",
    expired: "Expired", mic: "Microphone", micBlocked: "Allow the microphone in your browser.", speechLang: "Language you speak", listening: "Listening...", transcribing: "Transcribing...", heard: "I heard",
    speaking: "Speaking...", speak: "Speak replies", notifications: "Reminders",
  },
  sw: {
    title: "Sauti", replyIn: "Jibu kwa", auto: "Otomatiki", sw: "Kiswahili", en: "English", placeholder: "Andika ombi lako...",
    send: "Tuma", stop: "Simamisha", stopped: "Imesimamishwa.", chat: "Mazungumzo", approvals: "Idhini", thinking: "Naendelea na kazi...", offline: "Hakuna mtandao. Najaribu tena...",
    aiDown: "Seva ya AI haipatikani kwa sasa.", confirm: "Thibitisha", cancel: "Ghairi", waiting: "Inasubiri idhini yako",
    paused: "Kazi imesimamishwa hadi uthibitishe au ughairi.", expires: "inaisha baada ya", noQueue: "Hakuna kinachosubiri idhini.",
    approve: "Idhinisha", deny: "Kataa", suggested: "Jaribu kuuliza", about: "Kuhusu", rows: "safu", empty: "Hakuna safu.",
    expired: "Imeisha muda", mic: "Kipaza sauti", micBlocked: "Ruhusu kipaza sauti kwenye kivinjari.", speechLang: "Lugha unayoongea", listening: "Nasikiliza...", transcribing: "Naandika ulichosema...", heard: "Nimesikia",
    speaking: "Naongea...", speak: "Soma majibu", notifications: "Vikumbusho",
  },
};

export const ATTRIBUTION =
  "Sauti uses AfriqueQwen3.5-4B-50Langs-Instruct by McGill-NLP (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/), " +
  "GGUF conversion by mradermacher, and Qwen3.5 (Apache 2.0). Changes: quantisation only.";
