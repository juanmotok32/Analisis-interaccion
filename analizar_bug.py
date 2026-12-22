"""
Analizador de conversaciones de Genesys
------------------------------------
Pegás el link de la interacción, tocás «Analizar» y se abre un informe con
todo lo que hizo el cliente: flujo por flujo, qué audio sonó y qué tecla marcó.
"""
import base64
import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import traceback
import webbrowser
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

sys.path.insert(0, str(Path(__file__).resolve().parent))
import genesys  # noqa: E402
import informe  # noqa: E402
import llamador  # noqa: E402
import guia_permisos  # noqa: E402
import actualizar  # noqa: E402
import modelo  # noqa: E402
import perfiles  # noqa: E402

CARPETA = Path(__file__).resolve().parent
CARPETA_INFORMES = CARPETA / "informes"
CARPETA_CRUDOS = CARPETA / "datos_crudos"
CONFIG = Path(os.environ.get("APPDATA") or Path.home()) / "AnalizadorBugs" / "config.json"
REGION_DEFECTO = "sae1.pure.cloud"
HISTORIAL = CARPETA / "historial.json"
CACHE_PROMPTS = CARPETA / "cache_prompts.json"   # el texto de los audios casi no cambia: se guarda 7 días
DIAS_CACHE = 7
HILOS = 8                                        # pedidos a Genesys en paralelo
CARPETA_VISIOS = CARPETA / "visios"


