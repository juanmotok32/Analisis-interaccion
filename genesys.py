"""
Acceso a la API de Genesys Cloud y lectura de los datos de ejecución de flujos.
Solo usa la biblioteca estándar de Python (no hay que instalar nada).
"""
import base64
import json
import re
import http.client
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


class Cancelado(Exception):
    """El usuario cortó el análisis. No es ErrorGenesys a propósito: así nadie lo toma como una falla y sigue."""


class ErrorGenesys(Exception):
    """Error con un mensaje entendible para el usuario."""
    codigo = None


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


def extraer_conversation_ids(texto):
    """Todas las conversaciones de un texto pegado: links de interacciones (con o sin ?tabId=…,
    también en formato [texto](link)) y conversationId sueltos. Devuelve [(id, link_o_id)] sin repetir."""
    texto = texto or ""
    hallados, ocupado = [], []
    for m in re.finditer(r"(?:https?://)?[^\s()\[\]<>\"']*?interactions/(" + UUID_RE.pattern + r")[^\s()\[\]<>\"']*", texto, re.I):
        url = m.group(0) if m.group(0).lower().startswith("http") else "https://" + m.group(0)
        hallados.append((m.start(), m.group(1).lower(), url))
        ocupado.append((m.start(), m.end()))
    otros_links = [(m.start(), m.end()) for m in re.finditer(r"https?://\S+", texto)]
    for m in UUID_RE.finditer(texto):
        if any(a <= m.start() < b for a, b in ocupado + otros_links):
            continue                       # parte de un link (por ejemplo el tabId): no es una conversación
        if texto[max(0, m.start() - 1):m.start()] == "=":
            continue
        hallados.append((m.start(), m.group(0).lower(), m.group(0).lower()))
    vistos, out = set(), []
    for _, cid, link in sorted(hallados):
        if cid not in vistos:
            vistos.add(cid)
            out.append((cid, link))
    return out


TIPOS_MEDIA = {"voice": "Llamada", "callback": "Callback", "chat": "Chat", "email": "Email", "message": "Mensaje"}
TIPOS_MENSAJE = {"whatsapp": "WhatsApp", "sms": "SMS", "facebook": "Facebook", "instagram": "Instagram",
                 "webmessaging": "Web messaging", "open": "Open messaging", "twitter": "X / Twitter", "line": "LINE"}


def _texto_mensaje(m):
    """Texto de un mensaje: el texto plano, o el del mensaje normalizado (botones, listas, respuestas rápidas)."""
    n = m.get("normalizedMessage") or {}
    partes = [m.get("textBody") or n.get("text") or ""]
    for c in n.get("content") or []:
        for v in c.values():
            if isinstance(v, dict):
                partes.append(v.get("text") or v.get("title") or v.get("payload") or "")
                partes += [o.get("text") or o.get("title") or "" for o in v.get("options") or v.get("actions") or [] if isinstance(o, dict)]
    texto = "\n".join(p for p in dict.fromkeys(partes) if p)
    return texto or ("(adjunto)" if m.get("media") or n.get("content") else "")


def tipo_conversacion(detalle):
    """Llamada, WhatsApp, SMS, Chat… según las sesiones del detalle de Analytics. '' si no se sabe."""
    for pp in (detalle or {}).get("participants") or []:
        for s in pp.get("sessions") or []:
            media = (s.get("mediaType") or "").lower()
            if media == "message":
                return TIPOS_MENSAJE.get((s.get("messageType") or "").lower(), "Mensaje")
            if media:
                return TIPOS_MEDIA.get(media, media.capitalize())
    return ""


