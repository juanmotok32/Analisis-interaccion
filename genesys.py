"""
Acceso a la API de Genesys Cloud y lectura de los datos de ejecución de flujos.
Solo usa la biblioteca estándar de Python (no hay que instalar nada).
"""
import base64
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


class ErrorGenesys(Exception):
    """Error con un mensaje entendible para el usuario."""


def extraer_conversation_id(texto):
    """Saca el conversationId de un link de Genesys (o del ID pegado solo)."""
    texto = (texto or "").strip()
    m = re.search(r"interactions/(" + UUID_RE.pattern + ")", texto, re.I)
    if m:
        return m.group(1).lower()
    m = UUID_RE.search(texto)
    if m:
        return m.group(0).lower()
    raise ErrorGenesys("No encontré un conversationId en lo que pegaste. "
                       "Pegá el link completo de la interacción.")


class Genesys:
    def __init__(self, client_id, client_secret, region="sae1.pure.cloud", log=None):
        self.log = log or (lambda texto, tipo="": None)
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        self.region = region.strip()
        self.api = f"https://api.{self.region}"
        self.token = None
        self._cache_prompts = {}

    # ------------------------------------------------------------------ HTTP
    def _http(self, metodo, url, cuerpo=None, headers=None, con_token=True, intentos=3):
        headers = dict(headers or {})
        if con_token:
            headers["Authorization"] = "Bearer " + self.token
        data = None
        if cuerpo is not None:
            if isinstance(cuerpo, (dict, list)):
                data = json.dumps(cuerpo).encode("utf-8")
                headers.setdefault("Content-Type", "application/json")
            else:
                data = cuerpo.encode("utf-8")
        ruta = urllib.parse.urlparse(url)
        etiqueta = (f"{metodo} {ruta.path}" if ruta.netloc.startswith(("api.", "login."))
                    else f"{metodo} descarga de datos ({ruta.netloc.split('.')[0]})")
        for intento in range(intentos):
            req = urllib.request.Request(url, data=data, method=metodo, headers=headers)
            t0 = time.time()
            self.log(f"→ {etiqueta}", "http")
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    raw = r.read().decode("utf-8")
                    self.log(f"← {r.status}  {len(raw) / 1024:.1f} KB  {int((time.time() - t0) * 1000)} ms", "http")
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                detalle = e.read().decode("utf-8", "replace")[:500]
                self.log(f"✗ {e.code}  {detalle[:200]}", "err")
                if e.code == 429 and intento < intentos - 1:
                    time.sleep(2 + intento * 2)
                    continue
                raise _error_http(e.code, detalle, url)
            except urllib.error.URLError as e:
                self.log(f"✗ sin conexión: {e.reason}", "err")
                if intento < intentos - 1:
                    time.sleep(2)
                    continue
                raise ErrorGenesys(f"No pude conectarme a Genesys ({e.reason}). "
                                   "¿Tenés internet / VPN?")

    # ----------------------------------------------------------------- Login
    def login(self):
        basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        try:
            r = self._http("POST", f"https://login.{self.region}/oauth/token",
                           cuerpo="grant_type=client_credentials",
                           headers={"Authorization": "Basic " + basic,
                                    "Content-Type": "application/x-www-form-urlencoded"},
                           con_token=False)
        except ErrorGenesys as e:
            raise ErrorGenesys("El Client ID o el Client Secret no son válidos. "
                               "Tocá «Cambiar credenciales» y cargalos de nuevo.\n\n" + str(e))
        self.token = r.get("access_token")
        if not self.token:
            raise ErrorGenesys("Genesys no devolvió un token. Revisá las credenciales.")

    # ------------------------------------------------- Buscar flujos de la conv
    def buscar_flujos(self, conversation_id):
        url = f"{self.api}/api/v2/flows/instances/query?pageSize=100"
        variantes = [
            {"query": [{"and": [{"key": "ConversationId", "operator": "eq", "value": conversation_id}]}]},
            {"query": [{"criteria": {"key": "ConversationId", "operator": "eq", "value": conversation_id}}]},
        ]
        ultimo_error = None
        for cuerpo in variantes:
            try:
                r = self._http("POST", url, cuerpo)
                entidades = r.get("entities") or []
                if entidades:
                    entidades.sort(key=lambda x: x.get("startDateTime") or "")
                    return entidades
                ultimo_error = None
            except ErrorGenesys as e:
                ultimo_error = e
        if ultimo_error:
            raise ultimo_error
        return []

    # ------------------------------------------- Datos de ejecución de 1 flujo
    def datos_ejecucion(self, instance_id, espera_max=90):
        job = self._http("GET", f"{self.api}/api/v2/flows/instances/{instance_id}")
        inicio = time.time()
        while True:
            entidades = job.get("entities") or []
            con_uri = [e for e in entidades if e.get("downloadUri")]
            estado = (job.get("jobState") or "").lower()
            if con_uri:
                break
            if estado == "failed" or any(e.get("failed") for e in entidades):
                raise ErrorGenesys(f"Genesys no pudo preparar los datos del flujo {instance_id}.")
            if time.time() - inicio > espera_max:
                raise ErrorGenesys("Genesys tardó demasiado en preparar los datos. Probá de nuevo.")
            self.log(f"   Genesys está preparando los datos (estado: {job.get('jobState') or '?'})…")
            time.sleep(1.5)
            job_id = job.get("id")
            job = self._http("GET", f"{self.api}/api/v2/flows/instances/jobs/{job_id}")
        # La URL de descarga es pre-firmada: se pide SIN el token.
        return self._http("GET", con_uri[0]["downloadUri"], con_token=False)

    # ------------------------------------------------------- Texto de prompts
    def texto_prompt(self, nombre):
        """Devuelve el texto (TTS) en español de un prompt de usuario, si existe."""
        if nombre in self._cache_prompts:
            return self._cache_prompts[nombre]
        texto = ""
        try:
            q = urllib.parse.quote(nombre)
            r = self._http("GET", f"{self.api}/api/v2/architect/prompts?name={q}&pageSize=5")
            for p in r.get("entities") or []:
                if (p.get("name") or "").lower() != nombre.lower():
                    continue
                recursos = p.get("resources") or []
                if not recursos and p.get("id"):
                    rr = self._http("GET", f"{self.api}/api/v2/architect/prompts/{p['id']}/resources")
                    recursos = rr.get("entities") or []
                recursos.sort(key=lambda x: 0 if (x.get("language") or "").lower().startswith("es") else 1)
                for res in recursos:
                    texto = res.get("ttsString") or res.get("text") or ""
                    if texto:
                        break
                if not texto:
                    texto = p.get("description") or ""
                break
        except ErrorGenesys:
            texto = ""
        self._cache_prompts[nombre] = texto
        return texto


def _error_http(codigo, detalle, url):
    if codigo == 401:
        return ErrorGenesys("Genesys rechazó el acceso (401). El token o las credenciales no son válidos.")
    if codigo == 403:
        return ErrorGenesys("Sin permiso (403). Al rol del OAuth le falta un permiso o la división "
                            "del flujo no está asignada (hoy solo tiene UAT).\n\n" + detalle)
    if codigo == 404:
        return ErrorGenesys("No encontrado (404). Puede que los datos ya no existan "
                            "(Genesys los guarda 10 días).\n\n" + detalle)
    return ErrorGenesys(f"Error {codigo} de Genesys en {url.split('?')[0]}\n\n{detalle}")
