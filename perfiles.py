"""
Perfiles de credenciales: un Client ID / Secret / región por cliente (Claro, Telecentro...).
Se guardan solo en esta compu, en %APPDATA%\\AnalizadorBugs\\config.json.
"""
import json
import threading
import time
import uuid
from datetime import datetime

import tkinter as tk
from tkinter import ttk, messagebox

import genesys

NAVEGADORES = ["Chrome", "Edge", "Firefox", "Predeterminado de Windows"]
REGION_DEFECTO = "sae1.pure.cloud"
FONDO = "#f4f5f9"
VIOLETA = "#3b2470"


# ------------------------------------------------------------------ datos
def leer(ruta):
    """{"perfiles": [...], "activo": id}. Convierte solo el formato viejo (un único cliente)."""
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        datos = {}
    if "perfiles" not in datos:
        viejo = datos if datos.get("client_id") else None
        datos = {"perfiles": [], "activo": None}
        if viejo:
            p = nuevo_perfil("Claro", viejo.get("client_id", ""), viejo.get("client_secret", ""), viejo.get("region"))
            datos["perfiles"].append(p)
            datos["activo"] = p["id"]
            guardar(ruta, datos)
    return datos


def guardar(ruta, datos):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")


def nuevo_perfil(nombre="", client_id="", secret="", region=None):
    return {"id": uuid.uuid4().hex[:12], "nombre": nombre, "client_id": client_id,
            "client_secret": secret, "region": region or REGION_DEFECTO, "probado": None, "ok": None}


def activo(datos):
    return next((p for p in datos["perfiles"] if p["id"] == datos.get("activo")), None)


def por_id(datos, pid):
    return next((p for p in datos["perfiles"] if p["id"] == pid), None)


