// Talks to Sauti from inside the iframe (same origin as Sauti). Identity = the portal-signed token, nothing else.
export const SAUTI = window.location.origin;
export const PORTAL = new URLSearchParams(window.location.search).get("portal") || "";

/** Ask the host page (loader.js) for a fresh signed token. event.origin tells us which page answered. */
export function requestToken() {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { window.removeEventListener("message", on); reject(new Error("no token from the host page")); }, 8000);
    function on(e) {
      if (e.source !== window.parent || e.data?.type !== "sauti:token") return;
      clearTimeout(timer);
      window.removeEventListener("message", on);
      e.data.token ? resolve({ token: e.data.token, hostOrigin: e.origin }) : reject(new Error(e.data.error || "not signed in"));
    }
    window.addEventListener("message", on);
    window.parent.postMessage({ type: "sauti:need-token" }, "*");   // the host answers only to its own iframe
  });
}

export async function createSession() {
  const { token, hostOrigin } = await requestToken();
  const r = await fetch(`${SAUTI}/api/v1/session`, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, host_origin: hostOrigin }) });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || `session failed (${r.status})`);
  return r.json();
}

export async function call(path, sessionId, method = "GET", body) {
  const r = await fetch(`${SAUTI}/api/v1/${path}`, { method, headers: { "Content-Type": "application/json", "X-Sauti-Session": sessionId },
    body: body ? JSON.stringify(body) : undefined });
  return { ok: r.ok, status: r.status, data: await r.json().catch(() => ({})) };
}

export function openSocket(sessionId) {
  return new WebSocket(`${SAUTI.replace(/^http/, "ws")}/ws/sauti/${sessionId}/`);
}
