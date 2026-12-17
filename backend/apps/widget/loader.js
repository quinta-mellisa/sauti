/*! Sauti loader: embed with ONE script tag.
 *  <script src="http://localhost:8765/widget/loader.js" data-portal="greencom-business-portal"
 *          data-token-url="/api/sauti/token/" data-sauti-url="http://localhost:8765" async></script>
 * It shows a button, slides the Sauti panel (an iframe) in from the right, and hands the iframe a portal-signed token
 * when it asks. The token is fetched from YOUR portal (your cookie session), never typed by the user. */
(function () {
  var me = document.currentScript;
  var portal = me.dataset.portal;
  var tokenUrl = me.dataset.tokenUrl;
  var sauti = (me.dataset.sautiUrl || new URL(me.src).origin).replace(/\/$/, "");
  var sautiOrigin = new URL(sauti).origin;
  if (!portal || !tokenUrl || document.getElementById("sauti-root")) return;

  var root = document.createElement("div");
  root.id = "sauti-root";
  root.innerHTML =
    '<style>' +
    '#sauti-btn{position:fixed;right:20px;bottom:20px;z-index:2147483000;width:52px;height:52px;border-radius:26px;border:0;' +
    'background:#0f6cbd;color:#fff;font:700 20px "Segoe UI",sans-serif;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.3)}' +
    '#sauti-frame{position:fixed;top:0;right:0;height:100vh;width:min(420px,100vw);border:0;z-index:2147483001;background:#fff;' +
    'box-shadow:-4px 0 18px rgba(0,0,0,.25);transform:translateX(105%);transition:transform .25s ease}' +
    '#sauti-frame.open{transform:none}</style>' +
    '<button id="sauti-btn" aria-label="Open Sauti" title="Sauti">S</button>';
  document.body.appendChild(root);

  var frame = null;
  var btn = root.querySelector("#sauti-btn");
  btn.addEventListener("click", function () {
    if (!frame) {                                   // create the iframe lazily, on first open
      frame = document.createElement("iframe");
      frame.id = "sauti-frame";
      frame.title = "Sauti";
      frame.allow = "microphone";
      frame.src = sauti + "/widget/panel/?portal=" + encodeURIComponent(portal);
      root.appendChild(frame);
      requestAnimationFrame(function () { frame.classList.add("open"); });
    } else {
      frame.classList.toggle("open");
    }
    btn.textContent = frame.classList.contains("open") ? "×" : "S";
  });

  // The panel asks for a token; answer ONLY our own iframe, ONLY on Sauti's origin.
  window.addEventListener("message", function (e) {
    if (!frame || e.source !== frame.contentWindow || e.origin !== sautiOrigin) return;
    if (!e.data || e.data.type !== "sauti:need-token") return;
    fetch(tokenUrl, { credentials: "include" })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error("not signed in")); })
      .then(function (d) { frame.contentWindow.postMessage({ type: "sauti:token", token: d.token }, sautiOrigin); })
      .catch(function (err) { frame.contentWindow.postMessage({ type: "sauti:token", error: String(err.message || err) }, sautiOrigin); });
  });
})();