# -------------------------------------------------------------- historial
def leer_historial():
    try:
        return json.loads(HISTORIAL.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def agregar_historial(entrada):
    hist = [h for h in leer_historial() if h.get("conv") != entrada["conv"]]
    hist.insert(0, entrada)
    HISTORIAL.write_text(json.dumps(hist[:300], indent=2, ensure_ascii=False), encoding="utf-8")


def quitar_historial(conv):
    hist = [h for h in leer_historial() if h.get("conv") != conv]
    HISTORIAL.write_text(json.dumps(hist, indent=2, ensure_ascii=False), encoding="utf-8")


# ----------------------------------------------------------------- config
def leer_config():
    """Credenciales del cliente en uso (perfil activo), o {} si no hay ninguno."""
    return perfiles.activo(perfiles.leer(CONFIG)) or {}


# ------------------------------------------------------------ análisis
def analizar(link, cfg, avisar, log, corte=None):
    T = {"inicio": time.time()}
    conv = genesys.extraer_conversation_id(link)
    log(f"ConversationId: {conv}", "ok")
    g = genesys.Genesys(cfg["client_id"], cfg["client_secret"], cfg.get("region") or REGION_DEFECTO, log=log)

    avisar("Conectando con Genesys…")
    con_usuario = not cfg.get("client_secret")   # OAuth Code Authorization: se analiza con tu usuario

    def entrar(forzar=False):
        if con_usuario:
            if not LLAMADOR.token_valido(cfg) or forzar:
                avisar("Entrá con tu usuario de Genesys en el navegador…")
            g.token, _ = LLAMADOR.token_usuario(forzar=forzar, cfg=cfg, corte=corte)
        else:
            g.login(); guardar_token(g)

    if not con_usuario and usar_token_guardado(g):
        log("Login OK ✓ (sesión guardada)", "ok")
    else:
        entrar()
        log("Login OK ✓" + (" (con tu usuario)" if con_usuario else ""), "ok")

    avisar("Buscando los flujos de la conversación…")
    try:
        instancias = g.buscar_flujos(conv)
    except genesys.ErrorGenesys as e:
        if e.codigo != 401:
            raise
        entrar(forzar=True)          # la sesión guardada venció: se renueva y se reintenta
        instancias = g.buscar_flujos(conv)
    T["busqueda"] = time.time()
    if not instancias:
        raise genesys.ErrorGenesys(
            "No encontré flujos para esta conversación.\n\n"
            "Posibles motivos:\n• Pasaron más de 10 días (Genesys borra el historial).\n"
            "• El flujo está en una división que el OAuth no tiene asignada (hoy: UAT).\n"
            "• El flujo no tiene activado el guardado de datos de ejecución.")

    log(f"Se encontraron {len(instancias)} flujos:", "ok")
    for inst in instancias:
        error = inst.get("flowErrorReason") if inst.get("flowErrorReason") not in (None, "", "NONE") else ""
        log(f"   • {inst.get('flowName')}  v{inst.get('flowVersion')}  "
            f"({(inst.get('startDateTime') or '')[11:19]} UTC)" + (f"  ⚠ {error}" if error else ""))
    crudos = CARPETA_CRUDOS / conv
    crudos.mkdir(parents=True, exist_ok=True)
    pool = ThreadPoolExecutor(max_workers=HILOS)
    # la grabación y los datos de la interacción no dependen de nada: se piden ya, cada uno por su lado
    fut_det = pool.submit(buscar_detalle, g, conv, log)
    fut_rec = pool.submit(buscar_grabacion, g, conv, log)
    cache = leer_cache_prompts()
    pedidos, futs_prompts, candado = set(), [], threading.Lock()
    def pedir_textos(codigos_nuevos):     # se piden apenas aparecen en un flujo, sin esperar al resto
        with candado:
            nuevos = [c for c in codigos_nuevos if c not in cache and c not in pedidos]
            pedidos.update(nuevos)
        if nuevos:
            futs_prompts.append(pool.submit(g.textos_prompts, nuevos))

    avisar(f"Leyendo los {len(instancias)} flujos en paralelo…")
    listos = [0]
    def leer(n_inst):
        n, inst = n_inst
        nombre = inst.get("flowName") or inst.get("id")
        try:
            datos = g.datos_ejecucion(inst["id"])
            registro = {"instancia": inst, "datos": datos}
        except genesys.ErrorGenesys as e:
            log(f"   ⚠ {nombre}: {e}", "err")
            datos = {"flow": {"flowName": nombre, "flowVersion": inst.get("flowVersion"), "execution": [],
                              "startDateTime": inst.get("startDateTime"), "endDateTime": inst.get("endDateTime")}}
            registro = {"instancia": inst, "datos": datos, "sin_datos": str(e).splitlines()[0]}
        pedir_textos(re.findall(r'"promptName"\s*:\s*"Prompt\.([^"]+)"', json.dumps(datos)))
        (crudos / f"{n:02d}_{_seguro(nombre)}.json").write_text(
            json.dumps(registro, indent=2, ensure_ascii=False), encoding="utf-8")
        listos[0] += 1
        avisar(f"Flujos leídos: {listos[0]} de {len(instancias)} ({nombre})")
        return registro
    registros = list(pool.map(leer, enumerate(instancias, 1)))   # mantiene el orden original
    T["flujos"] = time.time()

    avisar("Ordenando lo que pasó en la llamada…")
    m = modelo.construir(registros, conv)
    for f in m["flujos"]:
        visibles = [p for p in m["pasos"] if p["f"] == f["i"] and not p.get("oculto")]
        log(f"   {f['corto']}: {f['n_acciones']} acciones, {len(visibles)} pasos, teclas: "
            f"{', '.join(f['teclas']) if f['teclas'] else '(ninguna)'}  [salida {f['salida']}]", "ok")
        for p in visibles:
            if p["tipo"] in ("tecla", "sinrespuesta", "transfer", "datos") or p["problema"]:
                extra = p.get("valor") or p.get("destino") or p.get("resultado") or ""
                log(f"     {p['hora']}  {p['titulo'][:40]:<40} {extra}", "err" if p["problema"] else "")
    for x in m.get("lectura") or []:
        log(f"   ⚠ {x}", "err")
    for x in m["problemas"]:
        log(f"   ⚠ {x['texto']}", "err")
    log(f"   Final: {m['llamada']['final']}", "ok")

    codigos = sorted({a["codigo"] for p in m["pasos"] for lista in (p.get("audios"), p.get("pidio"))
                      for a in (lista or []) if a.get("t") == "prompt"})
    pedir_textos(codigos)                 # por si alguno no apareció al leer los flujos
    avisar(f"Textos de los audios: {len(codigos) - len(pedidos)} ya guardados, {len(pedidos)} pedidos a Genesys")
    for f in list(futs_prompts):
        for codigo, texto in f.result().items():
            cache[codigo] = {"texto": texto, "fecha": time.time()}
            log(f"   {codigo}: {texto[:80] or '(sin texto)'}")
    guardar_cache_prompts(cache)
    textos = {c: cache[c]["texto"] for c in codigos if cache.get(c, {}).get("texto")}
    T["audios"] = time.time()

    visios = buscar_visios(m, log)
    if not (fut_det.done() and fut_rec.done()):
        avisar("Esperando la grabación…")
    extras = {**fut_det.result(), **fut_rec.result()}
    extras["tipo"] = genesys.tipo_conversacion(extras.get("detalle"))
    if extras["tipo"]:
        log(f"   Tipo de conversación: {extras['tipo']}", "ok")
    T["grabacion"] = time.time()
    pool.shutdown(wait=False)

    avisar("Armando el informe…")
    html = informe.generar(m, textos, link.strip(), g.region, visios, extras)
    CARPETA_INFORMES.mkdir(exist_ok=True)
    archivo = CARPETA_INFORMES / f"recorrido_{conv[:8]}_{datetime.now():%Y%m%d_%H%M}.html"
    archivo.write_text(html, encoding="utf-8")
    log(f"Datos crudos guardados en: {crudos}")
    log(f"Informe listo: {archivo}", "ok")
    T["fin"] = time.time()
    d = lambda a, b: f"{T[b] - T[a]:.1f} s"
    log(f"⏱ Total {d('inicio', 'fin')}  ·  login y búsqueda {d('inicio', 'busqueda')}  ·  flujos {d('busqueda', 'flujos')}"
        f"  ·  textos de audio {d('flujos', 'audios')}  ·  espera de grabación {d('audios', 'grabacion')}"
        f"  ·  informe {d('grabacion', 'fin')}", "ok")
    agregar_historial({
        "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "conv": conv,
        "link": link.strip(),
        "recorrido": " → ".join(f["corto"] for f in m["flujos"]),
        "teclas": ", ".join(t for f in m["flujos"] for t in f["teclas"]),
        "errores": len(m["problemas"]),
        "informe": str(archivo),
        "cliente": cfg.get("id"),
        "cliente_nombre": cfg.get("nombre", ""),
        "tipo": extras.get("tipo", ""),
    })
    return archivo


def leer_cache_prompts():
    try:
        datos = json.loads(CACHE_PROMPTS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    limite = time.time() - DIAS_CACHE * 86400
    return {k: v for k, v in datos.items() if isinstance(v, dict) and v.get("fecha", 0) > limite}


def guardar_cache_prompts(cache):
    try:
        CACHE_PROMPTS.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


TOKEN = CONFIG.parent / "sesion.json"
LLAMADOR = None   # servidor local: llamadas del informe y login con el usuario


def usar_token_guardado(g):
    """Reusa el token de la corrida anterior si le quedan más de 5 minutos (ahorra el login)."""
    try:
        t = json.loads(TOKEN.read_text(encoding="utf-8")).get(f"{g.client_id}|{g.region}") or {}
    except (OSError, ValueError, AttributeError):
        return False
    if t.get("token") and t.get("expira", 0) > time.time() + 300:
        g.token, g.expira = t["token"], t["expira"]
        return True
    return False


def guardar_token(g):
    try:
        TOKEN.parent.mkdir(parents=True, exist_ok=True)
        try:
            todas = json.loads(TOKEN.read_text(encoding="utf-8"))
            todas = todas if isinstance(todas, dict) and "token" not in todas else {}
        except (OSError, ValueError):
            todas = {}
        todas = {k: v for k, v in todas.items() if isinstance(v, dict) and v.get("expira", 0) > time.time()}
        todas[f"{g.client_id}|{g.region}"] = {"token": g.token, "expira": getattr(g, "expira", time.time() + 3000)}
        TOKEN.write_text(json.dumps(todas), encoding="utf-8")
    except OSError:
        pass


def buscar_detalle(g, conv, log):
    extras = {}
    try:
        extras["detalle"] = g.detalle_conversacion(conv)
        log("   Datos de la interacción ✓", "ok")
    except genesys.ErrorGenesys as e:
        extras["detalle_error"] = str(e).splitlines()[0]
        log(f"   Sin datos de la interacción: {extras['detalle_error']}", "err")
    _guardar_crudo(conv, "detalle.json", extras.get("detalle"))
    return extras


def _guardar_crudo(conv, nombre, datos):
    if datos is None:
        return
    try:
        (CARPETA_CRUDOS / conv / nombre).write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def buscar_grabacion(g, conv, log):
    """Si falta un permiso, el informe sale igual sin la grabación."""
    extras = {}
    try:
        meta, audio = g.grabacion(conv)
        if audio is None:
            extras["transcripcion"] = meta["transcripcion"]
            log(f"   Transcripción ✓  {len(meta['transcripcion'])} mensajes", "ok")
        else:
            meta["b64"] = "|".join(base64.b64encode(a).decode("ascii") for a in audio)   # un MP3 por canal
            extras["grabacion"] = meta
            log(f"   Grabación ✓  {sum(map(len, audio)) / 1024 / 1024:.1f} MB" + (f" ({len(audio)} canales)" if len(audio) > 1 else ""), "ok")
    except genesys.ErrorGenesys as e:
        try:   # chats sin grabación: la charla sale de los mensajes de la conversación
            trans = g.mensajes(conv)
            if not trans:
                raise e
            extras["transcripcion"] = trans
            log(f"   Transcripción ✓  {len(trans)} mensajes (de los mensajes de la conversación)", "ok")
        except genesys.ErrorGenesys:
            extras["grabacion_error"] = str(e).splitlines()[0]
            log(f"   Sin grabación: {extras['grabacion_error']}", "err")
    _guardar_crudo(conv, "grabaciones.json", getattr(g, "crudo_grabaciones", None))
    _guardar_crudo(conv, "mensajes.json", getattr(g, "crudo_mensajes", None))
    return extras


def buscar_visios(m, log):
    """PDF de la carpeta «visios» cuyo nombre contiene el nombre de un flujo de la llamada."""
    CARPETA_VISIOS.mkdir(exist_ok=True)
    norm = lambda t: re.sub(r"[^A-Z0-9]", "", str(t).upper())
    nombres = sorted({f["nombre"] for f in m["flujos"]}, key=len, reverse=True)
    elegidos = {}
    for pdf in sorted(CARPETA_VISIOS.glob("*.pdf")):
        n = next((x for x in nombres if norm(x) in norm(pdf.stem)), None)
        if n and n not in elegidos:
            elegidos[n] = pdf
    lista = []
    for n, pdf in elegidos.items():
        lista.append({"archivo": pdf.name, "b64": base64.b64encode(pdf.read_bytes()).decode("ascii")})
        log(f"   Visio de {n}: {pdf.name}", "ok")
    if not lista:
        log("   (no hay Visios en la carpeta «visios» para estos flujos; los podés cargar desde el informe)")
    return lista


def _seguro(texto):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(texto))[:60]


# ------------------------------------------------------------------- UI
class App:
    def __init__(self, root):
        self.corte = threading.Event()   # se activa para cortar el análisis en curso
        self.root = root
        root.title("Analizador de conversaciones · Genesys")
        alto = min(820, root.winfo_screenheight() - 100)   # que no quede debajo de la barra de tareas en pantallas chicas
        root.geometry(f"880x{alto}+{max(0, (root.winfo_screenwidth() - 880) // 2)}+10")
        root.minsize(640, min(640, alto))
        root.configure(bg="#f4f5f9")

        est = ttk.Style()
        try:
            est.theme_use("vista" if sys.platform == "win32" else "clam")
        except tk.TclError:
            pass
        est.configure("Grande.TButton", font=("Segoe UI", 12, "bold"), padding=(10, 8))
        est.configure("Treeview", font=("Segoe UI", 9), rowheight=22)
        est.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        marco = tk.Frame(root, bg="#f4f5f9", padx=24, pady=20)
        marco.pack(fill="both", expand=True)

        tk.Label(marco, text="Analizador de conversaciones", font=("Segoe UI", 18, "bold"),
                 bg="#f4f5f9", fg="#1e1b4b").pack(anchor="w")
        tk.Label(marco, text="Pegá uno o varios links de interacción (o conversationId) y tocá «Analizar».",
                 font=("Segoe UI", 10), bg="#f4f5f9", fg="#6b7085").pack(anchor="w", pady=(0, 12))

        fila = tk.Frame(marco, bg="#f4f5f9")
        fila.pack(fill="x")
        self.link = tk.Text(fila, font=("Segoe UI", 11), height=3, wrap="word", relief="solid", bd=1,
                            highlightthickness=1, highlightcolor="#4338ca", highlightbackground="#c9ccd6", padx=8, pady=6)
        self.link.pack(side="left", fill="x", expand=True)
        lado = tk.Frame(fila, bg="#f4f5f9")
        lado.pack(side="left", padx=(8, 0), anchor="n")
        ttk.Button(lado, text="Pegar", command=self.pegar).pack(fill="x")
        ttk.Button(lado, text="Borrar", command=lambda: (self.link.delete("1.0", "end"), self.contar())).pack(fill="x", pady=(4, 0))
        self.detectadas = tk.Label(marco, text="", font=("Segoe UI", 9), bg="#f4f5f9", fg="#6b7085")
        self.detectadas.pack(anchor="w", pady=(4, 0))
        self.link.bind("<Return>", lambda e: (self.iniciar(), "break")[1])     # Enter analiza
        self.link.bind("<Shift-Return>", lambda e: None)                     # Shift+Enter: otra línea
        self.link.bind("<KeyRelease>", lambda e: self.contar())
        self.link.bind("<<Paste>>", lambda e: self.root.after(10, self.contar))
        self.link.focus()

        self.boton = ttk.Button(marco, text="Analizar", style="Grande.TButton", command=self.iniciar)
        self.boton.pack(fill="x", pady=(14, 8))

        self.barra = ttk.Progressbar(marco, mode="indeterminate")
        self.estado = tk.Label(marco, text="", font=("Segoe UI", 10), bg="#f4f5f9", fg="#4338ca")
        self.estado.pack(anchor="w")

        # ---- consola
        cab = tk.Frame(marco, bg="#f4f5f9")
        cab.pack(fill="x", pady=(10, 4))
        tk.Label(cab, text="Consola", font=("Segoe UI", 10, "bold"), bg="#f4f5f9", fg="#1e1b4b").pack(side="left")
        for texto, cmd in (("Limpiar", self.limpiar_log), ("Copiar", self.copiar_log)):
            ttk.Button(cab, text=texto, command=cmd).pack(side="right", padx=(6, 0))
        caja = tk.Frame(marco, bg="#11131c")
        caja.pack(fill="both", expand=True)
        self.consola = tk.Text(caja, bg="#11131c", fg="#d1d5db", insertbackground="#d1d5db",
                               font=("Consolas", 9), relief="flat", padx=10, pady=8, wrap="word", height=10)
        barra_scroll = ttk.Scrollbar(caja, command=self.consola.yview)
        self.consola.configure(yscrollcommand=barra_scroll.set, state="disabled")
        barra_scroll.pack(side="right", fill="y")
        self.consola.pack(side="left", fill="both", expand=True)
        for tag, color in (("ok", "#34d399"), ("err", "#f87171"), ("http", "#6b7280"),
                           ("titulo", "#a5b4fc"), ("hora", "#4b5563")):
            self.consola.tag_configure(tag, foreground=color)
        self.log("Listo para analizar. Pegá un link y tocá «Analizar».", "titulo")

        # ---- historial
        cab_h = tk.Frame(marco, bg="#f4f5f9")
        cab_h.pack(fill="x", pady=(12, 4))
        tk.Label(cab_h, text="Historial de conversaciones analizadas", font=("Segoe UI", 10, "bold"),
                 bg="#f4f5f9", fg="#1e1b4b").pack(side="left")
        for texto, cmd in (("Quitar", self.h_quitar), ("Copiar ID", self.h_copiar),
                           ("Volver a analizar", self.h_reanalizar), ("Abrir informe", self.h_abrir)):
            ttk.Button(cab_h, text=texto, command=cmd).pack(side="right", padx=(6, 0))
        caja_h = tk.Frame(marco, bg="#f4f5f9")
        caja_h.pack(fill="both", expand=True)
        cols = ("fecha", "cliente", "tipo", "conv", "recorrido", "teclas", "err")
        self.hist = ttk.Treeview(caja_h, columns=cols, show="headings", height=7, selectmode="browse")
        for col, titulo, ancho, estira in (("fecha", "Fecha", 105, False), ("cliente", "Cliente", 90, False), ("tipo", "Tipo", 80, False),
                                           ("conv", "ConversationId", 245, False),
                                           ("recorrido", "Recorrido", 220, True), ("teclas", "Teclas", 110, True),
                                           ("err", "Err.", 36, False)):
            self.hist.heading(col, text=titulo, anchor="w")
            self.hist.column(col, width=ancho, minwidth=ancho if not estira else 60, stretch=estira, anchor="w")
        self.hist.tag_configure("con_error", foreground="#dc2626")
        sc_h = ttk.Scrollbar(caja_h, command=self.hist.yview)
        self.hist.configure(yscrollcommand=sc_h.set)
        sc_h.pack(side="right", fill="y")
        self.hist.pack(side="left", fill="both", expand=True)
        self.hist.bind("<Double-1>", lambda e: self.h_abrir())
        self.cargar_historial()

        abajo = tk.Frame(marco, bg="#f4f5f9")
        abajo.pack(side="bottom", fill="x", pady=(8, 0), before=cab)
        est.configure("Abajo.TButton", font=("Segoe UI", 10, "bold"), padding=(14, 7))
        self.b_clientes = ttk.Button(abajo, text="🔑  Clientes", style="Abajo.TButton", command=self.pedir_credenciales)
        self.b_clientes.pack(side="left")
        ttk.Button(abajo, text="📁  Abrir carpeta de informes", style="Abajo.TButton",
                   command=self.abrir_informes).pack(side="left", padx=(10, 0))
        tk.Button(abajo, text="📖  Guía", font=("Segoe UI", 10, "bold"), bg="#2e9d4a", fg="#fff", activebackground="#257f3c",
                  activeforeground="#fff", relief="flat", padx=16, pady=6, cursor="hand2",
                  command=lambda: guia_permisos.abrir(self.root)).pack(side="left", padx=(10, 0))

        global LLAMADOR
        LLAMADOR = llamador.Llamador(leer_config, self.log, TOKEN, analizar=self.analizar_externo, carpeta_informes=CARPETA_INFORMES)
        LLAMADOR.iniciar()   # para «Repetir llamada» del informe y el login con tu usuario
        root.after(1500, lambda: actualizar.revisar(root, CARPETA, self.log))   # ¿hay versión nueva en GitHub?
        self.mostrar_cliente()
        if not leer_config().get("client_id"):
            root.after(300, self.pedir_credenciales)

    def mostrar_cliente(self):
        nombre = leer_config().get("nombre") or ""
        self.boton.config(text=f"Analizar en {nombre}" if nombre else "Analizar")
        self.b_clientes.config(text=f"🔑  Clientes ({nombre})" if nombre else "🔑  Clientes")
        self.cargar_historial()

    def _nombre_cliente(self, h):
        p = perfiles.por_id(perfiles.leer(CONFIG), h.get("cliente")) if h.get("cliente") else None
        return (p or {}).get("nombre") or h.get("cliente_nombre") or "—"

    def pegar(self):
        try:
            texto = self.root.clipboard_get()
        except tk.TclError:
            return
        self.link.delete("1.0", "end")
        self.link.insert("1.0", texto.strip())
        self.contar()

    def abrir_informes(self):
        CARPETA_INFORMES.mkdir(exist_ok=True)
        webbrowser.open(CARPETA_INFORMES.as_uri())

    def pedir_credenciales(self, elegir=None):
        def probar(cid, secret, region, org="", proveedor="", navegador=""):
            g = genesys.Genesys(cid, secret, region)
            if secret:
                g.login()
                guardar_token(g)
            else:   # OAuth de usuario: entra con el navegador y prueba que el token sirva
                g.token, _ = LLAMADOR.token_usuario(forzar=True, cfg={"client_id": cid, "region": region, "org": org, "proveedor": proveedor, "navegador": navegador}, corte=self.corte)
                g._http("GET", f"{g.api}/api/v2/users/me")
        perfiles.VentanaClientes(self.root, CONFIG, probar, self.mostrar_cliente, self.cancelar, elegir)

    # ---- historial
    def cargar_historial(self):
        self.hist.delete(*self.hist.get_children())
        for h in leer_historial():
            self.hist.insert("", "end", iid=h["conv"], tags=("con_error",) if h.get("errores") else (),
                             values=(h.get("fecha", ""), self._nombre_cliente(h), h.get("tipo") or "—", h["conv"], h.get("recorrido", ""),
                                     h.get("teclas", "") or "—", h.get("errores", 0) or ""))

    def _seleccionado(self):
        sel = self.hist.selection()
        if not sel:
            messagebox.showinfo("Historial", "Elegí primero una conversación del historial.")
            return None
        return next((h for h in leer_historial() if h["conv"] == sel[0]), None)

    def h_abrir(self):
        h = self._seleccionado()
        if not h:
            return
        archivo = Path(h.get("informe", ""))
        if archivo.is_file():
            webbrowser.open(archivo.as_uri())
        elif messagebox.askyesno("Informe borrado", "Ese informe ya no está en la carpeta. ¿Lo vuelvo a generar?"):
            self.h_reanalizar()

    def h_reanalizar(self):
        h = self._seleccionado()
        if h:
            datos = perfiles.leer(CONFIG)
            if h.get("cliente") and h["cliente"] != datos.get("activo") and perfiles.por_id(datos, h["cliente"]):
                datos["activo"] = h["cliente"]
                perfiles.guardar(CONFIG, datos)
                self.mostrar_cliente()
                self.log(f"Cambié al cliente {perfiles.activo(datos)['nombre']} (con el que se analizó esta conversación)", "titulo")
            self.link.delete("1.0", "end")
            self.link.insert("1.0", h.get("link") or h["conv"])
            self.contar()
            self.iniciar()

    def h_copiar(self):
        h = self._seleccionado()
        if h:
            self.root.clipboard_clear()
            self.root.clipboard_append(h["conv"])
            self.estado.config(text="ConversationId copiado ✓")

    def h_quitar(self):
        h = self._seleccionado()
        if h:
            quitar_historial(h["conv"])
            self.cargar_historial()

    def log(self, texto, tipo=""):
        def escribir():
            self.consola.configure(state="normal")
            self.consola.insert("end", datetime.now().strftime("%H:%M:%S  "), "hora")
            self.consola.insert("end", texto + "\n", tipo)
            self.consola.see("end")
            self.consola.configure(state="disabled")
        self.root.after(0, escribir)

    def limpiar_log(self):
        self.consola.configure(state="normal")
        self.consola.delete("1.0", "end")
        self.consola.configure(state="disabled")

    def copiar_log(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.consola.get("1.0", "end"))
        self.estado.config(text="Consola copiada ✓")

    def contar(self):
        n = len(genesys.extraer_conversation_ids(self.link.get("1.0", "end")))
        self.detectadas.config(text="" if not n else ("1 conversación detectada" if n == 1 else f"{n} conversaciones detectadas"))

    def analizar_externo(self, conv):
        """«Analizar esta llamada» desde el panel de llamadas del informe."""
        def hacer():
            self.link.delete("1.0", "end")
            self.link.insert("1.0", conv)
            self.contar()
            self.iniciar()
        self.root.after(0, hacer)

    def iniciar(self):
        if self.boton.instate(["disabled"]):
            return
        lista = genesys.extraer_conversation_ids(self.link.get("1.0", "end"))
        if not lista:
            messagebox.showinfo("Falta el link", "Pegá el link de la interacción o el conversationId.\n"
                                "Podés pegar varios, uno por línea.")
            return
        cfg = leer_config()
        if not cfg.get("client_id"):
            self.pedir_credenciales()
            return
        self.boton.state(["disabled"])
        self.barra.pack(fill="x", pady=(0, 6), before=self.estado)
        self.barra.start(12)
        self.corte = threading.Event()
        threading.Thread(target=self._trabajar, args=(lista, cfg, self.corte), daemon=True).start()

    def cancelar(self):
        """Corta el análisis (o la prueba de conexión) en curso y deja todo listo para otro. Desde el hilo de la ventana."""
        self.corte.set()
        self.corte = threading.Event()
        if self.boton.instate(["disabled"]):
            self._terminar()
            self.estado.config(text="Análisis cancelado")
            self.log("Análisis cancelado.", "titulo")

    def _trabajar(self, lista, cfg, corte):
        def log(texto, tipo=""):      # todo lo que hace el análisis pasa por acá: es donde se corta
            if corte.is_set():
                raise genesys.Cancelado()
            self.log(texto, tipo)

        def al_final(hacer):          # si se canceló justo al terminar, no abre nada
            self.root.after(0, lambda: corte.is_set() or hacer())

        n, fallas, ultimo = len(lista), [], None
        if n > 1:
            self.log(f"Se van a analizar {n} conversaciones, una detrás de otra.", "titulo")
        for i, (conv, link) in enumerate(lista, 1):
            pre = f"[{i}/{n}] " if n > 1 else ""
            def aviso(t, pre=pre):
                log(pre + t, "titulo")
                self.root.after(0, lambda: corte.is_set() or self.estado.config(text=pre + t))
            try:
                log("─" * 60, "hora")
                archivo = analizar(link, cfg, aviso, log, corte)
                ultimo = archivo
                if n > 1:   # cada informe se abre apenas está listo
                    al_final(lambda a=archivo: (self.cargar_historial(), webbrowser.open(a.as_uri())))
            except genesys.Cancelado:
                return
            except genesys.ErrorGenesys as e:
                fallas.append((conv, str(e)))
                self.log(f"ERROR en {conv}: {e}", "err")
            except Exception:  # error inesperado: lo dejamos guardado para revisarlo
                CARPETA_INFORMES.mkdir(exist_ok=True)
                (CARPETA_INFORMES / "ultimo_error.txt").write_text(traceback.format_exc(), encoding="utf-8")
                self.log(traceback.format_exc(), "err")
                fallas.append((conv, "error inesperado (quedó en informes/ultimo_error.txt)"))
        if n == 1:
            if fallas:
                al_final(lambda: self._fallo(fallas[0][1]))
            else:
                al_final(lambda: self._listo(ultimo))
            return
        def fin():
            self._terminar()
            self.cargar_historial()
            ok = n - len(fallas)
            self.estado.config(text=f"Listo ✓  {ok} de {n} conversaciones analizadas")
            self.log(f"Terminado: {ok} de {n} conversaciones analizadas.", "ok" if not fallas else "err")
            if fallas:
                messagebox.showwarning("Algunas no se pudieron analizar",
                                       f"Se analizaron {ok} de {n}.\n\nNo se pudieron:\n" +
                                       "\n".join(f"• {c[:8]}…: {m.splitlines()[0]}" for c, m in fallas))
        al_final(fin)

    def _terminar(self):
        self.barra.stop()
        self.barra.pack_forget()
        self.boton.state(["!disabled"])

    def _listo(self, archivo):
        self._terminar()
        self.cargar_historial()
        self.estado.config(text=f"Listo ✓  {archivo.name}")
        webbrowser.open(archivo.as_uri())

    def _fallo(self, msg):
        self._terminar()
        self.log("ERROR: " + msg, "err")
        self.estado.config(text="")
        messagebox.showerror("No se pudo analizar", msg)


if __name__ == "__main__":
    if sys.platform == "win32":   # sin esto la barra de tareas muestra el ícono de Python
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Interaxa.AnalizadorConversaciones")
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    try:
        root.iconbitmap(default=str(CARPETA / "logo.ico"))   # default: también para la ventana de Clientes
    except tk.TclError:
        pass
    App(root)
    root.mainloop()
