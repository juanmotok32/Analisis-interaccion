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
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import genesys

PUERTO = 8765
REDIRECT = f"http://localhost:{PUERTO}/callback"
VENDOR = Path(__file__).resolve().parent / "vendor"
PROVEEDORES = {"google": "gsuite", "gmail": "gsuite", "gsuite": "gsuite", "microsoft": "adfs", "azure": "adfs", "adfs": "adfs",
               "okta": "okta", "onelogin": "onelogin", "ping": "ping", "salesforce": "salesforce"}


RUTAS = {"Chrome": ("Google/Chrome/Application/chrome.exe",), "Edge": ("Microsoft/Edge/Application/msedge.exe",),
         "Firefox": ("Mozilla Firefox/firefox.exe",)}


def abrir_login(url, navegador=""):
    """Abre el login en el navegador elegido en el cliente (Chrome si no se eligió); si no está instalado, el predeterminado."""
    import os
    for rel in RUTAS.get(navegador or "Chrome", ()):
        for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
            exe = Path(base or "-") / rel
            if base and exe.is_file():
                webbrowser.register("login-analizador", None, webbrowser.BackgroundBrowser(str(exe)))
                if webbrowser.get("login-analizador").open(url):
                    return
    webbrowser.open(url)


class Llamador:
    """Una llamada de prueba a la vez. El informe consulta /estado y manda órdenes
    (/siguiente, /tecla, /auto, /cortar); un solo hilo habla con Genesys y las ejecuta en orden."""

    def __init__(self, leer_cfg, log, ruta_sesion, analizar=None, carpeta_informes=None):
        self.leer_cfg, self.log_app, self.ruta, self.analizar = leer_cfg, log, ruta_sesion, analizar
        self.carpeta_informes = carpeta_informes
        self._login_lock = threading.Lock()
        self._codigos = queue.Queue()
        self._ordenes = queue.Queue()
        self._lock = threading.Lock()
        self.est = {"fase": "libre", "log": []}

    def log(self, texto, tipo=""):
        self.log_app(texto, tipo)
        if tipo != "http" and texto.strip("─ "):
            with self._lock:
                self.est["log"] = (self.est.get("log") or [])[-40:] + [time.strftime("%H:%M:%S ") + texto.strip()]

    def _poner(self, **cambios):
        with self._lock:
            self.est.update(cambios)

    def estado(self):
        with self._lock:
            e = json.loads(json.dumps(self.est))
        prox = next((t for t in e.get("teclas") or [] if t["estado"] == "pendiente"), None)
        if prox and e.get("fase") == "en_curso" and e.get("auto") and prox.get("vence"):
            prox["en"] = max(0, round(prox["vence"] - time.time(), 1))
        e["ahora"] = time.time()
        return e

    def iniciar(self):
        dueño = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _archivo(self, datos, tipo):
                self.send_response(200)
                self.send_header("Content-Type", tipo)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                self.wfile.write(datos)

            def _resp(self, codigo, cuerpo, tipo="application/json", cors=True):
                datos = (cuerpo if isinstance(cuerpo, str) else json.dumps(cuerpo)).encode("utf-8")
                self.send_response(codigo)
                self.send_header("Content-Type", tipo + "; charset=utf-8")
                if cors:
                    self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Cache-Control", "no-store")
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
                    dueño._codigos.put(((q.get("state") or [""])[0],
                                        (q.get("code") or [""])[0] or ("error:" + (q.get("error_description") or q.get("error") or ["?"])[0])))
                    return self._resp(200, "<meta charset=utf-8><link rel=icon href='/favicon.ico?v=2'><title>Analizador de conversaciones</title>"
                                           "<body style='font:16px sans-serif;padding:40px'>"
                                           "Listo, ya podés cerrar esta pestaña y volver al informe.", "text/html")
                if u.path == "/favicon.ico":   # logo de la empresa (logo.png/.ico/.svg en la carpeta del analizador)
                    logo = next((x for x in (Path(__file__).resolve().parent / f"logo{e}" for e in (".ico", ".png", ".svg")) if x.is_file()), None)
                    if not logo:
                        return self._resp(404, {"ok": False})
                    return self._archivo(logo.read_bytes(), {".ico": "image/x-icon", ".png": "image/png", ".svg": "image/svg+xml"}[logo.suffix])
                if u.path == "/estado":
                    return self._resp(200, dueño.estado())
                local = self.headers.get("Host") in (f"127.0.0.1:{PUERTO}", f"localhost:{PUERTO}")
                if not local:          # evita que otra página use este servidor (DNS rebinding)
                    return self._resp(403, {"ok": False})
                if u.path == "/token":   # solo para el informe servido por acá (mismo origen), nunca para otras páginas
                    origen = self.headers.get("Origin")
                    if origen and origen not in (f"http://127.0.0.1:{PUERTO}", f"http://localhost:{PUERTO}"):
                        return self._resp(403, {"ok": False})
                    try:
                        token, region = dueño.token_usuario()
                        return self._resp(200, {"ok": True, "token": token, "region": region}, cors=False)
                    except genesys.ErrorGenesys as e:
                        return self._resp(200, {"ok": False, "error": str(e)}, cors=False)
                if u.path.startswith(("/informe/", "/vendor/")):
                    nombre = urllib.parse.unquote(u.path.split("/", 2)[2])
                    base = dueño.carpeta_informes if u.path.startswith("/informe/") else VENDOR
                    archivo = (base / nombre) if base and "/" not in nombre and "\\" not in nombre and not nombre.startswith(".") else None
                    if not archivo or not archivo.is_file():
                        return self._resp(404, {"ok": False})
                    tipos = {".html": "text/html", ".js": "text/javascript", ".wasm": "application/wasm"}
                    return self._archivo(archivo.read_bytes(), tipos.get(archivo.suffix, "application/octet-stream"))
                self._resp(200, {"ok": True})

            def do_POST(self):
                try:
                    pedido = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                except ValueError:
                    return self._resp(400, {"ok": False, "error": "pedido inválido"})
                ok, error = dueño.orden(self.path, pedido)
                self._resp(200 if ok else 409, {"ok": ok, "error": error})

        for intento in range(6):   # al reiniciar tras actualizar, el proceso anterior puede tardar en soltar el puerto
            try:
                srv = ThreadingHTTPServer(("127.0.0.1", PUERTO), H)
                break
            except OSError:
                time.sleep(0.5)
        else:
            self.log(f"⚠ No pude abrir el puerto {PUERTO}: «Repetir llamada» no va a funcionar (¿hay otro analizador abierto?).", "err")
            return
        threading.Thread(target=srv.serve_forever, daemon=True).start()

    def orden(self, ruta, pedido):
        """Lo que pide el informe. Devuelve (ok, error)."""
        fase = self.est.get("fase")
        if ruta == "/repetir":
            if fase in ("login", "llamando", "en_curso"):
                return False, "Ya hay una llamada de prueba en curso."
            numero = str(pedido.get("numero") or "").strip()
            ani = str(pedido.get("ani") or "").strip()   # número desde el que sale la llamada (vacío: el de Genesys)
            if ani and not all(c in "+0123456789 -()" for c in ani):
                return False, "El número de origen no es válido."
            if not numero:
                return False, "Falta el número."
            try:
                teclas = sorted(({"t": int(t["t"]), "d": str(t["d"]), "pidio": str(t.get("pidio") or "")[:200], "estado": "pendiente"}
                                 for t in pedido.get("teclas") or [] if str(t.get("d") or "")), key=lambda t: t["t"])
            except (ValueError, KeyError, TypeError):
                return False, "Teclas inválidas."
            while not self._ordenes.empty():
                self._ordenes.get_nowait()
            with self._lock:
                self.est = {"fase": "login", "numero": numero, "ani": ani, "teclas": teclas, "auto": bool(pedido.get("auto", True)),
                        "conv": None, "t0": None, "msg": "Conectando con Genesys…", "log": []}
            threading.Thread(target=self._repetir, daemon=True).start()
            return True, ""
        if ruta == "/analizar":
            if not (self.analizar and self.est.get("conv")):
                return False, "No hay llamada para analizar."
            self.analizar(self.est["conv"])
            return True, ""
        if ruta == "/auto":
            self._poner(auto=bool(pedido.get("auto")))
            self._ordenes.put(("replanificar", None))
            return True, ""
        if ruta == "/atendieron":
            if fase != "llamando":
                return False, "La llamada no está esperando que atiendan."
            self._ordenes.put(("atendieron", None))
            return True, ""
        if ruta in ("/siguiente", "/tecla", "/cortar"):
            if fase not in ("llamando", "en_curso") or (ruta != "/cortar" and fase != "en_curso"):
                return False, "No hay una llamada atendida."
            d = str(pedido.get("d") or "")
            if ruta == "/tecla" and not (d and all(c in "0123456789*#" for c in d)):
                return False, "Tecla inválida."
            self._ordenes.put((ruta[1:], d))
            return True, ""
        return False, "Orden desconocida."

    # --------------------------------------------------------------- login del usuario
    def _clave(self, cfg):
        return f"usuario2|{cfg['client_id_llamar']}|{cfg['region']}"   # 2: hacen falta los scopes del audio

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

    def _cfg(self, cfg=None):
        cfg = dict(cfg or self.leer_cfg())
        # un solo OAuth (Code Authorization, sin secret) sirve para analizar y para llamar
        cfg["client_id_llamar"] = cfg.get("client_id_llamar") or ("" if cfg.get("client_secret") else cfg.get("client_id", ""))
        if not cfg.get("client_id_llamar"):
            raise genesys.ErrorGenesys("Falta el Client ID del OAuth de usuario (Code Authorization) en 🔑 Clientes del analizador (ver LEEME).")
        cfg["region"] = cfg.get("region") or "sae1.pure.cloud"
        return cfg

    def token_valido(self, cfg=None):
        return bool(self._token_guardado(self._cfg(cfg)))

    def token_usuario(self, forzar=False, cfg=None, corte=None):
        """Token del usuario (entra con el navegador si hace falta). Un solo login a la vez.
        corte: threading.Event que, al activarse, deja de esperar el login."""
        cfg = self._cfg(cfg)
        with self._login_lock:
            token = None if forzar else self._token_guardado(cfg)
            if not token:
                g = genesys.Genesys(cfg["client_id_llamar"], "", cfg["region"], log=self.log)
                self._login(cfg, g, corte)
                token = g.token
        return token, cfg["region"]

    def _login(self, cfg, g, corte=None):
        if corte and corte.is_set():        # se canceló mientras esperaba que terminara otro login
            raise genesys.Cancelado()
        estado = secrets.token_urlsafe(16)  # distingue este login de una pestaña vieja que quedó abierta
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        while not self._codigos.empty():
            self._codigos.get_nowait()
        params = {"client_id": cfg["client_id_llamar"], "response_type": "code", "redirect_uri": REDIRECT,
                  "code_challenge": challenge, "code_challenge_method": "S256", "state": estado}
        prov = PROVEEDORES.get((cfg.get("proveedor") or "").strip().lower(), (cfg.get("proveedor") or "").strip().lower())
        org = (cfg.get("org") or "").strip()
        if org and prov:     # SSO configurado en Genesys (Google, Okta…): directo a ese proveedor
            params.update(org=org, provider=prov)
        else:                # sin esto Genesys reusa la sesión o la organización que recuerda el navegador
            params["prompt"] = "login"
            if org:          # login_hint=<organización>: abre el login de esa organización
                params["login_hint"] = org
        abrir_login(f"https://login.{cfg['region']}/oauth/authorize?" + urllib.parse.urlencode(params), cfg.get("navegador", ""))
        self.log(f"   Entrá con tu usuario de Genesys en el navegador (Client ID {cfg['client_id_llamar'][:8]}…"
                 + (f", organización {cfg['org']}" if cfg.get("org") else "") + ")")
        codigo, limite = None, time.time() + 180
        while codigo is None:
            if corte and corte.is_set():
                raise genesys.Cancelado()
            if time.time() > limite:
                raise genesys.ErrorGenesys("No llegó el login de Genesys en 3 minutos.")
            try:
                de, recibido = self._codigos.get(timeout=0.3)
            except queue.Empty:
                continue
            if de in (estado, ""):
                codigo = recibido
        if not codigo or codigo.startswith("error:"):
            raise genesys.ErrorGenesys("Genesys no dejó entrar: " + codigo[6:] + ". Revisá que el OAuth client sea "
                                       f"«Code Authorization» con la redirect URI {REDIRECT}.")
        r = g._http("POST", f"https://login.{cfg['region']}/oauth/token", con_token=False,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                    cuerpo=urllib.parse.urlencode({"grant_type": "authorization_code", "code": codigo, "redirect_uri": REDIRECT,
                                                   "client_id": cfg["client_id_llamar"], "code_verifier": verifier}))
        g.token = r["access_token"]
        try:   # para ver enseguida si entró a la organización equivocada
            self.log(f"   Entraste a la organización: {g._http('GET', f'{g.api}/api/v2/organizations/me').get('name', '?')}", "ok")
        except genesys.ErrorGenesys:
            pass
        self._guardar_token(cfg, g.token, time.time() + int(r.get("expires_in") or 3600))

    # --------------------------------------------------------------- la llamada
    def _planificar(self, desde, t_ref):
        """La próxima tecla pendiente vence a la misma distancia de la anterior que en la llamada original."""
        with self._lock:
            pend = [t for t in self.est["teclas"] if t["estado"] == "pendiente"]
            for t in self.est["teclas"]:
                t.pop("vence", None)
            if pend:
                pend[0]["vence"] = desde + (pend[0]["t"] - t_ref) / 1000

    def _repetir(self):
        g = mio = None
        try:
            cfg = self._cfg()
            g = genesys.Genesys(cfg["client_id_llamar"], "", cfg["region"], log=self.log)
            if not self._token_guardado(cfg):
                self._poner(msg="Entrá con tu usuario de Genesys en la pestaña que se abrió.")
            g.token, _ = self.token_usuario()
            numero = self.est["numero"]
            self.log("─" * 60)
            self.log(f"Repitiendo llamada a {numero} con {len(self.est['teclas'])} teclas", "titulo")
            try:
                yo = g._http("GET", f"{g.api}/api/v2/users/me")["id"]
            except genesys.ErrorGenesys as e:
                if getattr(e, "codigo", None) != 401:
                    raise
                g.token, _ = self.token_usuario(forzar=True)        # el token guardado venció antes de tiempo
                yo = g._http("GET", f"{g.api}/api/v2/users/me")["id"]
            pedido = {"phoneNumber": numero}
            if self.est.get("ani"):
                pedido["callerId"] = self.est["ani"]
                self.log(f"Saliendo como {self.est['ani']}")
            conv = g._http("POST", f"{g.api}/api/v2/conversations/calls", pedido)["id"]
            self._poner(fase="llamando", conv=conv, msg="Llamando…")
            self.log(f"Llamando… conversación {conv}")
            limite, consulta, t_ref, cortar, ultimo = time.time() + 90, 0, 0, False, ""
            while True:
                try:
                    orden, dato = self._ordenes.get(timeout=0.2)
                except queue.Empty:
                    orden = dato = None
                fase = self.est["fase"]
                cortar = cortar or orden == "cortar"
                if cortar and mio:
                    g._http("PATCH", f"{g.api}/api/v2/conversations/calls/{conv}/participants/{mio}", {"state": "disconnected"})
                    self.log("Cortaste la llamada.")
                    break
                if time.time() >= consulta or orden == "atendieron":   # estado real de la llamada cada 1.5 s
                    consulta = time.time() + 1.5
                    parts = g._http("GET", f"{g.api}/api/v2/conversations/calls/{conv}").get("participants") or []
                    mio = next((p["id"] for p in parts if yo in ((p.get("user") or {}).get("id"), p.get("userId"))), mio) or \
                        next((p["id"] for p in parts if p.get("purpose") in ("user", "agent")), None)
                    resumen = ", ".join(f"{p.get('purpose') or '?'}{'(yo)' if p['id'] == mio else ''}={p.get('state') or '?'}" for p in parts)
                    if resumen != ultimo:      # para ver en la consola qué devuelve Genesys
                        self.log("   Participantes: " + resumen)
                        ultimo = resumen
                    if mio and any(p["id"] == mio and p.get("state") in ("disconnected", "terminated") for p in parts):
                        self.log("La llamada terminó.")
                        break
                    if fase == "llamando":
                        if orden == "atendieron" or (mio and any(p["id"] != mio and (p.get("state") == "connected" or p.get("connectedTime"))
                                                                  and p.get("state") not in ("disconnected", "terminated") for p in parts)):
                            self._poner(fase="en_curso", t0=time.time(), msg="En curso")
                            self.log("Atendieron.")
                            self._planificar(time.time(), 0)
                        elif time.time() > limite:
                            limite = float("inf")
                            self._poner(msg="Genesys todavía no avisa que atendieron. Si ya escuchás el IVR, tocá «Ya atendieron». "
                                            "Si no suena nada, fijate que Genesys esté abierto en otra pestaña.")
                        continue
                if fase != "en_curso":
                    continue
                if orden == "replanificar":
                    self._planificar(time.time(), t_ref)
                    continue
                if orden == "tecla":
                    self._marcar(g, conv, mio, dato, "a mano")
                    continue
                with self._lock:
                    prox = next((t for t in self.est["teclas"] if t["estado"] == "pendiente"), None)
                    vencio = prox and self.est.get("auto") and prox.get("vence") and time.time() >= prox["vence"]
                if prox and (orden == "siguiente" or vencio):
                    self._marcar(g, conv, mio, prox["d"], "ya" if orden == "siguiente" else "sola")
                    with self._lock:
                        prox["estado"] = "enviada"
                    t_ref = prox["t"]
                    self._planificar(time.time(), t_ref)
                    if not any(t["estado"] == "pendiente" for t in self.est["teclas"]):
                        self.log("Se marcaron todas las teclas. Cuando termine, cortá o esperá.")
            self._poner(fase="terminada", msg="Terminó. Esperá ~1 minuto y tocá «Analizar esta llamada».")
        except genesys.ErrorGenesys as e:
            self.log("ERROR al repetir la llamada: " + str(e), "err")
            self._poner(fase="error", msg=str(e))
        except Exception as e:      # que un error inesperado no deje la llamada trabada
            self.log(f"ERROR al repetir la llamada: {e.__class__.__name__}: {e}", "err")
            self._poner(fase="error", msg=f"{e.__class__.__name__}: {e}")

    def _marcar(self, g, conv, mio, digitos, como):
        g._http("POST", f"{g.api}/api/v2/conversations/{conv}/participants/{mio}/digits", {"digits": digitos})
        self.log(f"☎ {digitos}  ({como})")
