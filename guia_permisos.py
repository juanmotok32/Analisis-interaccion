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
   • Probar conexión: en el navegador entrás con tu usuario y elegís la organización
     (si no aparece: «More login options») > Guardar > ✓ Usar este cliente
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
   • Conversation > Call > Add   (para llamar desde 📞 Llamadas)""",
        divisiones="las de los flujos IVR y sus colas (o Select All)",
        ejemplo="Personal",
        extra="""
4. Para llamar desde el informe (botón 📞 Llamadas > Llamar)
   • El analizador tiene que estar abierto.
   • Tu usuario tiene que tener un teléfono WebRTC (Calls > ⚙ > Phone = WebRTC phone).
   • La primera vez Edge pide el micrófono: aceptalo. Cerrá las pestañas de Genesys
     mientras llamás, así la llamada se escucha en el informe.
   • «Llamar desde (ANI)» es opcional: vacío sale con el número de Genesys.
"""),
    "mensajeria": COMUN.format(
        scopes="conversations, users:readonly, analytics:readonly, architect:readonly,\n     recordings:readonly",
        permisos="""   • Architect > Flow > View
   • Architect > flowInstance > Search y View
   • Architect > flowInstanceExecutionData > View
   • Analytics > Conversation Detail > View   (datos de la conversación y del bot)
   • Recording > Recording > View   (la transcripción, si la organización graba los chats)
   • Conversation > Message > View   (si no se graban: la charla sale de los mensajes)
   • Conversation > Communication > View""",
        divisiones="las de los flujos de mensajes y las colas de WhatsApp (o Select All)",
        ejemplo="Hospital Británico",
        extra="""
4. Qué vas a ver: la conversación (cliente / bot / agente), el «Recorrido del bot»
   (si el bot guarda datos IVR-REPORT) y los flujos. En «Este flujo», la charla y las
   opciones del bot de cada etapa. No hace falta teléfono ni micrófono.
"""),
}

GUIAS["ambos"] = COMUN.format(
    scopes="conversations, users:readonly, analytics:readonly, architect:readonly,\n     recordings:readonly, authorization:readonly, organizations:readonly, notifications,\n     stations:readonly (si aparece)",
    permisos="""   • Architect > Flow > View
   • Architect > flowInstance > Search y View
   • Architect > flowInstanceExecutionData > View
   • Architect > User Prompt > View  y  System Prompt > View   (textos de los audios)
   • Analytics > Conversation Detail > View
   • Recording > Recording > View   (grabación de llamadas y transcripción de chats)
   • Conversation > Message > View   (chats que no se graban)
   • Conversation > Communication > View
   • Conversation > Call > Add   (para llamar desde 📞 Llamadas)""",
    divisiones="las de los flujos IVR, los de mensajes y todas sus colas (o Select All)",
    ejemplo="Personal",
    extra="""
4. Para llamar desde el informe (llamadas): analizador abierto, teléfono WebRTC en tu
   usuario y aceptar el micrófono la primera vez. Para WhatsApp no hace falta nada más.
   Un solo OAuth y un solo cliente en el analizador sirven para los dos tipos.
""")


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

    for clave, texto in (("inbound", "📞  Inbound (llamadas)"), ("mensajeria", "💬  Mensajería (WhatsApp)"), ("ambos", "📞💬  Las dos")):
        botones[clave] = tk.Button(fila, text=texto, font=("Segoe UI", 10, "bold"), relief="flat", padx=16, pady=7,
                                   cursor="hand2", command=lambda c=clave: mostrar(c))
        botones[clave].pack(side="left", padx=(0, 10))
    for b in botones.values():
        b.config(bg="#e9ecf1", fg="#1f2633")
    txt.insert("1.0", "Elegí Inbound, Mensajería o Las dos para ver cómo crear el OAuth y qué permisos necesita tu usuario.")
    txt.config(state="disabled")
    v.focus_set()
