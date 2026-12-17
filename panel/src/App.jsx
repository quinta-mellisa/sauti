import React, { useCallback, useEffect, useRef, useState } from "react";
import { call, createSession, openSocket } from "./api.js";
import { ATTRIBUTION, T } from "./i18n.js";
import Table from "./Table.jsx";
import Voice from "./Voice.jsx";

let nextId = 1;
const newMsg = (role, extra = {}) => ({ id: nextId++, role, text: "", steps: [], tables: [], ...extra });

function Countdown({ iso, t }) {
  const [left, setLeft] = useState(0);
  useEffect(() => {
    const tick = () => setLeft(Math.max(0, Math.round((new Date(iso) - Date.now()) / 1000)));
    tick();
    const h = setInterval(tick, 1000);
    return () => clearInterval(h);
  }, [iso]);
  return left > 0 ? <span className="muted small">{t.expires} {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</span>
                  : <span className="muted small">{t.expired}</span>;
}

function Steps({ steps }) {
  if (!steps.length) return null;
  const icon = { running: "◔", done: "✓", warn: "!", failed: "✗", waiting: "⏸" };
  return <ul className="steps">{steps.map((s, i) => <li key={i} className={s.status}><span>{icon[s.status] || "•"}</span> {s.label.replace(/_/g, " ")}</li>)}</ul>;
}

export default function App() {
  const [session, setSession] = useState(null);
  const [error, setError] = useState("");
  const [msgs, setMsgs] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [online, setOnline] = useState(true);
  const [aiDown, setAiDown] = useState(false);
  const [replyLang, setReplyLang] = useState("AUTO");
  const [lastLang, setLastLang] = useState("en");
  const [tab, setTab] = useState("chat");
  const [queue, setQueue] = useState({ items: [], notifications: [] });
  const [showAbout, setShowAbout] = useState(false);
  const [agent, setAgent] = useState("");
  const [speak, setSpeak] = useState(false);
  const ws = useRef(null);
  const bottom = useRef(null);

  const ui = replyLang === "SW" ? "sw" : replyLang === "EN" ? "en" : lastLang;
  const t = T[ui];

  // ---- live events from the server update the last Sauti message ----
  const patchLast = useCallback((fn) => setMsgs((m) => { const c = [...m]; c[c.length - 1] = fn({ ...c[c.length - 1] }); return c; }), []);
  const onEvent = useCallback((ev) => {
    switch (ev.type) {
      case "state": if (ev.state === "thinking") { setBusy(true); setAgent(""); setMsgs((m) => [...m, newMsg("sauti")]); }
        if (ev.state === "language_saved") setReplyLang(ev.reply_language);
        if (ev.state === "stopped") { setBusy(false);
          patchLast((x) => ({ ...x, stopped: true, steps: x.steps.map((s) => (s.status === "running" ? { ...s, status: "failed" } : s)) })); }
        break;
      case "agent": setAgent(ev.agent && ev.agent !== "NONE" ? ev.agent : ""); break;
      case "step": patchLast((x) => { const i = x.steps.findIndex((s) => s.label === ev.label && s.status === "running");
        x.steps = i >= 0 && ev.status !== "running" ? x.steps.map((s, k) => (k === i ? { ...s, status: ev.status } : s)) : [...x.steps, { label: ev.label, status: ev.status }]; return x; }); break;
      case "table": patchLast((x) => ({ ...x, tables: [...x.tables, ev] })); break;
      case "reply_delta": patchLast((x) => ({ ...x, text: x.text + ev.text })); break;
      case "reply_done": setBusy(false); if (ev.language) setLastLang(ev.language); break;
      case "language_prompt": setBusy(false); patchLast((x) => ({ ...x, text: ev.question, prompt: ev })); break;
      case "pending_action": patchLast((x) => ({ ...x, pending: ev })); break;
      case "action_result": patchLast((x) => ({ ...x, done: true })); break;
      case "error": setBusy(false); if (ev.code === "ai_unreachable") setAiDown(true); else setError(ev.message); break;
      default: break;
    }
  }, [patchLast]);

  // ---- connect: ask the portal for a token, create a session, open the WebSocket ----
  useEffect(() => {
    let closed = false, retry;
    (async () => {
      try {
        const s = await createSession();
        if (closed) return;
        setSession(s);
        setReplyLang(s.reply_language);
        document.documentElement.style.setProperty("--accent", s.portal.theme_colour);
        const connect = () => {
          const sock = openSocket(s.session_id);
          ws.current = sock;
          sock.onopen = () => { setOnline(true); setAiDown(false); };
          sock.onmessage = (e) => onEvent(JSON.parse(e.data));
          sock.onclose = () => { if (!closed) { setOnline(false); retry = setTimeout(connect, 3000); } };
        };
        connect();
      } catch (e) { setError(e.message); }
    })();
    return () => { closed = true; clearTimeout(retry); ws.current?.close(); };
  }, [onEvent]);

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs]);
  useEffect(() => {
    if (tab === "approvals" && session) call("queue", session.session_id).then((r) => r.ok && setQueue(r.data));
  }, [tab, session]);

  // Speak the last reply with the browser's voice in the chosen reply language.
  useEffect(() => {
    if (!speak || busy) return;
    const last = msgs[msgs.length - 1];
    if (last?.role === "sauti" && last.text && "speechSynthesis" in window) {
      const u = new SpeechSynthesisUtterance(last.text);
      u.lang = lastLang === "sw" ? "sw-KE" : "en-GB";
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
    }
  }, [busy, speak]); // eslint-disable-line

  const send = (text) => {
    text = (text ?? input).trim();
    if (!text || busy || ws.current?.readyState !== 1) return;
    window.speechSynthesis?.cancel();
    setMsgs((m) => [...m, newMsg("user", { text })]);
    setInput("");
    ws.current.send(JSON.stringify({ type: "message", text }));
  };
  const stop = () => { window.speechSynthesis?.cancel(); ws.current?.send(JSON.stringify({ type: "stop" })); };
  const dictated = (text) => setInput((before) => `${before} ${text}`.trim());   // shown in the box; you press Send
  const decide = (p, approve) => ws.current?.send(JSON.stringify({ type: "decision", pending_id: p.id, approve, language: lastLang }));
  const chooseLanguage = (choice, original) => ws.current?.send(JSON.stringify({ type: "language", choice, original_text: original }));
  const toggleLanguage = (choice) => { setReplyLang(choice); ws.current?.send(JSON.stringify({ type: "language", choice })); };
  const queueDecide = async (id, approve) => {
    await call(`queue/${id}/decide`, session.session_id, "POST", { approve });
    const r = await call("queue", session.session_id);
    if (r.ok) setQueue(r.data);
  };

  if (error && !session) return <div className="panel center"><p className="error">{error}</p></div>;
  if (!session) return <div className="panel center"><p className="muted">{t.thinking}</p></div>;

  const pendingNow = msgs.length && msgs[msgs.length - 1].pending && !msgs[msgs.length - 1].done;
  return (
    <div className="panel">
      <header>
        <div className="brand"><span className="logo">S</span><div><strong>{t.title}</strong>
          <div className="small">{agent ? `${agent.charAt(0)}${agent.slice(1).toLowerCase()} agent` : session.portal.name}</div></div></div>
        <div className="lang"><label className="small">{t.replyIn}
          <select value={replyLang} onChange={(e) => toggleLanguage(e.target.value)}>
            <option value="AUTO">{t.auto}</option><option value="SW">{t.sw}</option><option value="EN">{t.en}</option></select></label></div>
      </header>
      <nav className="tabs">
        <button className={tab === "chat" ? "on" : ""} onClick={() => setTab("chat")}>{t.chat}</button>
        <button className={tab === "approvals" ? "on" : ""} onClick={() => setTab("approvals")}>{t.approvals}</button>
        <button className="about" onClick={() => setShowAbout(!showAbout)}>{t.about}</button>
      </nav>
      {!online && <div className="banner warn">{t.offline}</div>}
      {aiDown && <div className="banner warn">{t.aiDown}</div>}
      {error && <div className="banner warn" role="alert">{error}</div>}
      {pendingNow && <div className="banner info">{t.paused}</div>}
      {showAbout && <div className="about-box small">{ATTRIBUTION}</div>}

      {tab === "chat" ? (<>
        <div className="messages">
          {!msgs.length && (<div className="chips"><div className="muted small">{t.suggested}</div>
            {session.chips.map((c, i) => <button key={i} className="chip" onClick={() => send(c[ui])}>{c[ui]}</button>)}</div>)}
          {msgs.map((m) => (
            <div key={m.id} className={`msg ${m.role}`}>
              {m.role === "sauti" && <Steps steps={m.steps} />}
              {m.tables.map((tb, i) => <Table key={i} rows={tb.rows} currency={tb.currency} t={t} />)}
              {m.text && <p>{m.text}</p>}
              {m.stopped && <p className="muted small">{t.stopped}</p>}
              {m.prompt && (<div className="row">{m.prompt.buttons.map(([label, value]) =>
                <button key={value} className="btn" onClick={() => chooseLanguage(value, m.prompt.original_text)}>{label}</button>)}</div>)}
              {m.pending && !m.done && (
                <div className="approval"><div className="small muted">{t.waiting} · <Countdown iso={m.pending.expires_at} t={t} /></div>
                  <p>{m.pending.summary}</p>
                  <div className="row"><button className="btn primary" onClick={() => decide(m.pending, true)}>{t.confirm}</button>
                    <button className="btn" onClick={() => decide(m.pending, false)}>{t.cancel}</button></div></div>)}
            </div>))}
          {busy && <div className="muted small">{t.thinking}</div>}
          <div ref={bottom} />
        </div>
        <form className="composer" onSubmit={(e) => { e.preventDefault(); send(); }}>
          <input value={input} onChange={(e) => setInput(e.target.value)} placeholder={t.placeholder} disabled={!online} />
          <Voice t={t} lang={lastLang} sessionId={session.session_id} disabled={!online}
                 value={input} onLive={setInput} sentCount={msgs.length}
                 onTranscript={dictated} onInterrupt={() => window.speechSynthesis?.cancel()} />
          {busy ? <button type="button" className="btn" onClick={stop}>■ {t.stop}</button>
                : <button className="btn primary" disabled={!online || !input.trim()}>{t.send}</button>}
        </form>
        <label className="small speak"><input type="checkbox" checked={speak} onChange={(e) => setSpeak(e.target.checked)} /> {t.speak}</label>
      </>) : (
        <div className="messages">
          {queue.notifications.length > 0 && (<div className="card"><strong>{t.notifications}</strong>
            {queue.notifications.map((n) => <p key={n.id} className="small">{n.message}</p>)}</div>)}
          {!queue.items.length && <p className="muted">{t.noQueue}</p>}
          {queue.items.map((q) => (<div key={q.id} className="card"><p>{q.summary}</p>
            <div className="row"><button className="btn primary" onClick={() => queueDecide(q.id, true)}>{t.approve}</button>
              <button className="btn" onClick={() => queueDecide(q.id, false)}>{t.deny}</button></div></div>))}
        </div>)}
    </div>
  );
}
