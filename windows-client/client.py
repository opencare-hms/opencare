# SPDX-License-Identifier: AGPL-3.0-or-later
"""Client desktop Windows di OpenCare.

Apre l'interfaccia web di OpenCare in una finestra nativa (Microsoft Edge
WebView2). Al primo avvio chiede l'indirizzo del server e lo ricorda in
%APPDATA%\\OpenCare\\client.json.

Uso:
    OpenCareClient.exe                 apre il client (chiede l'indirizzo al primo avvio)
    OpenCareClient.exe --url URL       imposta l'indirizzo e apre
    OpenCareClient.exe --setup         chiede di nuovo l'indirizzo
    OpenCareClient.exe --selftest      controlla i componenti ed esce, senza finestra
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

APP_NAME = "OpenCare"
WINDOW_TITLE = "OpenCare — Gestionale ospedaliero"
WINDOW_SIZE = (1280, 820)
MIN_SIZE = (960, 600)

# Tasto "Ricarica" in basso a destra, dentro ogni pagina (anche quella
# "serve la VPN"): dopo aver attivato WireGuard basta un clic.
RELOAD_BUTTON_JS = r"""
(function () {
  if (document.getElementById('opencare-reload-host')) return;
  const host = document.createElement('div');
  host.id = 'opencare-reload-host';
  const root = host.attachShadow({ mode: 'open' });
  root.innerHTML = `
    <style>
      button {
        position: fixed; right: 16px; bottom: 16px; z-index: 2147483647;
        display: flex; align-items: center; gap: 6px; cursor: pointer;
        font: 600 13px "Segoe UI", Tahoma, sans-serif; color: #fff;
        background: #0f6cbd; border: 1px solid #0b5394; border-radius: 6px;
        padding: 8px 14px; box-shadow: 0 2px 8px rgba(0, 0, 0, .25);
      }
      button:hover { background: #115ea3; }
      button:active { background: #0b5394; }
    </style>
    <button type="button" title="Ricarica la pagina (F5)">&#8635; Ricarica</button>`;
  root.querySelector('button').addEventListener('click', () => window.location.reload());
  document.documentElement.appendChild(host);
})();
"""

SETUP_HTML = """<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<title>OpenCare — configurazione</title>
<style>
  body { margin: 0; padding: 20px; background: #d4d0c8; font-family: "Segoe UI", Tahoma, sans-serif; font-size: 13px; color: #000; }
  h1 { margin: 0 0 8px; font-size: 15px; }
  p { margin: 0 0 14px; color: #333; }
  label { display: block; font-weight: bold; margin-bottom: 4px; }
  input { width: 100%; box-sizing: border-box; padding: 6px 8px; border: 1px solid #808080; background: #fff; font-size: 13px; }
  button { margin-top: 14px; padding: 6px 14px; border: 1px solid #808080; background: #e4e1d7; font-size: 13px; cursor: pointer; }
  button:disabled { opacity: .5; cursor: default; }
  #error { margin-top: 10px; color: #b00020; min-height: 18px; }
</style>
</head>
<body>
  <h1>OpenCare — indirizzo del server</h1>
  <p>Inserisci l'indirizzo con cui apri OpenCare nel browser, per esempio
     <code>https://opencare.example.org</code>.</p>
  <form id="form">
    <label for="url">Indirizzo del server</label>
    <input id="url" type="text" autocomplete="off" spellcheck="false" placeholder="https://opencare.example.org" />
    <button id="go" type="submit" disabled>Salva e apri</button>
    <div id="error"></div>
  </form>
<script>
  const input = document.getElementById("url");
  const button = document.getElementById("go");
  const error = document.getElementById("error");

  window.addEventListener("pywebviewready", () => {
    button.disabled = false;
    input.focus();
  });

  document.getElementById("form").addEventListener("submit", async (event) => {
    event.preventDefault();
    error.textContent = "";
    button.disabled = true;
    try {
      const result = await window.pywebview.api.save(input.value);
      if (!result || !result.ok) {
        error.textContent = (result && result.error) || "Indirizzo non valido.";
        button.disabled = false;
      }
    } catch (exc) {
      error.textContent = "Errore: " + exc;
      button.disabled = false;
    }
  });
</script>
</body>
</html>
"""


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / APP_NAME


def config_file() -> Path:
    return config_dir() / "client.json"


def load_url() -> str | None:
    try:
        data = json.loads(config_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    url = data.get("url") if isinstance(data, dict) else None
    return url if isinstance(url, str) and url else None


def save_url(url: str) -> None:
    config_dir().mkdir(parents=True, exist_ok=True)
    config_file().write_text(
        json.dumps({"url": url}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def normalize_url(value: str) -> str | None:
    cleaned = (value or "").strip().rstrip("/")
    if not cleaned:
        return None
    if "://" not in cleaned:
        cleaned = "https://" + cleaned
    if not cleaned.startswith(("http://", "https://")):
        return None
    host = cleaned.split("://", 1)[1]
    if not host or " " in host:
        return None
    return cleaned


class SetupApi:
    """API esposta alla finestra di configurazione."""

    def save(self, value: str) -> dict:
        import webview

        url = normalize_url(value)
        if url is None:
            return {
                "ok": False,
                "error": "Indirizzo non valido: usa https://dominio o http://ip:porta",
            }
        save_url(url)
        for window in list(webview.windows):
            window.destroy()
        return {"ok": True}


def webview2_version() -> str | None:
    try:
        import winreg
    except ImportError:
        return None
    key = (
        r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients"
        r"\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    )
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(hive, key) as handle:
                value, _kind = winreg.QueryValueEx(handle, "pv")
                if value and value != "0.0.0.0":
                    return str(value)
        except OSError:
            continue
    return None


def _report(text: str) -> None:
    """Stampa il referto; senza console (exe --windowed) lo scrive in un file."""
    if sys.stdout is not None:
        print(text)
        return
    target = Path(os.environ.get("TEMP") or str(Path.home())) / "opencare-client-selftest.txt"
    target.write_text(text + "\n", encoding="utf-8")


def selftest() -> int:
    lines = ["OpenCare client — controllo componenti", f"Python: {sys.version.split()[0]}"]
    code = 0
    try:
        import webview

        lines.append(f"pywebview: {getattr(webview, '__version__', 'sconosciuta')}")
    except Exception as exc:  # noqa: BLE001 - diagnostica
        lines.append(f"pywebview: NON DISPONIBILE ({exc})")
        _report("\n".join(lines))
        return 1
    version = webview2_version()
    lines.append(f"Runtime WebView2: {version or 'NON TROVATO'}")
    lines.append(f"File di configurazione: {config_file()}")
    if sys.platform == "win32" and version is None:
        lines.append("Suggerimento: installa 'Microsoft Edge WebView2 Runtime'.")
        code = 1
    if sys.stdout is None:
        lines.append("Referto scritto in %TEMP%\\opencare-client-selftest.txt")
    _report("\n".join(lines))
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="OpenCareClient", description="Client desktop di OpenCare"
    )
    parser.add_argument("--url", help="indirizzo del server da usare (viene salvato)")
    parser.add_argument(
        "--setup", action="store_true", help="chiedi di nuovo l'indirizzo del server"
    )
    parser.add_argument(
        "--selftest", action="store_true", help="controlla i componenti ed esci"
    )
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    import webview

    url: str | None = None
    if args.url:
        url = normalize_url(args.url)
        if url is None:
            print("Indirizzo non valido.", file=sys.stderr)
            return 2
        save_url(url)
    elif not args.setup:
        url = load_url()

    if url is None:
        webview.create_window(
            "OpenCare — configurazione",
            html=SETUP_HTML,
            js_api=SetupApi(),
            width=540,
            height=330,
            resizable=False,
        )
        webview.start()
        url = load_url()
        if url is None:
            return 0

    window = webview.create_window(
        WINDOW_TITLE,
        url,
        width=WINDOW_SIZE[0],
        height=WINDOW_SIZE[1],
        min_size=MIN_SIZE,
    )
    window.events.loaded += lambda w: w.evaluate_js(RELOAD_BUTTON_JS)
    webview.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
