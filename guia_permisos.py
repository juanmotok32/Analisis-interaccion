"""Ventana «Guía»: cómo crear el OAuth y qué permisos necesita el usuario, para inbound (llamadas) o mensajería."""
import tkinter as tk

COMUN = """1. OAuth (Admin > IT and Integrations > OAuth > Add Client)
   • Grant Type: Code Authorization / PKCE
   • Authorized redirect URI: http://localhost:8765/callback
   • Token Duration: 86400 (un día; con menos te pide entrar más seguido)
   • Scope: {scopes}
   • Guardá y copiá el Client ID (está en la URL de la pantalla del client).
     El Client Secret NO se usa: no lo copies ni lo pegues en ningún lado.

2. Tu usuario (People > tu usuario > Roles)
   Asignate un rol con estos permisos:
{permisos}
   • Divisions del rol: {divisiones}
     (si no te deja elegirlas, te falta tenerlas a vos: lo tiene que hacer un admin).

3. En el analizador (🔑 Clientes > + Agregar cliente)
   • Nombre: el del cliente (ej. {ejemplo})
   • Client ID: el del paso 1
   • Client Secret: VACÍO
   • Región: sae1.pure.cloud (o la del cliente)
   • Client ID para llamar: vacío
   • Probar conexión (entrás con tu usuario en el navegador) > Guardar > ✓ Usar este cliente
{extra}
Si algo da 403, la consola dice qué permiso falta: agregalo al rol."""

GUIAS = {
    "inbound": COMUN.format(
        scopes="conversations, users:readonly, analytics:readonly, architect:readonly,\n     recordings:readonly, authorization:readonly, organizations:readonly, notifications,\n     stations:readonly (si aparece)",
        permisos="""   • Architect > Flow > View
   • Architect > flowInstance > Search y View
   • Architect > flowInstanceExecutionData > View
   • Architect > User Prompt > View  y  System Prompt > View   (textos de los audios)
   • Analytics > Conversation Detail > View
   • Recording > Recording > View   (para escuchar la grabación)
   • Conversation > Communication > View
   • Conversation > Call > Add   (para «Repetir llamada»)""",
        divisiones="las de los flujos IVR y sus colas (o Select All)",
        ejemplo="Personal",
        extra="""
4. Para «Repetir llamada» y escuchar en el informe
   • Tu usuario tiene que tener un teléfono WebRTC (Calls > ⚙ > Phone = WebRTC phone).
   • La primera vez Edge pide el micrófono: aceptalo.
"""),
    "mensajeria": COMUN.format(
        scopes="conversations, users:readonly, analytics:readonly, architect:readonly,\n     recordings:readonly",
        permisos="""   • Architect > Flow > View
   • Architect > flowInstance > Search y View
   • Architect > flowInstanceExecutionData > View
   • Analytics > Conversation Detail > View   (datos de la conversación y del bot)
   • Recording > Recording > View   (la transcripción del chat sale de acá)
   • Conversation > Communication > View""",
        divisiones="las de los flujos de mensajes y las colas de WhatsApp (o Select All)",
        ejemplo="Hospital Británico",
        extra="""
4. Qué vas a ver: la conversación (cliente / bot / agente), el «Recorrido del bot»
   (datos IVR-REPORT que guarda el bot) y los flujos: el Inbound Message Flow (InWA…)
   y el bot. No hace falta teléfono ni micrófono.
"""),
}


def abrir(padre):
    v = tk.Toplevel(padre)
    v.title("Guía: crear el usuario y el OAuth")
    v.geometry("760x620")
    v.configure(bg="#f4f5f9")
    tk.Label(v, text="¿Para qué tipo de cliente?", font=("Segoe UI", 13, "bold"), bg="#f4f5f9", fg="#1e1b4b").pack(anchor="w", padx=20, pady=(16, 8))
    fila = tk.Frame(v, bg="#f4f5f9")
    fila.pack(anchor="w", padx=20)
    txt = tk.Text(v, wrap="word", font=("Consolas", 10), relief="flat", padx=14, pady=12, bg="#fff", fg="#1f2633")
    txt.pack(fill="both", expand=True, padx=20, pady=(10, 20))
    botones = {}

    def mostrar(clave):
        for k, b in botones.items():
            b.config(bg="#2e9d4a" if k == clave else "#e9ecf1", fg="#fff" if k == clave else "#1f2633")
        txt.config(state="normal")
        txt.delete("1.0", "end")
        txt.insert("1.0", GUIAS[clave])
        txt.config(state="disabled")

    for clave, texto in (("inbound", "📞  Inbound (llamadas)"), ("mensajeria", "💬  Mensajería (WhatsApp)")):
        botones[clave] = tk.Button(fila, text=texto, font=("Segoe UI", 10, "bold"), relief="flat", padx=16, pady=7,
                                   cursor="hand2", command=lambda c=clave: mostrar(c))
        botones[clave].pack(side="left", padx=(0, 10))
    for b in botones.values():
        b.config(bg="#e9ecf1", fg="#1f2633")
    txt.insert("1.0", "Elegí Inbound o Mensajería para ver cómo crear el OAuth y qué permisos necesita tu usuario.")
    txt.config(state="disabled")
    v.focus_set()
