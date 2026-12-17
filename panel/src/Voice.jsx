import React, { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api.js";

// Words after which a speaker usually keeps talking: wait longer instead of sending the request.
const CONNECTORS = ["umm", "um", "uh", "uhh", "so", "and", "but", "like", "eeh", "ehm", "na", "lakini", "halafu", "kwa hivyo"];
const endsWithConnector = (text) => {
  const t = text.toLowerCase().replace(/[.,!?…]+$/g, "").trim();
  return CONNECTORS.some((w) => t === w || t.endsWith(" " + w));
};
const p90 = (a) => { const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length * 0.9)] || 0; };

const BrowserSpeech = window.SpeechRecognition || window.webkitSpeechRecognition;   // Chrome and Edge

/** Microphone. What you say is written into the message box so you can check it before pressing Send.
 *  - 🎤 in Chrome/Edge: words appear WHILE you talk, using the browser's speech service. That means the audio goes to
 *    Google/Microsoft (chosen on purpose for live text). Other browsers record and use Sauti's own /transcribe.
 *  - ∞ hands-free: always uses Sauti's own /transcribe. */
export default function Voice({ t, lang, sessionId, disabled, value, onLive, sentCount, onTranscript, onInterrupt }) {
  const [speechLang, setSpeechLang] = useState(lang === "sw" ? "sw-KE" : "en-KE");
  const live = useRef(null);                           // the running browser recogniser, if any
  const [state, setState] = useState("idle");          // idle | listening | transcribing
  const [handsFree, setHandsFree] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [err, setErr] = useState("");
  const stream = useRef(null);
  const rec = useRef(null);

  useEffect(() => {                                   // is Sauti speaking? (for the status line)
    const h = setInterval(() => setSpeaking(!!window.speechSynthesis?.speaking), 300);
    return () => clearInterval(h);
  }, []);

  const transcribe = useCallback(async (blob) => {
    const r = await fetch(`${window.location.origin}/api/v1/transcribe`, { method: "POST",
      headers: { "Content-Type": blob.type || "audio/webm", "X-Sauti-Session": sessionId }, body: blob });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || `speech failed (${r.status})`);
    return data.text || "";
  }, [sessionId]);

  const getStream = async () => {
    if (!stream.current) stream.current = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    return stream.current;
  };
  const stopStream = () => { stream.current?.getTracks().forEach((x) => x.stop()); stream.current = null; };

  // ---------------- live text while you talk ----------------
  const stopLive = () => {
    const r = live.current;
    live.current = null;                               // late results are ignored, so a sent message stays sent
    if (r) { r.abort(); setState("idle"); }
  };
  useEffect(() => stopLive, []);                       // eslint-disable-line
  useEffect(() => { stopLive(); }, [sentCount]);       // eslint-disable-line

  const startLive = () => {
    setErr(""); onInterrupt?.();
    const r = new BrowserSpeech();
    const before = value.trim();                       // keep anything already typed
    let done = "", current = "";                       // finished sentences, and the one still being spoken
    r.lang = speechLang; r.continuous = true; r.interimResults = true;
    r.onresult = (e) => {
      if (live.current !== r) return;
      current = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const words = e.results[i][0].transcript;
        if (e.results[i].isFinal) done += ` ${words}`; else current += ` ${words}`;
      }
      onLive(`${before} ${done} ${current}`.replace(/\s+/g, " ").trim());
    };
    r.onerror = (e) => {
      if (e.error === "no-speech" || e.error === "aborted") return;
      live.current = null; setState("idle");
      setErr(e.error === "not-allowed" ? t.micBlocked : `${t.mic}: ${e.error}`);
    };
    r.onend = () => { if (live.current === r) r.start(); };   // the browser stops after a pause: keep listening
    live.current = r; r.start(); setState("listening");
  };

  // ---------------- push-to-talk (browsers without live speech) ----------------
  const startPTT = async () => {
    setErr(""); onInterrupt?.();
    try {
      const mr = new MediaRecorder(await getStream());
      const chunks = [];
      mr.ondataavailable = (e) => e.data.size && chunks.push(e.data);
      mr.onstop = async () => {
        setState("transcribing");
        try { onTranscript(await transcribe(new Blob(chunks, { type: mr.mimeType }))); } catch (e) { setErr(e.message); }
        setState("idle"); stopStream();
      };
      rec.current = mr; mr.start(); setState("listening");
    } catch (e) { setErr(e.message); }
  };
  const stopPTT = () => rec.current?.state === "recording" && rec.current.stop();

  // ---------------- hands-free (energy-based voice activity detection) ----------------
  useEffect(() => {
    if (!handsFree) return undefined;
    let alive = true, ctx, raf, mr, chunks = [], collected = "", pending = false;
    let speech = false, silentSince = 0, floor = 0.01, lastEnd = 0, hold = 0;
    const pauses = [];                                   // this speaker's recent short pauses (ms)
    const timeoutMs = () => Math.min(2600, Math.max(900, 1.5 * p90(pauses) + 300 || 1000));   // adapts to each speaker

    (async () => {
      try {
        const s = await getStream();
        ctx = new AudioContext();
        const an = ctx.createAnalyser(); an.fftSize = 1024;
        ctx.createMediaStreamSource(s).connect(an);
        const buf = new Float32Array(an.fftSize);
        const startSeg = () => { chunks = []; mr = new MediaRecorder(s); mr.ondataavailable = (e) => e.data.size && chunks.push(e.data); mr.start(); setState("listening"); };
        const endSeg = () => new Promise((res) => { mr.onstop = res; mr.stop(); });
        const finish = async () => {
          if (pending) return; pending = true;
          await endSeg(); setState("transcribing");
          try {
            const text = await transcribe(new Blob(chunks, { type: mr.mimeType }));
            collected = (collected + " " + text).trim();
            if (collected && endsWithConnector(collected)) { hold = performance.now() + 2500; }   // "...and" / "eeh": keep waiting
            else if (collected) { const out = collected; collected = ""; onTranscript(out); hold = 0; }
          } catch (e) { setErr(e.message); collected = ""; }
          pending = false; setState("listening"); speech = false;
        };
        const loop = () => {
          if (!alive) return;
          an.getFloatTimeDomainData(buf);
          const rms = Math.sqrt(buf.reduce((a, v) => a + v * v, 0) / buf.length);
          const now = performance.now();
          if (!speech) floor = floor * 0.98 + rms * 0.02;                        // learn the room noise
          const loud = rms > Math.max(0.015, floor * 3);
          if (loud && !pending) {
            if (!speech) {
              speech = true;
              if (lastEnd && now - lastEnd < 1500) pauses.push(now - lastEnd);   // a short pause between phrases
              if (window.speechSynthesis?.speaking) onInterrupt?.();             // barge-in: stop Sauti talking
              hold = 0; startSeg();
            }
            silentSince = 0;
          } else if (speech && !pending) {
            silentSince ||= now;
            if (now - silentSince > timeoutMs()) { lastEnd = now; finish(); }
          } else if (!speech && hold && now > hold && collected && !pending) {  // continuation window ran out: write what we have
            const out = collected; collected = ""; hold = 0; onTranscript(out);
          }
          raf = requestAnimationFrame(loop);
        };
        setState("listening"); loop();
      } catch (e) { setErr(e.message); setHandsFree(false); }
    })();
    return () => { alive = false; cancelAnimationFrame(raf); try { mr?.state === "recording" && mr.stop(); } catch (e) { /* ignore */ } ctx?.close(); stopStream(); setState("idle"); };
  }, [handsFree]); // eslint-disable-line

  if (!navigator.mediaDevices?.getUserMedia) return null;
  const status = state === "listening" ? t.listening : state === "transcribing" ? t.transcribing : speaking ? t.speaking : "";
  return (
    <>
      <button type="button" className={`mic ${state === "listening" && !handsFree ? "on" : ""}`} title={t.mic} disabled={disabled || handsFree}
              onClick={() => {
                if (state !== "listening") return BrowserSpeech ? startLive() : startPTT();
                return BrowserSpeech ? stopLive() : stopPTT();
              }}>🎤</button>
      {BrowserSpeech && (
        <button type="button" className="mic" title={t.speechLang} disabled={state !== "idle"} style={{ fontSize: 12 }}
                onClick={() => setSpeechLang((l) => (l === "sw-KE" ? "en-KE" : "sw-KE"))}>{speechLang === "sw-KE" ? "SW" : "EN"}</button>)}
      <button type="button" className={`mic ${handsFree ? "on" : ""}`} title="Hands-free" disabled={disabled && !handsFree}
              onClick={() => setHandsFree((v) => !v)}>∞</button>
      {(status || err) && <div className="voice-state" style={{ position: "absolute", bottom: 56, left: 0, right: 0 }}>{err ? <span className="error">{err}</span> : status}</div>}
    </>
  );
}