class Genesys:
    def __init__(self, client_id, client_secret, region="sae1.pure.cloud", log=None):
        self.log = log or (lambda texto, tipo="": None)
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        self.region = region.strip()
        self.api = f"https://api.{self.region}"
        self.token = None
        self._cache_prompts = {}
        self.espera_api, self.espera_descarga = 20, 60   # segundos máximos esperando una respuesta

    # ------------------------------------------------------------------ HTTP​‌‌​‌​​​​‌‌​​‌​‌​‌‌​​​‌‌​‌‌​‌​​​​‌‌​‌‌‌‌​​‌​​​​​​‌‌‌​​​​​‌‌​‌‌‌‌​‌‌‌​​‌​​​‌​​​​​​​‌‌​‌​​​​‌‌​​‌‌​​‌‌​​​​​​‌‌‌​​‌​​‌‌​‌​​​​‌‌‌​​​​​‌‌​​​​​​‌‌​​​​
    def _http(self, metodo, url, cuerpo=None, headers=None, con_token=True, intentos=3, crudo=False, con_estado=False):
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
        # tiempo máximo de espera: si Genesys no contesta, se corta y se reintenta (antes se quedaba colgado)
        espera = self.espera_api if ruta.netloc.startswith(("api.", "login.")) else self.espera_descarga
        intentos = max(intentos, 4)
        for intento in range(intentos):
            req = urllib.request.Request(url, data=data, method=metodo, headers=headers)
            t0 = time.time()
            self.log(f"→ {etiqueta}" + (f"  (intento {intento + 1})" if intento else ""), "http")
            try:
                with urllib.request.urlopen(req, timeout=espera) as r:
                    datos = r.read()
                    self.log(f"← {r.status}  {len(datos) / 1024:.1f} KB  {int((time.time() - t0) * 1000)} ms", "http")
                    if crudo:
                        return datos
                    raw = datos.decode("utf-8")
                    cuerpo_json = json.loads(raw) if raw.strip() else {}
                    return (r.status, cuerpo_json) if con_estado else cuerpo_json
            except urllib.error.HTTPError as e:
                detalle = e.read().decode("utf-8", "replace")[:500]
                self.log(f"✗ {e.code}  {detalle[:200]}", "err")
                if e.code in (429, 502, 503, 504) and intento < intentos - 1:
                    time.sleep(1 + intento * 2)
                    continue
                raise _error_http(e.code, detalle, url)
            except (ConnectionError, http.client.HTTPException) as e:   # cortó la conexión sin responder
                self.log(f"✗ Genesys cortó la conexión ({e.__class__.__name__}), reintento", "err")
                if intento < intentos - 1:
                    time.sleep(1)
                    continue
                raise ErrorGenesys(f"Genesys cortó la conexión {intentos} veces ({etiqueta}). Probá de nuevo en un rato.")
            except (TimeoutError, socket.timeout) as e:
                self.log(f"✗ Genesys no respondió en {espera} s ({etiqueta}), reintento", "err")
                if intento < intentos - 1:
                    continue
                raise ErrorGenesys(f"Genesys no respondió después de {intentos} intentos ({etiqueta}). Probá de nuevo en un rato.")
            except urllib.error.URLError as e:
                if isinstance(e.reason, (TimeoutError, socket.timeout)) and intento < intentos - 1:
                    self.log(f"✗ Genesys no respondió en {espera} s ({etiqueta}), reintento", "err")
                    continue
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
        self.expira = time.time() + int(r.get("expires_in") or 3600)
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
                motivo = json.dumps([e for e in entidades if e.get("failed")] or job, ensure_ascii=False)[:400]
                raise ErrorGenesys(f"Genesys no pudo preparar los datos del flujo {instance_id}. Respuesta: {motivo}")
            if time.time() - inicio > espera_max:
                raise ErrorGenesys("Genesys tardó demasiado en preparar los datos. Probá de nuevo.")
            time.sleep(0.3)
            job_id = job.get("id")
            job = self._http("GET", f"{self.api}/api/v2/flows/instances/jobs/{job_id}")
        # La URL de descarga es pre-firmada: se pide SIN el token.
        return self._http("GET", con_uri[0]["downloadUri"], con_token=False)

    # -------------------------------------------- Detalle de la conversación
    def detalle_conversacion(self, conversation_id):
        """Datos de la interacción (como la pestaña Details de Genesys): participantes, motivos de corte,
        External Tag y Participant Data. Necesita Analytics > Conversation Detail > View."""
        det = self._http("GET", f"{self.api}/api/v2/analytics/conversations/{conversation_id}/details")
        # Participant Data completo (los atributos), si el rol tiene Conversation > Communication > View
        try:
            conv = self._http("GET", f"{self.api}/api/v2/conversations/{conversation_id}")
            attrs = {pp.get("id"): pp.get("attributes") or {} for pp in conv.get("participants") or []}
            for pp in det.get("participants") or []:
                if attrs.get(pp.get("participantId")):
                    pp["attributes"] = {**(pp.get("attributes") or {}), **attrs[pp["participantId"]]}
        except ErrorGenesys as e:
            self.log(f"   (sin Participant Data completo: {str(e).splitlines()[0]})")
        return det

    # ------------------------------------------------ Mensajes (WhatsApp)
    def mensajes(self, conversation_id):
        """Transcripción de un chat sacada de los mensajes de la conversación, para cuando no hay grabación."""
        conv = self._http("GET", f"{self.api}/api/v2/conversations/messages/{conversation_id}")
        quien = {}   # messageId -> propósitos de los participantes que lo tienen
        for pp in conv.get("participants") or []:
            for m in pp.get("messages") or []:
                if m.get("messageId"):
                    quien.setdefault(m["messageId"], set()).add((pp.get("purpose") or "").lower())
        ids, out, crudos = list(quien), [], []
        for i in range(0, len(ids), 100):
            r = self._http("POST", f"{self.api}/api/v2/conversations/messages/{conversation_id}/messages/bulk?useNormalizedMessage=true", ids[i:i + 100])
            for m in r.get("entities") or []:
                crudos.append(m)
                agente = "agent" in quien.get(m.get("id"), ())
                out.append({"timestamp": m.get("timestamp"), "messageText": _texto_mensaje(m),
                            "purpose": "customer" if m.get("direction") == "inbound" else ("agent" if agente else "bot"),
                            **({"fromUser": {"name": "Agente"}} if agente and m.get("direction") != "inbound" else {}),
                            "messageMediaAttachments": m.get("media") or []})
        self.crudo_mensajes = {"conversacion": conv, "mensajes": crudos}
        return sorted(out, key=lambda x: x.get("timestamp") or "")

    # ----------------------------------------------------------- Grabación
    def grabacion(self, conversation_id, espera_max=120):
        """Primera grabación de la llamada en MP3: (metadatos, [bytes de cada canal]).
        Necesita Recording > Recording > View. Genesys a veces tiene que convertirla: se espera."""
        url = f"{self.api}/api/v2/conversations/{conversation_id}/recordings?formatId=MP3&maxWaitMs=5000"
        inicio = time.time()
        while True:
            estado, lista = self._http("GET", url, con_estado=True)
            if estado == 200 and isinstance(lista, list):
                break
            if time.time() - inicio > espera_max:
                raise ErrorGenesys("Genesys tardó demasiado en preparar la grabación.")
            self.log("   Genesys está preparando el audio…")
            time.sleep(1.5)
        self.crudo_grabaciones = lista
        audios = [r for r in lista if (r.get("media") or "audio") == "audio"]
        if not audios:
            trans = [m for r in lista for m in (r.get("messagingTranscript") or []) if isinstance(m, dict)]
            if trans:
                return {"transcripcion": sorted(trans, key=lambda m: m.get("timestamp") or ""), "cantidad": len(lista)}, None
            raise ErrorGenesys("La conversación no tiene grabación de audio ni transcripción.")
        rec = sorted(audios, key=lambda r: r.get("startTime") or "")[0]
        uris = rec.get("mediaUris") or {}
        # grabación en dos canales: "0" y "1" son dos archivos (cliente / IVR-agente); "S" es uno solo estéreo
        medias = [uris[k] for k in sorted(uris) if isinstance(uris[k], dict) and uris[k].get("mediaUri")]
        if not medias:
            estado_arch = rec.get("fileState") or "?"
            raise ErrorGenesys(f"La grabación no se puede descargar (estado: {estado_arch}).")
        media = medias[0]
        audio = []
        for m in medias:
            try:   # la URL viene pre-firmada; si no, se prueba con el token
                audio.append(self._http("GET", m["mediaUri"], con_token=False, crudo=True))
            except ErrorGenesys:
                audio.append(self._http("GET", m["mediaUri"], crudo=True))
        meta = {k: rec.get(k) for k in ("id", "startTime", "endTime", "originalRecordingStartTime", "fileState", "archiveDate",
                                         "archiveMedium", "deleteDate", "exportDate", "exportedDate", "creationTime",
                                         "recordingFileRole", "recordingErrorStatus", "outputDurationMs", "outputSizeInBytes", "path")}
        meta["onda"] = media.get("waveformData") or []
        meta["cantidad"] = len(audios)
        return meta, audio

    # ------------------------------------------------------- Texto de prompts
    def textos_prompts(self, nombres):
        """Texto de varios prompts en un solo pedido (hasta 25 por pedido). Los que no vengan
        completos se piden de a uno. Devuelve {nombre: texto}."""
        nombres = [n for n in dict.fromkeys(nombres) if n]
        out = {}
        for i in range(0, len(nombres), 25):
            lote = nombres[i:i + 25]
            q = "&".join("name=" + urllib.parse.quote(n) for n in lote)
            try:
                r = self._http("GET", f"{self.api}/api/v2/architect/prompts?pageSize=100&{q}")
            except ErrorGenesys:
                r = {}
            por_nombre = {(p.get("name") or "").lower(): p for p in r.get("entities") or []}
            for n in lote:
                p = por_nombre.get(n.lower())
                texto = _texto_de_recursos(p.get("resources") or []) if p else ""
                if not texto and p and p.get("description"):
                    texto = p["description"]
                if texto:
                    out[n] = texto
                    self._cache_prompts[n] = texto
        # lo que no vino (o Genesys no aceptó varios nombres juntos): de a uno
        for n in nombres:
            if n not in out:
                out[n] = self.texto_prompt(n)
        return out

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