# ---------------------------------------------------------------- ventana
class VentanaClientes:
    """Lista de clientes a la izquierda; datos del elegido a la derecha."""

    def __init__(self, root, ruta, probar, al_cambiar, cancelar, elegir=None):
        self.ruta, self.probar, self.al_cambiar, self.cancelar = ruta, probar, al_cambiar, cancelar
        self.datos = leer(ruta)
        self.sel = None          # id del perfil que se está viendo (None = uno nuevo sin guardar)
        self.nuevo = None        # perfil nuevo todavía no guardado

        v = self.v = tk.Toplevel(root)
        v.title("Clientes de Genesys")
        v.configure(bg=FONDO)
        v.transient(root)
        v.grab_set()
        v.minsize(680, 380)
        v.columnconfigure(1, weight=1)
        v.rowconfigure(0, weight=1)

        est = ttk.Style(v)
        est.configure("Usar.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 6))
        est.configure("Lista.TButton", padding=(8, 5))

        # ---- izquierda: lista
        izq = tk.Frame(v, bg="#ffffff", bd=0, highlightthickness=1, highlightbackground="#dde0e8")
        izq.grid(row=0, column=0, sticky="nsw", padx=(16, 0), pady=16)
        tk.Label(izq, text="Clientes", font=("Segoe UI", 10, "bold"), bg="#ffffff", fg="#1e1b4b"
                 ).pack(anchor="w", padx=12, pady=(10, 4))
        self.lista = tk.Listbox(izq, width=22, height=12, font=("Segoe UI", 11), bd=0, highlightthickness=0,
                                activestyle="none", selectbackground="#e7e1f5", selectforeground="#1e1b4b")
        self.lista.pack(fill="both", expand=True, padx=6)
        self.lista.bind("<<ListboxSelect>>", self._al_elegir)
        ttk.Button(izq, text="+  Agregar cliente", style="Lista.TButton", command=self.agregar
                   ).pack(fill="x", padx=8, pady=8)

        # ---- derecha: formulario
        der = tk.Frame(v, bg=FONDO)
        der.grid(row=0, column=1, sticky="nsew", padx=18, pady=16)
        der.columnconfigure(1, weight=1)
        self.titulo = tk.Label(der, text="", font=("Segoe UI", 14, "bold"), bg=FONDO, fg="#1e1b4b")
        self.titulo.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
        self.campos = {}
        PRINCIPALES = (("nombre", "Nombre *"), ("client_id", "Client ID *"), ("region", "Región *"),
                       ("org", "Organización * (nombre corto en Genesys)"), ("navegador", "Navegador para entrar"))
        AVANZADOS = (("client_secret", "Client Secret (solo OAuth Client Credentials)"),
                     ("client_id_llamar", "Client ID para llamar (solo si usás 2 OAuth)"),
                     ("proveedor", "SSO de Genesys (vacío si entrás con mail y clave)"))
        self.filas_avanzadas = []
        for i, (clave, etiqueta) in enumerate(PRINCIPALES + AVANZADOS, 1):
            fila = i + (1 if i > len(PRINCIPALES) else 0)      # deja lugar para el botón «Avanzado»
            lab = tk.Label(der, text=etiqueta, bg=FONDO, font=("Segoe UI", 10))
            lab.grid(row=fila, column=0, sticky="w", pady=5)
            e = (ttk.Combobox(der, font=("Segoe UI", 10), values=NAVEGADORES, state="readonly") if clave == "navegador"
                 else ttk.Entry(der, font=("Segoe UI", 10), show="•" if clave == "client_secret" else ""))
            e.grid(row=fila, column=1, sticky="ew", pady=5, padx=(10, 0))
            self.campos[clave] = e
            if i > len(PRINCIPALES):
                self.filas_avanzadas += [lab, e]
        self.ojo = ttk.Button(der, text="👁", width=3, command=self._ver_secret)
        self.ojo.grid(row=len(PRINCIPALES) + 2, column=2, padx=(6, 0))
        self.filas_avanzadas.append(self.ojo)
        self.bot_avanzado = tk.Button(der, text="▸ Avanzado", bg=FONDO, fg="#3b3f8f", relief="flat", bd=0, cursor="hand2",
                                      font=("Segoe UI", 9, "bold"), activebackground=FONDO, command=self._alternar_avanzado)
        self.bot_avanzado.grid(row=len(PRINCIPALES) + 1, column=0, sticky="w", pady=(8, 2))
        for w in self.filas_avanzadas:
            w.grid_remove()
        self.estado = tk.Label(der, text="", bg=FONDO, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=420)
        self.estado.grid(row=20, column=0, columnspan=3, sticky="ew", pady=(10, 0))
        tk.Label(der, text="* Obligatorio. Se guardan solo en esta compu. En «Avanzado» casi nunca hay que tocar nada.", bg=FONDO, fg="#8a8fa0",
                 font=("Segoe UI", 8)).grid(row=21, column=0, columnspan=3, sticky="w", pady=(2, 0))

        bot = tk.Frame(der, bg=FONDO)
        bot.grid(row=22, column=0, columnspan=3, sticky="e", pady=(18, 0))
        ttk.Button(bot, text="Borrar", command=self.borrar).pack(side="left")
        self.b_probar = ttk.Button(bot, text="Probar conexión", command=self.probar_conexion)
        self.b_probar.pack(side="left", padx=(8, 0))
        ttk.Button(bot, text="Guardar", command=self.guardar).pack(side="left", padx=(8, 0))
        ttk.Button(bot, text="✓  Usar este cliente", style="Usar.TButton", command=self.usar).pack(side="left", padx=(8, 0))

        v.bind("<Escape>", lambda e: self.cerrar())
        v.protocol("WM_DELETE_WINDOW", self.cerrar)

        self._refrescar_lista()
        if not self.datos["perfiles"]:
            self.agregar()
        else:
            self._mostrar((elegir and por_id(self.datos, elegir)) or activo(self.datos) or self.datos["perfiles"][0])

    # ---- helpers
    def _alternar_avanzado(self, ver=None):
        ver = not self.filas_avanzadas[0].winfo_ismapped() if ver is None else ver
        for w in self.filas_avanzadas:
            w.grid() if ver else w.grid_remove()
        self.bot_avanzado.config(text=("▾" if ver else "▸") + " Avanzado")

    def _form(self):
        return {k: e.get().strip() for k, e in self.campos.items()}

    def _actual(self):
        return self.nuevo if self.sel is None else por_id(self.datos, self.sel)

    def _sucio(self):
        p = self._actual()
        if not p:
            return False
        f = self._form()
        if self.sel is None:
            return any(f[k] for k in ("nombre", "client_id", "client_secret"))
        return any(f[k] != (p.get(k) or (NAVEGADORES[0] if k == "navegador" else "")) for k in f)

    def _refrescar_lista(self):
        self.lista.delete(0, "end")
        self.ids = []
        for p in self.datos["perfiles"]:
            marca = "✓ " if p["id"] == self.datos.get("activo") else "   "
            self.lista.insert("end", marca + (p["nombre"] or "(sin nombre)"))
            self.ids.append(p["id"])
        if self.nuevo is not None:
            self.lista.insert("end", "   " + (self.nuevo["nombre"] or "Nuevo cliente"))
            self.ids.append(None)
        if self.sel in self.ids:
            i = self.ids.index(self.sel)
            self.lista.selection_clear(0, "end")
            self.lista.selection_set(i)
            self.lista.see(i)

    def _mostrar(self, p):
        self.sel = None if p is self.nuevo else p["id"]
        self._alternar_avanzado(any(p.get(k) for k in ("client_secret", "client_id_llamar", "proveedor")))
        for k, e in self.campos.items():
            if isinstance(e, ttk.Combobox):
                e.set(p.get(k) or NAVEGADORES[0])
                continue
            e.delete(0, "end")
            e.insert(0, p.get(k) or (REGION_DEFECTO if k == "region" else ""))
        self.campos["client_secret"].config(show="•")
        en_uso = p.get("id") == self.datos.get("activo") and self.sel is not None
        self.titulo.config(text=(p["nombre"] or "Nuevo cliente") + ("   · en uso" if en_uso else ""))
        self._pintar_estado(p)
        self._refrescar_lista()

    def _pintar_estado(self, p):
        if p.get("probado"):
            cuando = datetime.fromtimestamp(p["probado"]).strftime("%d/%m %H:%M")
            if p.get("ok"):
                self.estado.config(text=f"✓ Probado el {cuando}: conexión OK", fg="#15803d")
            else:
                self.estado.config(text=f"✗ Probado el {cuando}: no conectó", fg="#b42318")
        else:
            self.estado.config(text="Sin probar todavía", fg="#6b7085")

    def _ver_secret(self):
        e = self.campos["client_secret"]
        e.config(show="" if e.cget("show") else "•")

    def _al_elegir(self, _e=None):
        sel = self.lista.curselection()
        if not sel:
            return
        pid = self.ids[sel[0]]
        if pid == self.sel and (pid is not None or self.nuevo is not None):
            return
        if self._sucio():
            r = messagebox.askyesnocancel("Cambios sin guardar", "¿Guardás los cambios de este cliente?", parent=self.v)
            if r is None:
                self._refrescar_lista()
                return
            if r and not self.guardar():
                self._refrescar_lista()
                return
            if not r and self.sel is None:
                self.nuevo = None
        self._mostrar(self.nuevo if pid is None else por_id(self.datos, pid))

    # ---- acciones
    def agregar(self):
        if self.nuevo is None:
            self.nuevo = nuevo_perfil()
        self._mostrar(self.nuevo)
        self.campos["nombre"].focus_set()

    def guardar(self):
        f = self._form()
        if not f["nombre"]:
            messagebox.showwarning("Falta el nombre", "Poné un nombre para el cliente, por ejemplo «Claro».", parent=self.v)
            return False
        if any(p["nombre"].lower() == f["nombre"].lower() and p["id"] != self.sel for p in self.datos["perfiles"]):
            messagebox.showwarning("Nombre repetido", f"Ya hay un cliente llamado «{f['nombre']}».", parent=self.v)
            return False
        faltan = [n for k, n in (("nombre", "Nombre"), ("client_id", "Client ID"), ("region", "Región")) if not f[k]]
        if faltan:
            messagebox.showwarning("Faltan datos", "Completá: " + ", ".join(faltan) + ".", parent=self.v)
            return False
        if not f["client_secret"] and not f.get("org"):   # sin organización, Genesys abre la última que usó el navegador
            messagebox.showwarning("Faltan datos", "Completá la Organización: el nombre corto que aparece al final de la "
                                   "dirección cuando entrás a esa organización en Genesys (…/org/ike-argentina).", parent=self.v)
            return False
        f["region"] = f["region"] or REGION_DEFECTO
        if self.sel is None:
            p = {**self.nuevo, **f}
            self.datos["perfiles"].append(p)
            self.nuevo = None
            if not self.datos.get("activo"):
                self.datos["activo"] = p["id"]
        else:
            p = por_id(self.datos, self.sel)
            if (p["client_id"], p["client_secret"], p["region"]) != (f["client_id"], f["client_secret"], f["region"]):
                p["probado"] = p["ok"] = None          # cambiaron los datos: la prueba anterior ya no vale
            p.update(f)
        guardar(self.ruta, self.datos)
        self._mostrar(p)
        self.al_cambiar()
        return True

    def borrar(self):
        p = self._actual()
        if self.sel is None:
            self.nuevo = None
        elif messagebox.askyesno("Borrar cliente", f"¿Borro el cliente «{p['nombre']}» de esta compu?", parent=self.v):
            self.datos["perfiles"] = [x for x in self.datos["perfiles"] if x["id"] != p["id"]]
            if self.datos.get("activo") == p["id"]:
                self.datos["activo"] = self.datos["perfiles"][0]["id"] if self.datos["perfiles"] else None
            guardar(self.ruta, self.datos)
            self.al_cambiar()
        else:
            return
        if self.datos["perfiles"]:
            self._mostrar(activo(self.datos) or self.datos["perfiles"][0])
        else:
            self.agregar()

    def probar_conexion(self):
        f = self._form()
        faltan = [n for k, n in (("nombre", "Nombre"), ("client_id", "Client ID"), ("region", "Región")) if not f[k]]
        if faltan:
            messagebox.showwarning("Faltan datos", "Completá: " + ", ".join(faltan) + ".", parent=self.v)
            return
        if not f["client_secret"] and not f.get("org"):   # sin organización, Genesys abre la última que usó el navegador
            messagebox.showwarning("Faltan datos", "Completá la Organización: el nombre corto que aparece al final de la "
                                   "dirección cuando entrás a esa organización en Genesys (…/org/ike-argentina).", parent=self.v)
            return
        self.cancelar()
        self.b_probar.state(["disabled"])
        self.estado.config(text="Probando la conexión con Genesys…", fg="#4338ca")
        pid = self.sel

        def trabajo():
            try:
                self.probar(f["client_id"], f["client_secret"], f["region"] or REGION_DEFECTO, org=f.get("org", ""), proveedor=f.get("proveedor", ""), navegador=f.get("navegador", ""))
                ok, msg = True, ""
            except genesys.Cancelado:   # tocó «Usar este cliente» sin esperar la prueba: la ventana ya se cerró
                return
            except Exception as e:  # cualquier falla se muestra, no rompe la ventana
                ok, msg = False, str(e).splitlines()[0]
            self.v.after(0, lambda: fin(ok, msg))

        def fin(ok, msg):
            self.b_probar.state(["!disabled"])
            p = por_id(self.datos, pid) if pid else None
            sin_cambios = p and not self._sucio()
            if sin_cambios:
                p["probado"], p["ok"] = time.time(), ok
                guardar(self.ruta, self.datos)
            if ok:
                self.estado.config(text="✓ Conexión OK" + ("" if sin_cambios else " (acordate de Guardar)"), fg="#15803d")
            else:
                self.estado.config(text="✗ No conectó: " + msg, fg="#b42318")

        threading.Thread(target=trabajo, daemon=True).start()

    def usar(self):
        if (self.sel is None or self._sucio()) and not self.guardar():
            return
        self.cancelar()
        self.datos["activo"] = self.sel
        guardar(self.ruta, self.datos)
        self.al_cambiar()
        self.v.destroy()

    def cerrar(self):
        if self._sucio():
            r = messagebox.askyesnocancel("Cambios sin guardar", "¿Guardás los cambios antes de cerrar?", parent=self.v)
            if r is None or (r and not self.guardar()):
                return
        self.v.destroy()
