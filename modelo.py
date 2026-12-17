"""
Convierte los datos de ejecución de Genesys en un modelo limpio de la llamada:
flujos, pasos (audios, teclas, consultas, transferencias...), variables, marcas,
datos del participante y problemas. Cada tecla se cuenta una sola vez y el
"NONE" de Genesys no se toma como error.
"""
import json, re, sys, pathlib
from datetime import datetime, timezone, timedelta

AR = timezone(timedelta(hours=-3))
GENERICOS = {"Call Task", "I", "Call Common Module", "Call Data Action", "Data Table Lookup", "Transfer to Flow",
             "Menu Single Digit", "Collect Input", "Play Audio", "Set Participant Data", "Get Participant Data"}
SIN_SALIDA = {"__SUCCESS__": "OK", "__FAILURE__": "Falló", "__FOUND__": "Encontrado", "__NOT_FOUND__": "No encontrado",
              "__DEFAULT__": "", "__YES__": "Sí", "__NO__": "No", "__LOOP__": "", "__TIMEOUT__": "Tiempo agotado"}


def ms(iso):
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000) if iso else None


def hora(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone().strftime("%H:%M:%S") if iso else ""


def val(v):
    if isinstance(v, dict) and v.get("valueIsTooLarge"):
        return "(dato muy grande, Genesys no lo guarda)"
    if isinstance(v, dict) and v.get("valueIsDeferred"):
        return "(se completa más tarde)"
    if isinstance(v, str):
        s = v.strip()
        if s.startswith("{") or s.startswith("["):
            try:
                return json.dumps(json.loads(s), ensure_ascii=False)
            except ValueError:
                pass
        return v
    return json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v


def audios(tp):
    """Lista legible de lo que sonó: prompts, textos TTS y números del sistema agrupados."""
    out, nums = [], []
    def volcar():
        if nums:
            out.append({"t": "sistema", "codigo": "PromptSystem", "texto": " ".join(nums)})
            nums.clear()
    for ai in (tp or {}).get("audioItems") or []:
        if "promptName" in ai:
            n = ai["promptName"]
            if n.startswith("PromptSystem."):
                nums.append(n.split(".", 1)[1].replace("num_", "").replace("_", " "))
                continue
            volcar()
            out.append({"t": "prompt", "codigo": n.replace("Prompt.", "")})
        elif "text" in ai:
            volcar()
            out.append({"t": "tts", "texto": ai["text"]})
    volcar()
    return out


def construir(registros, conversation_id):
    """registros: lista de {"instancia": ..., "datos": ...} en orden de ejecución."""
    flujos, pasos, variables, marcas, datos_part, problemas = [], [], [], [], [], []
    lectura = []   # bloques que no se pudieron interpretar
    llamada = {}
    pid = 0

    for fi, j in enumerate(registros):
        inst, fl = j["instancia"], j["datos"]["flow"]
        nombre = fl.get("flowName") or inst.get("flowName")
        if j.get("sin_datos"):
            lectura.append(f"{nombre}: sin datos de ejecución ({j['sin_datos']})")
        flujo = {
            "i": fi, "nombre": nombre, "tipo": fl.get("flowType") or inst.get("flowType") or "", "corto": re.sub(r"^UFC_AR_(INB_)?(MSV_)?", "", nombre),
            "version": fl.get("flowVersion"), "inicio": hora(fl.get("startDateTime")), "fin": hora(fl.get("endDateTime")),
            "ini_ms": ms(fl.get("startDateTime")), "fin_ms": ms(fl.get("endDateTime")),
            "nivel_log": (fl.get("executionInfo") or {}).get("logLevel"), "salida": "", "id": fl.get("executionId"),
            "instancia_id": inst.get("id") or fl.get("executionId"),
            "error": inst.get("flowErrorReason") if inst.get("flowErrorReason") not in (None, "", "NONE") else "",
            "aviso": inst.get("flowWarningReason") if inst.get("flowWarningReason") not in (None, "", "NONE") else "",
            "truncado": bool(fl.get("isTruncated")), "teclas": [], "n_pasos": 0, "n_acciones": 0,
        }
        flujos.append(flujo)
        menu_actual = []     # opciones de menú que sonaron antes del próximo input
        destino = {"v": ""}

        def nuevo(tipo, titulo, iso, ruta, **extra):
            nonlocal pid
            pid += 1
            p = {"id": pid, "f": fi, "tipo": tipo, "titulo": titulo, "hora": hora(iso), "ms": ms(iso),
                 "ruta": " / ".join(ruta), "detalle": [], "problema": False}
            p.update(extra)
            pasos.append(p)
            return p

        def var(nombre_v, valor, iso, origen, ruta):
            if nombre_v.startswith("Task.index") or nombre_v == "Call.LastCollectionMode":
                return
            variables.append({"f": fi, "nombre": nombre_v, "valor": val(valor), "hora": hora(iso), "ms": ms(iso),
                              "origen": origen, "ruta": " / ".join(ruta)})
            if re.search(r"target_?flow|next_flow|targetFlow", nombre_v, re.I) and isinstance(valor, str):
                destino["v"] = valor

        def recorrer(ex, ruta):
            for it in ex or []:
                if not isinstance(it, dict):
                    continue
                for t, b in it.items():
                    try:
                        if not isinstance(b, dict):
                            continue
                        flujo["n_acciones"] += 1
                        iso = b.get("dateTime")
                        nombre_acc = b.get("actionName") or ""
                        salida = b.get("outputPathName") or SIN_SALIDA.get(b.get("outputPathId") or "", "")
                        for ov in b.get("outputVariables") or []:
                            var(ov.get("variableName", ""), ov.get("value"), iso, nombre_acc or t, ruta)

                        if t == "startedFlow":
                            for v in b.get("variables") or []:
                                if v.get("value") not in (None, "", [], {}):
                                    var(v["variableName"], v["value"], iso, "Inicio del flujo", ruta)
                                    if v["variableName"] == "Call.Ani":
                                        llamada["ani"] = str(v["value"]).replace("tel:", "")
                                    if v["variableName"] == "Call.CalledAddressOriginal":
                                        llamada["numero_llamado"] = v["value"]
                            flujo["idioma"], flujo["voz"] = b.get("languageTag"), b.get("ttsVoiceId")

                        elif t == "endedFlow":
                            flujo["salida"] = b.get("flowExitReason") or ""
                            p = nuevo("fin", "Terminó el flujo", iso, ruta,
                                      texto={"TRANSFER": "Pasó la llamada a otro flujo", "DISCONNECT": "La llamada se cortó en este flujo"}.get(flujo["salida"], flujo["salida"]))
                            p["detalle"].append(["Motivo", flujo["salida"]])
                            if flujo["salida"] == "DISCONNECT":
                                p["problema"] = True

                        elif t == "actionCallTask":
                            sub = b.get("execution") or []
                            tarea = next(((x["startedTask"].get("taskName") or x["startedTask"].get("name") or "") for x in sub
                                      if isinstance(x, dict) and isinstance(x.get("startedTask"), dict)), "")
                            if tarea.startswith("Marcas_"):
                                if tarea == "Marcas_Agregar":
                                    # con registro "all" la marca viene en las entradas ("step=XXX");
                                    # si no, en la etiqueta de la acción
                                    codigos = []
                                    for ti in (b.get("inputData") or {}).get("taskInputs") or []:
                                        v = ti.get("value")
                                        for x in (v if isinstance(v, list) else [v]):
                                            if isinstance(x, str) and x.startswith("step="):
                                                codigos.append(x[5:])
                                    if not codigos and nombre_acc not in GENERICOS:
                                        codigos = [nombre_acc]
                                    for c in codigos:
                                        marcas.append({"f": fi, "codigo": c, "hora": hora(iso), "ms": ms(iso), "ruta": " / ".join(ruta)})
                                        nuevo("marca", c, iso, ruta, texto="Marca de recorrido")
                                continue
                            p = nuevo("tarea", tarea or nombre_acc, iso, ruta, texto=(nombre_acc if nombre_acc not in GENERICOS else ""), salida=salida)
                            p["detalle"] += [["Tarea", tarea], ["Etiqueta de la acción", nombre_acc], ["Salida", salida or "(sin salida)"], ["Tracking", b.get("trackingId")]]
                            recorrer(sub, ruta + [tarea or nombre_acc])

                        elif t == "actionCallCommonModule":
                            cm = (b.get("inputData") or {}).get("commonModule") or {}
                            ins = (b.get("inputData") or {}).get("inputs") or []
                            p = nuevo("modulo", cm.get("flowName", nombre_acc), iso, ruta, texto=nombre_acc)
                            p["detalle"] += [["Módulo", f"{cm.get('flowName')} v{cm.get('flowVersion')}"], ["Etiqueta", nombre_acc]]
                            p["detalle"] += [[i.get("inputName"), val(i.get("value"))] for i in ins]
                            recorrer(b.get("execution"), ruta + [cm.get("flowName", "Módulo")])

                        elif t in ("startedCommonModule", "startedTask", "startedMenu", "startedState"):
                            for v in b.get("variables") or []:
                                if v.get("value") not in (None, "", [], {}):
                                    var(v["variableName"], v["value"], iso, "Entrada del módulo", ruta)

                        elif t == "actionPlayAudio":
                            lista = audios((b.get("audio") or {}).get("toParticipant"))
                            if not lista:
                                continue
                            codigos = [a.get("codigo") for a in lista if a["t"] == "prompt"]
                            es_opcion = len(codigos) == 2 and re.match(r"P1402\d\d$", codigos[1] or "")
                            p = nuevo("audio", "Opción de menú" if es_opcion else "Audio", iso, ruta, audios=lista)
                            if es_opcion or (lista and lista[0]["t"] == "tts" and ruta and "DOMI" in ruta[-1]):
                                menu_actual.append(p)
                            p["detalle"] += [["Tracking", b.get("trackingId")], ["Se pudo interrumpir", "Sí" if any(True for _ in lista) else ""]]

                        elif t == "actionCollectInput":
                            turno = next((x["turn"] for x in b.get("execution") or [] if "turn" in x), {})
                            pidio = audios(turno.get("toParticipant"))
                            fp = turno.get("fromParticipant")
                            valor = ((fp or {}).get("audio") or {}).get("dtmf", {}).get("value", "") if fp else ""
                            valor = valor.replace(" ", "")
                            espera = ""
                            if fp and turno.get("toParticipant", {}).get("dateTime"):
                                espera = round((ms(fp["dateTime"]) - ms(turno["toParticipant"]["dateTime"])) / 1000)
                            destino_var = next((ov["variableName"] for ov in b.get("outputVariables") or [] if ov["variableName"] != "Call.LastCollectionMode"), "")
                            opciones = list(menu_actual)
                            menu_actual.clear()
                            eleg = None
                            if valor.isdigit() and len(valor) == 1 and opciones and 1 <= int(valor) <= len(opciones):
                                eleg = opciones[int(valor) - 1]
                            res = SIN_SALIDA.get(b.get("outputPathId") or "", "Sin resultado (cortó)")
                            p = nuevo("tecla" if valor else "sinrespuesta",
                                      ("El cliente marcó " + valor) if valor else "El cliente no marcó nada",
                                      (fp or {}).get("dateTime") or iso, ruta,
                                      valor=valor, pidio=pidio, espera=espera, resultado=res,
                                      opciones=[o["id"] for o in opciones], elegida=eleg["id"] if eleg else None)
                            p["detalle"] += [["Acción", nombre_acc], ["Guardado en", destino_var or "(nada)"], ["Resultado", res],
                                             ["Tardó en responder", f"{espera} s" if espera != "" else "no respondió"],
                                             ["Se le pidió a las", hora(turno.get("toParticipant", {}).get("dateTime"))],
                                             ["Tracking", b.get("trackingId")]]
                            cfg = b.get("inputData") or {}
                            if cfg:
                                p["detalle"] += [["Dígitos mín/máx", f"{cfg.get('min')} / {cfg.get('max')}"],
                                                 ["Espera sin marcar", cfg.get("noEntryTimeout", "").replace("P0D0H0M", "").replace("S0F", " s")]]
                            if valor:
                                flujo["teclas"].append(valor)
                            else:
                                p["problema"] = True
                                problemas.append({"f": fi, "paso": p["id"], "texto": f"Menú sin respuesta en {flujo['corto']} a las {p['hora']}"})

                        elif t == "actionCallData":
                            res = SIN_SALIDA.get(b.get("outputPathId") or "", b.get("outputPathId"))
                            nombre_da = ruta[-1] if ruta else nombre_acc
                            p = nuevo("datos", nombre_da, iso, ruta, resultado=res,
                                      texto="Consulta a sistema externo" + (" (falló)" if res == "Falló" else ""))
                            p["detalle"] += [["Resultado", res], ["Tracking", b.get("trackingId")]]
                            p["detalle"] += [[ov["variableName"], val(ov.get("value"))] for ov in b.get("outputVariables") or []]
                            if res == "Falló":
                                p["problema"] = True
                                problemas.append({"f": fi, "paso": p["id"], "texto": f"Falló la consulta {nombre_da} en {flujo['corto']}"})

                        elif t == "actionDataTableLookup":
                            res = SIN_SALIDA.get(b.get("outputPathId") or "", b.get("outputPathId"))
                            p = nuevo("tabla", nombre_acc, iso, ruta, resultado=res, texto="Búsqueda en tabla de datos")
                            p["detalle"] += [["Resultado", res]] + [[ov["variableName"], val(ov.get("value"))] for ov in b.get("outputVariables") or []]

                        elif t == "actionTransferToFlow":
                            tgt = ((b.get("inputData") or {}).get("targetFlow") or {}).get("flowName") or destino["v"]
                            p = nuevo("transfer", "Transferencia", iso, ruta, destino=tgt, texto=f"Hacia {tgt}" if tgt else "")
                            p["detalle"] += [["Destino", tgt or "(no informado)"], ["Tracking", b.get("trackingId")]]

                        elif t == "actionSetParticipantData" and b.get("inputData"):
                            attrs = (b["inputData"].get("attributes") or [])
                            for a in attrs:
                                datos_part.append({"f": fi, "nombre": a.get("inputName"), "valor": val(a.get("value")), "hora": hora(iso), "ms": ms(iso), "accion": "Guardó"})
                            p = nuevo("participante", "Guardó datos del participante", iso, ruta,
                                      texto=", ".join(f"{a.get('inputName')} = {val(a.get('value'))}" for a in attrs)[:160])
                            p["detalle"] += [[a.get("inputName"), val(a.get("value"))] for a in attrs]

                        elif t == "actionGetParticipantData":
                            for ov in b.get("outputVariables") or []:
                                datos_part.append({"f": fi, "nombre": ov.get("variableName"), "valor": val(ov.get("value")), "hora": hora(iso), "ms": ms(iso), "accion": "Leyó"})

                        elif t == "actionSetExternalTag":
                            v = next((val(ov.get("value")) for ov in b.get("outputVariables") or []), "")
                            llamada["external_tag"] = v
                            p = nuevo("tag", "External Tag", iso, ruta, texto=v)
                            p["detalle"].append(["Valor", v])

                        elif t in ("actionDecision", "actionSwitch"):
                            p = nuevo("decision", nombre_acc, iso, ruta, oculto=True, texto=salida, resultado=salida)
                            p["detalle"] += [["Salida", salida], ["Tracking", b.get("trackingId")]]

                        # cualquier otro bloque con pasos adentro (loops, menús, eventos, búsquedas...): se recorre igual
                        if t not in ("actionCallTask", "actionCallCommonModule", "actionCollectInput"):
                            for clave, sub in b.items():
                                if clave in ("execution", "executionItems", "branches", "paths") and isinstance(sub, list):
                                    recorrer(sub, ruta + ([nombre_acc] if nombre_acc and nombre_acc not in GENERICOS and t.startswith("action") else []))
                    except Exception as e:   # un bloque raro no frena el informe: se avisa y se sigue
                        lectura.append(f"{flujo['corto']}: no pude leer un bloque «{t}» ({e.__class__.__name__}: {e})")

        recorrer(fl.get("execution"), [])
        flujo["n_pasos"] = sum(1 for p in pasos if p["f"] == fi and not p.get("oculto"))

    # vincular flujos: a quién pasó cada uno
    for i, fl in enumerate(flujos):
        fl["siguiente"] = flujos[i + 1]["nombre"] if i + 1 < len(flujos) else ""
    teclas = [p for p in pasos if p["tipo"] == "tecla"]
    ultimo = flujos[-1]
    llamada.update({
        "conversation_id": conversation_id,
        "inicio": flujos[0]["inicio"], "fin": ultimo["fin"],
        "fecha": datetime.fromtimestamp(flujos[0]["ini_ms"] / 1000).strftime("%d/%m/%Y"),
        "duracion_s": round((ultimo["fin_ms"] - flujos[0]["ini_ms"]) / 1000),
        "n_teclas": len(teclas), "n_flujos": len(flujos), "n_problemas": len(problemas),
        "final": ("El cliente cortó en " + ultimo["corto"]) if ultimo["salida"] == "DISCONNECT" else ("Terminó: " + ultimo["salida"]),
    })
    # avisos sobre la calidad de los datos (para mostrar en "Notas técnicas")
    notas = [
        "Genesys marca 'NONE' en error y advertencia de cada flujo: significa que no hubo error (el informe anterior lo contaba como error).",
        "Cada tecla aparece en tres lugares del JSON (respuesta del cliente, variable y datos de entrada). Acá se cuenta una sola vez.",
        "Algunas variables grandes (jsonString, marks) no se guardan: Genesys las reemplaza por 'dato muy grande'.",
        "El texto de los audios no viene en estos datos: solo el código del prompt. El script puede pedirlo a la API.",
    ]
    if lectura:
        notas.append(f"Hubo {len(lectura)} bloques que el analizador no supo leer (el resto del informe está completo): "
                     + "; ".join(lectura[:10]))
    return {"lectura": lectura, "llamada": llamada, "flujos": flujos, "pasos": pasos, "variables": variables,
            "marcas": marcas, "participante": datos_part, "problemas": problemas, "notas": notas}