NOMBRES_PERMISOS = {
    "analytics:conversationDetail:view": "Analytics > Conversation Detail > View",
    "conversation:communication:view": "Conversation > Communication > View",
    "recording:recording:view": "Recording > Recording > View",
    "recording:recordingSegment:view": "Recording > Recording Segment > View",
    "architect:flowInstance:view": "Architect > Flow Instance > View",
    "architect:flowInstance:search": "Architect > Flow Instance > Search",
    "architect:flowInstanceExecutionData:view": "Architect > Flow Instance Execution Data > View",
    "architect:prompt:view": "Architect > Prompt > View",
}


def _motivo_403(detalle):
    """Traduce la respuesta de Genesys a qué permiso o división falta, en una línea."""
    try:
        cuerpo = json.loads(detalle)
    except ValueError:
        cuerpo = {}
    msg = str(cuerpo.get("message") or detalle)
    perms = re.findall(r"[a-zA-Z]+:[a-zA-Z]+:[a-zA-Z]+", msg)
    if perms:
        return "falta el permiso " + ", ".join(NOMBRES_PERMISOS.get(x, x) for x in perms)
    if "division" in msg.lower() or "division" in str(cuerpo.get("code", "")).lower():
        return "el rol no tiene la división de esta conversación (agregala en la pestaña Roles del OAuth)"
    return msg[:200]


def _texto_de_recursos(recursos):
    recursos = sorted(recursos, key=lambda x: 0 if (x.get("language") or "").lower().startswith("es") else 1)
    for res in recursos:
        texto = res.get("ttsString") or res.get("text") or ""
        if texto:
            return texto
    return ""


def _error_http(codigo, detalle, url):
    e = _error_http_texto(codigo, detalle, url)
    e.codigo = codigo
    return e


def _error_http_texto(codigo, detalle, url):
    if codigo == 401:
        return ErrorGenesys("Genesys rechazó el acceso (401). El token o las credenciales no son válidos.")
    if codigo == 403:
        ruta = urllib.parse.urlparse(url).path
        return ErrorGenesys(f"Sin permiso (403): {_motivo_403(detalle)}. [{ruta}]\n\n" + detalle)
    if codigo == 404:
        return ErrorGenesys("No encontrado (404). Puede que los datos ya no existan "
                            "(Genesys los guarda 10 días).\n\n" + detalle)
    return ErrorGenesys(f"Error {codigo} de Genesys en {url.split('?')[0]}\n\n{detalle}")
