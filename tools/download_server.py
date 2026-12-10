#!/usr/bin/python3
"""
Lightweight HTTP Download Portal for mp_budavar (CoD2 1.3) Handoff Archives & Playable IWD.
Serves files with Content-Disposition: attachment for 1-click browser downloads via Antigravity Preview.
"""

import os
import html
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

PROJ = "/home/antigravity/cod2_budavar"
PORT = 8765

FILES = {
    "mp_budavar_handoff_pack.zip": (
        os.path.join(PROJ, "mp_budavar_handoff_pack.zip"),
        "Teljes Átadási Csomag (MINDEN fájl: .iwd, .map, 6 szektor forrás, 25 nyers kép/textúra/panoráma, CoD2 referencia-fájlok, 2D/3D előnézetek, README)",
        "Ajánlott — Teljes archívum",
    ),
    "mp_budavar_kod_es_iwd.zip": (
        os.path.join(PROJ, "mp_budavar_kod_es_iwd.zip"),
        "Kompakt Átadási Csomag (.iwd + .map + 6 szektor Python kód + C++ Oracle + specifikációk + CoD2 referenciák + 6 archív fotó — kis méretű chat-feltöltéshez)",
        "Kompakt (< 6 MB)",
    ),
    "zzz_mp_budavar.iwd": (
        os.path.join(PROJ, "zzz_mp_budavar.iwd"),
        "Közvetlenül játszható Call of Duty 2 (Patch 1.3) pályacsomag (másold a Call of Duty 2/main/ mappába)",
        "CoD2 1.3 Pálya",
    ),
    "mp_budavar.map": (
        os.path.join(PROJ, "map_source", "mp_budavar.map"),
        "CoD2 Radiant iwmap 4 szerkeszthető forrásfájl (44 532 sor, 4 832 brush, 95,1% detail, 0 Z-fighting)",
        "Radiant Forrás",
    ),
}


def _fmt_size(path: str) -> str:
    sz = os.path.getsize(path)
    if sz >= 1024 * 1024:
        return f"{sz / (1024 * 1024):.2f} MB"
    return f"{sz / 1024:.1f} KB"


