"""Repetir llamada: el informe le pide a este servidor local que llame desde el teléfono
de Genesys del usuario y marque las mismas teclas, con los mismos tiempos que la llamada original.

Usa un OAuth client de Genesys tipo «Code Authorization» (PKCE, sin secret) con la
redirect URI http://localhost:8765/callback: el usuario entra con su cuenta y la llamada
sale de su teléfono (WebRTC). Solo escucha en 127.0.0.1."""
import base64
import hashlib
import json
import queue
import secrets
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import genesys

PUERTO = 8765
REDIRECT = f"http://localhost:{PUERTO}/callback"


class Llamador:
    def __init__(self, leer_cfg, log, ruta_sesion):
        self.leer_cfg, self.log, self.ruta = leer_cfg, log, ruta_sesion
        self._codigos = queue.Queue()
        self._ocupado = threading.Lock()

    def iniciar(self):
        dueño = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _resp(self, codigo, cuerpo, tipo="application/json"):
                datos = cuerpo.encode("utf-8")
                self.send_response(codigo)
                self.send_header("Content-Type", tipo + "; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                self.wfile.write(datos)

            def do_OPTIONS(self):
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.end_headers()

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                if u.path == "/callback":
                    q = urllib.parse.parse_qs(u.query)
                    dueño._codigos.put((q.get("code") or [""])[0] or ("error:" + (q.get("error_description") or q.get("error") or ["?"])[0]))
                    self._resp(200, "<meta charset=utf-8><body style='font:16px sans-serif;padding:40px'>"
                                    "Listo, ya podés cerrar esta pestaña y volver al informe.", "text/html")
                else:
                    self._resp(200, '{"ok": true}')

            def do_POST(self):
                if self.path != "/repetir":
                    return self._resp(404, '{"ok": false}')
                try:
                    pedido = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                    numero = str(pedido.get("numero") or "").strip()
                    teclas = [(int(t["t"]), str(t["d"])) for t in pedido.get("teclas") or [] if str(t.get("d") or "")]
                except (ValueError, KeyError, TypeError):
                    return self._resp(400, '{"ok": false, "error": "pedido inválido"}')
                if not numero:
                    return self._resp(400, '{"ok": false, "error": "falta el número"}')
                if not dueño._ocupado.acquire(blocking=False):
                    return self._resp(409, '{"ok": false, "error": "ya hay una llamada repitiéndose"}')
                threading.Thread(target=dueño._repetir, args=(numero, teclas), daemon=True).start()
                self._resp(202, '{"ok": true}')

        try:
            srv = ThreadingHTTPServer(("127.0.0.1", PUERTO), H)
        except OSError:
            self.log(f"⚠ No pude abrir el puerto {PUERTO}: «Repetir llamada» no va a funcionar (¿hay otro analizador abierto?).", "err")
            return
        threading.Thread(target=srv.serve_forever, daemon=True).start()

    # --------------------------------------------------------------- login del usuario
    def _clave(self, cfg):
        return f"usuario|{cfg['client_id_llamar']}|{cfg['region']}"

    def _token_guardado(self, cfg):
        try:
            t = json.loads(self.ruta.read_text(encoding="utf-8")).get(self._clave(cfg)) or {}
        except (OSError, ValueError, AttributeError):
            return None
        return t["token"] if t.get("token") and t.get("expira", 0) > time.time() + 300 else None

    def _guardar_token(self, cfg, token, expira):
        try:
            todas = json.loads(self.ruta.read_text(encoding="utf-8"))
            todas = todas if isinstance(todas, dict) else {}
        except (OSError, ValueError):
            todas = {}
        todas[self._clave(cfg)] = {"token": token, "expira": expira}
        try:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            self.ruta.write_text(json.dumps(todas), encoding="utf-8")
        except OSError:
            pass

    def _login(self, cfg, g):
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        while not self._codigos.empty():
            self._codigos.get_nowait()
        webbrowser.open(f"https://login.{cfg['region']}/oauth/authorize?" + urllib.parse.urlencode({
            "client_id": cfg["client_id_llamar"], "response_type": "code", "redirect_uri": REDIRECT,
            "code_challenge": challenge, "code_challenge_method": "S256"}))
        self.log("   Entrá con tu usuario de Genesys en el navegador para poder llamar…")
        try:
            codigo = self._codigos.get(timeout=180)
        except queue.Empty:
            raise genesys.ErrorGenesys("No llegó el login de Genesys en 3 minutos.")
        if not codigo or codigo.startswith("error:"):
            raise genesys.ErrorGenesys("Genesys no dejó entrar: " + codigo[6:] + ". Revisá que el OAuth client sea "
                                       f"«Code Authorization» con la redirect URI {REDIRECT}.")
        r = g._http("POST", f"https://login.{cfg['region']}/oauth/token", con_token=False,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                    cuerpo=urllib.parse.urlencode({"grant_type": "authorization_code", "code": codigo, "redirect_uri": REDIRECT,
                                                   "client_id": cfg["client_id_llamar"], "code_verifier": verifier}))
        g.token = r["access_token"]
        self._guardar_token(cfg, g.token, time.time() + int(r.get("expires_in") or 3600))

    # --------------------------------------------------------------- la llamada
    def _repetir(self, numero, teclas):
        try:
            cfg = self.leer_cfg()
            if not cfg.get("client_id_llamar"):
                raise genesys.ErrorGenesys("Falta el «Client ID para llamar» en 🔑 Clientes (ver LEEME).")
            cfg["region"] = cfg.get("region") or "sae1.pure.cloud"
            g = genesys.Genesys(cfg["client_id_llamar"], "", cfg["region"], log=self.log)
            g.token = self._token_guardado(cfg)
            if not g.token:
                self._login(cfg, g)
            self.log("─" * 60)
            self.log(f"Repitiendo llamada a {numero} con {len(teclas)} teclas", "titulo")
            try:
                yo = g._http("GET", f"{g.api}/api/v2/users/me")["id"]
            except genesys.ErrorGenesys as e:
                if getattr(e, "codigo", None) != 401:
                    raise
                self._login(cfg, g)        # el token guardado venció antes de tiempo
                yo = g._http("GET", f"{g.api}/api/v2/users/me")["id"]
            conv = g._http("POST", f"{g.api}/api/v2/conversations/calls", {"phoneNumber": numero})["id"]
            self.log(f"   Llamando… conversación {conv}")
            mio, t0, limite = None, None, time.time() + 90
            while not t0:               # espera a que atiendan del otro lado
                if time.time() > limite:
                    raise genesys.ErrorGenesys("No atendieron en 90 s.")
                time.sleep(0.5)
                parts = g._http("GET", f"{g.api}/api/v2/conversations/calls/{conv}").get("participants") or []
                mio = next((p["id"] for p in parts if (p.get("user") or {}).get("id") == yo), mio)
                if any(p.get("state") in ("disconnected", "terminated") for p in parts if p["id"] == mio):
                    raise genesys.ErrorGenesys("La llamada se cortó antes de que atiendan.")
                if mio and any(p["id"] != mio and p.get("state") == "connected" for p in parts):
                    t0 = time.time()
            self.log("   Atendieron. Marcando las teclas con los tiempos de la llamada original.")
            for ms, digitos in sorted(teclas):
                espera = t0 + ms / 1000 - time.time()
                if espera > 0:
                    time.sleep(espera)
                g._http("POST", f"{g.api}/api/v2/conversations/{conv}/participants/{mio}/digits", {"digits": digitos})
                self.log(f"   ☎ {digitos}  ({ms / 1000:.0f} s)")
            self.log("Listo: se marcaron todas las teclas. Cuando cortes, analizá la nueva llamada.", "titulo")
        except genesys.ErrorGenesys as e:
            self.log("ERROR al repetir la llamada: " + str(e), "err")
        except Exception as e:      # que un error inesperado no deje el servidor trabado
            self.log(f"ERROR al repetir la llamada: {e.__class__.__name__}: {e}", "err")
        finally:
            self._ocupado.release()