def render_index() -> bytes:
    cards = []
    for fname, (fpath, desc, badge) in FILES.items():
        if not os.path.isfile(fpath):
            continue
        size_s = _fmt_size(fpath)
        cards.append(f"""
        <div class="card">
          <div class="row">
            <div>
              <span class="badge">{html.escape(badge)}</span>
              <h2>{html.escape(fname)}</h2>
            </div>
            <div class="size">{size_s}</div>
          </div>
          <p class="desc">{html.escape(desc)}</p>
          <div class="actions">
            <a class="btn primary" href="/download/{fname}" download="{fname}">⬇ Letöltés ({size_s})</a>
            <button class="btn secondary" onclick="blobDownload('/download/{fname}', '{fname}', this)">⚡ Alternatív Blob letöltés</button>
          </div>
        </div>
        """)

    readme_path = os.path.join(PROJ, "README_HANDOFF.md")
    readme_txt = open(readme_path, "r", encoding="utf-8").read() if os.path.isfile(readme_path) else ""

    page = f"""<!DOCTYPE html>
<html lang="hu">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>mp_budavar — Letöltőközpont (CoD2 1.3)</title>
  <style>
    :root {{
      --bg: #0f172a; --card: #1e293b; --border: #334155;
      --fg: #f8fafc; --muted: #94a3b8; --accent: #38bdf8; --accent-fg: #082f49;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; padding: 24px 16px; background: var(--bg); color: var(--fg);
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; line-height: 1.5;
    }}
    .wrap {{ max-width: 820px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }}
    .hero {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 18px 20px; }}
    .hero h1 {{ margin: 0 0 6px; font-size: 1.25rem; }}
    .hero p {{ margin: 0; color: var(--muted); font-size: 0.9rem; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 16px 18px; }}
    .row {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }}
    .badge {{
      display: inline-block; font-size: 0.72rem; font-weight: 700; text-transform: uppercase;
      letter-spacing: .04em; padding: 2px 8px; border-radius: 999px;
      background: rgba(56,189,248,.16); color: var(--accent); border: 1px solid rgba(56,189,248,.35);
      margin-bottom: 6px;
    }}
    h2 {{ margin: 0; font-size: 1.05rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
    .size {{ font-family: ui-monospace, monospace; font-weight: 700; color: var(--accent); font-size: 0.95rem; }}
    .desc {{ margin: 8px 0 14px; color: var(--muted); font-size: 0.88rem; }}
    .actions {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .btn {{
      display: inline-flex; align-items: center; gap: 6px; text-decoration: none;
      padding: 9px 15px; border-radius: 9px; font-weight: 600; font-size: 0.88rem;
      cursor: pointer; border: 1px solid var(--border); transition: opacity .15s;
    }}
    .btn:hover {{ opacity: .9; }}
    .btn.primary {{ background: var(--accent); color: var(--accent-fg); border-color: var(--accent); }}
    .btn.secondary {{ background: transparent; color: var(--fg); }}
    pre {{
      background: #0b1120; border: 1px solid var(--border); border-radius: 10px;
      padding: 12px; overflow: auto; max-height: 280px; font-size: 0.78rem; color: #cbd5e1; white-space: pre-wrap;
    }}
    #status {{ font-size: 0.84rem; color: #4ade80; min-height: 1.2em; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <h1>mp_budavar (CoD2 1.3) — Fájl Letöltőközpont</h1>
      <p>Kattints a kívánt csomag <strong>Letöltés</strong> gombjára. Ha a beágyazott előnézet blokkolná a sima linket, kattints mellette az <strong>Alternatív Blob letöltés</strong> gombra vagy nyisd meg a kártyát új böngészőfülön.</p>
      <div id="status"></div>
    </div>
    {"".join(cards)}
    <div class="card">
      <div class="row">
        <h2>README_HANDOFF.md (Átadási leírás új chathez)</h2>
        <button class="btn secondary" onclick="copyReadme(this)">📋 Másolás vágólapra</button>
      </div>
      <pre id="readmeText">{html.escape(readme_txt)}</pre>
    </div>
  </div>
  <script>
    async function blobDownload(url, filename, btn) {{
      const status = document.getElementById("status");
      const orig = btn.textContent;
      btn.disabled = true;
      btn.textContent = "⏳ Letöltés folyamatban...";
      status.textContent = "Fájl letöltése: " + filename + "...";
      try {{
        const res = await fetch(url);
        if (!res.ok) throw new Error("HTTP " + res.status);
        const blob = await res.blob();
        const a = document.createElement("a");
        const objUrl = URL.createObjectURL(blob);
        a.href = objUrl;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(objUrl), 15000);
        status.textContent = "Kész! Elindult a letöltés: " + filename + " (" + (blob.size / (1024*1024)).toFixed(2) + " MB)";
      }} catch (err) {{
        status.textContent = "Hiba: " + err.message;
      }} finally {{
        btn.disabled = false;
        btn.textContent = orig;
      }}
    }}
    async function copyReadme(btn) {{
      const txt = document.getElementById("readmeText").textContent;
      await navigator.clipboard.writeText(txt);
      const orig = btn.textContent;
      btn.textContent = "✅ Kimásolva!";
      setTimeout(() => btn.textContent = orig, 2000);
    }}
  </script>
</body>
</html>
"""
    return page.encode("utf-8")


class DownloadHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = render_index()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path.startswith("/download/"):
            fname = self.path.removeprefix("/download/").split("?")[0]
            if fname in FILES and os.path.isfile(FILES[fname][0]):
                fpath = FILES[fname][0]
                fsize = os.path.getsize(fpath)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                self.send_header("Content-Length", str(fsize))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                with open(fpath, "rb") as fh:
                    while True:
                        chunk = fh.read(256 * 1024)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                return

        self.send_error(404, "File not found")

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), DownloadHandler)
    print(f"Download portal listening on port {PORT}", flush=True)
    srv.serve_forever()
