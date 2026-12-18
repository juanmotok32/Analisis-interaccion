"""Genera el informe HTML (diseño «Línea de vida») a partir del modelo de la llamada."""
import json
from pathlib import Path


def _js(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def _lib(nombre):
    """pdf.js va embebido en el informe para leer los Visio sin conexión."""
    ruta = Path(__file__).resolve().parent / "lib" / nombre
    try:
        return ruta.read_text(encoding="utf-8").replace("</script", "<\\/script")
    except OSError:
        return ""


def generar(modelo, textos_prompts, link_original, region, visios=None, extras=None):
    """modelo: salida de modelo.construir(); textos_prompts: {"P9062": "texto del audio", ...};
    visios: [{"archivo": "UFC_AR_INB_MSV_HOGAR.pdf", "b64": "..."}] para que se carguen solos."""
    conv = modelo["llamada"]["conversation_id"]
    extras = dict(extras or {})
    if extras.get("grabacion"):
        extras["grabacion"] = dict(extras["grabacion"])
    audio64 = (extras.get("grabacion") or {}).pop("b64", "") if extras.get("grabacion") else ""
    link = link_original if str(link_original).startswith("http") else \
        f"https://apps.{region}/directory/#/analytics/interactions/{conv}/admin"
    return (PLANTILLA.replace("__TITULO__", conv[:8])
            .replace("__TEXTOS__", _js(textos_prompts or {}))
            .replace("__LINK__", _js(link))
            .replace("__REGION__", _js(region))
            .replace("__VISIOS_JSON__", _js(visios or []))
            .replace("__AUDIO64__", audio64)
            .replace("__EXTRAS__", _js(extras))
            .replace("__DATA__", _js(modelo))
            .replace("__PDFJS__", _lib("pdf.min.js"))
            .replace("__PDFWORKER__", _lib("pdf.worker.min.js")))


PLANTILLA = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="/favicon.ico?v=2"><title>Recorrido __TITULO__</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Nunito+Sans:opsz,wght@6..12,400;6..12,600;6..12,700&family=Source+Sans+3:wght@400;600;700&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box}
html,body{margin:0}
body{background:#f2f3f5;color:#1d2125;font-family:"Source Sans 3",system-ui,sans-serif}
button{font:inherit;color:inherit;cursor:pointer}
mark{background:#ffe27a;color:inherit;border-radius:2px;padding:0 1px}
:focus-visible{outline:3px solid #2f6fd6;outline-offset:2px}
.flash{animation:flash 1.6s ease-out}
@keyframes flash{0%,40%{box-shadow:0 0 0 4px #ffd54a}100%{box-shadow:0 0 0 0 transparent}}
@media (prefers-reduced-motion:reduce){.flash{animation:none;outline:3px solid #ffd54a}}

/* ---------- barra superior (común) ---------- */
.barra{position:sticky;top:0;z-index:20;background:#fff;border-bottom:1px solid #dfe2e6;padding:10px 20px;display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center}
.barra .nom{font-weight:700;font-size:15px;margin-right:4px}
.barra .nom small{display:block;font-weight:400;color:#6a7178;font-size:12px}
.buscar{position:relative;flex:1;min-width:260px;max-width:520px}
.buscar input{width:100%;height:38px;border:1px solid #cfd4da;border-radius:9px;padding:0 12px 0 36px;font:inherit;font-size:15px;background:#fbfcfd}
.buscar svg{position:absolute;left:11px;top:11px;width:16px;height:16px;color:#7b838b}
.resultados{position:absolute;top:44px;left:0;right:0;background:#fff;border:1px solid #cfd4da;border-radius:10px;max-height:60vh;overflow:auto;box-shadow:0 12px 28px rgba(20,30,40,.14);display:none}
.resultados.ver{display:block}
.resultados .cab{padding:8px 12px;font-size:13px;color:#6a7178;border-bottom:1px solid #eceef1}
.resultados button{display:block;width:100%;text-align:left;border:0;background:#fff;padding:8px 12px;border-bottom:1px solid #f1f2f4;font-size:14px}
.resultados button:hover,.resultados button:focus{background:#f3f6fb}
.resultados .que{color:#6a7178;font-size:12px;display:block}
.esta{margin-left:auto;border:0;background:#1f3a5f;color:#fff;font-weight:600;padding:9px 18px;border-radius:9px}
.esta:hover{background:#163050}
body.con-tel{padding-right:400px}
#tel-panel{display:none;position:fixed;top:0;right:0;bottom:0;width:400px;background:#fff;border-left:1px solid #d9dde6;box-shadow:-8px 0 24px rgba(20,24,40,.08);z-index:45;flex-direction:column;font-size:14px}
body.con-tel #tel-panel{display:flex}
#tel-panel header{display:flex;align-items:center;justify-content:space-between;padding:14px 18px;border-bottom:1px solid #e6e8ee;font-size:16px}
#tel-panel header button{border:0;background:none;font-size:24px;line-height:1;cursor:pointer;color:#5b6070}
.tel-cuerpo{padding:16px 18px;overflow:auto;display:flex;flex-direction:column;gap:12px}.tel-cuerpo>*{flex-shrink:0}
.tel-lab{display:flex;flex-direction:column;gap:4px;font-size:12px;color:#5b6070}
.tel-num,.tel-ani{font:inherit;font-size:16px;padding:8px 10px;border:1px solid #cfd4da;border-radius:8px}
.tel-estado{display:flex;align-items:center;gap:8px;font-weight:700}
.tel-estado i{width:10px;height:10px;border-radius:50%;background:#9aa1ad}
.tel-estado.f-en_curso i{background:#2e9d4a}.tel-estado.f-llamando i,.tel-estado.f-login i{background:#e0a100}.tel-estado.f-error i{background:#c62828}
.tel-msg{margin:0;color:#3d4250}.tel-msg.err{color:#b3261e}
.tel-b{font:inherit;font-size:15px;padding:10px 14px;border-radius:10px;border:1px solid #cfd4da;background:#fff;cursor:pointer}
.tel-b.verde{background:#b5e61d;border-color:#3aa63a;font-weight:700}.tel-b.rojo{background:#c62828;border-color:#c62828;color:#fff;font-weight:700}
.tel-b.prox{background:#1f2633;color:#fff;border-color:#1f2633;display:flex;flex-direction:column;align-items:center;gap:2px}
.tel-dos{display:grid;grid-template-columns:2fr 1fr;gap:8px}.tel-b.pausa{font-weight:700}.tel-b.pausa.frenado{background:#fff3cd;border-color:#e0a800}
.tel-b.prox b{font-size:20px}.tel-b.prox small{opacity:.7;font-size:12px}
.tel-b:disabled{opacity:.45;cursor:default}
.tel-b.cargando{opacity:.8}.spin{display:inline-block;width:14px;height:14px;margin-right:8px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;vertical-align:-2px;animation:gira .8s linear infinite}@keyframes gira{to{transform:rotate(360deg)}}
.tel-sw{display:flex;gap:8px;align-items:center;font-size:13px}
.tel-lista{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:4px;max-height:220px;overflow:auto}
.tel-lista li{display:grid;grid-template-columns:auto 1fr auto auto;gap:8px;align-items:baseline;padding:6px 8px;border-radius:8px;background:#f4f6fa}
.tel-lista li.prox{background:#e8eefc;outline:2px solid #3b5bdb}.tel-lista li.enviada{opacity:.55}
.tel-lista .d{font-weight:700;min-width:22px}.tel-lista .q{font-size:12px;color:#5b6070;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.tel-lista .s{font-size:12px;color:#8a8fa0}.tel-lista .ed{border:0;background:none;color:#2e9e2e;font-size:16px;cursor:pointer;padding:0 2px}
.tel-lista li.editando{display:flex;gap:6px;align-items:center;background:#fff;outline:2px solid #2e9e2e}
.tel-lista .ed-d,.tel-lista .ed-t{font:inherit;font-size:14px;padding:5px 7px;border:1px solid #cfd4da;border-radius:6px;min-width:0}.tel-lista .ed-d{flex:2}.tel-lista .ed-t{flex:1;max-width:70px}
.tel-lista .ed.bo{color:#b3261e}.tel-b.agregar{padding:7px 12px;font-size:14px}
.tel-pad{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.tel-pad button{font:inherit;font-size:20px;padding:10px 0;border-radius:50px;border:1px solid #cfd4da;background:#f7f8fa;cursor:pointer}
.tel-pad button:disabled{opacity:.4;cursor:default}
.tel-audio{margin:0;font-size:13px;padding:8px 10px;border-radius:8px;background:#f4f6fa;display:flex;flex-direction:column;gap:2px}.tel-audio small{color:#5b6070;font-size:12px}.tel-audio.a-en_llamada{background:#e6f6ea}.tel-audio.a-error{background:#fdecea;color:#b3261e}
.chat.etapa{max-height:420px;overflow:auto;display:flex;flex-direction:column;gap:6px}
.tel-nota{margin:0;font-size:12px;color:#8a8fa0}
.tel-log{margin:0;font-size:11px;background:#11131c;color:#d1d5db;padding:8px;border-radius:8px;white-space:pre-wrap;max-height:140px;overflow:auto}
.acciones button[aria-pressed=true]{background:#1f2633;color:#fff;border-color:#1f2633}
body.guia-on #raiz,body.guia-on #audio,body.guia-on .barra .buscar,body.guia-on .acciones,body.guia-on #tel-panel{cursor:help}
.guia-foco:not(#tel-panel){position:relative;z-index:30}.guia-foco{outline:3px solid #6d28d9;outline-offset:3px;border-radius:10px;box-shadow:0 0 0 9999px rgba(17,19,28,.28)}
#guia-caja{position:fixed;z-index:60;width:min(420px,calc(100vw - 24px));background:#fff;border:1px solid #d9dde6;border-radius:12px;box-shadow:0 14px 40px rgba(20,24,40,.25);padding:14px 16px;font-size:14px;line-height:1.5}
#guia-caja small{color:#6b7085}#guia-caja h4{margin:2px 0 6px;font-size:16px}#guia-caja p{margin:0 0 12px}
#guia-caja code{font-size:12px;background:#f1f3f7;padding:1px 4px;border-radius:4px}
.guia-nav{display:flex;gap:8px}.guia-nav button{font:inherit;padding:6px 12px;border-radius:8px;border:1px solid #cfd4da;background:#fff;cursor:pointer}
.guia-nav button.principal{background:#1f2633;color:#fff;border-color:#1f2633}.guia-nav button:disabled{opacity:.4;cursor:default}
#guia-bar{display:none;position:fixed;z-index:61;left:50%;bottom:18px;transform:translateX(-50%);background:#1f2633;color:#fff;border-radius:12px;padding:8px 10px 8px 16px;align-items:center;gap:10px;font-size:14px;box-shadow:0 8px 24px rgba(0,0,0,.25)}
body.guia-on #guia-bar{display:flex}
#guia-bar button{font:inherit;font-size:13px;padding:6px 12px;border-radius:8px;border:0;background:#fff;color:#1f2633;cursor:pointer}
.aviso{position:fixed;bottom:22px;left:50%;transform:translateX(-50%);background:#1d2125;color:#fff;padding:11px 18px;border-radius:10px;font-size:14px;opacity:0;transition:opacity .25s;pointer-events:none;z-index:50}
.aviso.ver{opacity:1}

/* piezas compartidas */
.pr{display:inline-block;background:#e6ecf5;color:#28456b;border-radius:5px;padding:0 6px;font-size:.86em;font-variant-numeric:tabular-nums;white-space:nowrap}
.tts{color:#3a4a3f;font-style:italic}
.sys{color:#5b6670}
.det{width:100%;border-collapse:collapse;font-size:14px;margin:6px 0 2px}
.det td{padding:5px 8px;border-top:1px solid rgba(0,0,0,.07);vertical-align:top;word-break:break-word}
.det td:first-child{color:#5e666e;width:34%;overflow-wrap:anywhere}
.d3 .it .det td{display:block;width:auto;border-top:0;padding:1px 0}
.d3 .it .det tr{display:block;border-top:1px solid rgba(0,0,0,.07);padding:5px 0}
.d3 .it .det td:first-child{font-size:12.5px}
.tabla{width:100%;border-collapse:collapse;font-size:14px}
.tabla th{text-align:left;font-weight:600;padding:8px 10px;border-bottom:2px solid rgba(0,0,0,.12);position:sticky;top:58px;background:inherit}
.tabla td:first-child{white-space:nowrap}
.tabla td{padding:7px 10px;border-bottom:1px solid rgba(0,0,0,.07);vertical-align:top;word-break:break-word}
.tabla td.v{max-width:520px}
.tabla tr.mod td{background:#eef8f1}
.tabla tr.mod td:first-child{box-shadow:inset 4px 0 #2e9e5b}
.tabla tr.mod .val{text-decoration:underline;text-decoration-color:#2e9e5b;text-decoration-thickness:2px;text-underline-offset:3px;font-weight:600}
.tabla .antes{display:block;color:#6a7178;font-size:12px;margin-top:2px}
.leyenda-mod{display:flex;align-items:center;gap:14px;margin:0 0 10px;font-size:13.5px;color:#4b5563}
.leyenda-mod i{display:inline-block;width:14px;height:14px;border-radius:3px;background:#eef8f1;box-shadow:inset 3px 0 #2e9e5b;vertical-align:-2px;margin-right:6px}
.leyenda-mod .chk{border:1px solid #cfd4da;background:#fff;border-radius:8px;padding:3px 10px;font-size:13.5px;color:#232a36}
.leyenda-mod .chk[aria-pressed=true]{border-color:#2e9e5b;background:#eef8f1;color:#1d6b3e;font-weight:600}
.vacio{color:#6a7178;padding:14px 0}

/* =========== 3. LÍNEA DE VIDA =========== */
.d3{background:#eceff5;color:#232a36;font-family:"Nunito Sans",system-ui,sans-serif;min-height:100vh}
.d3 .zona{max-width:none;margin:0;padding:26px clamp(16px,2.2vw,40px) 70px}
.d3 .titulo{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 22px;margin-bottom:12px}
.d3 .titulo h2{margin:0;font-size:26px;font-weight:700}
.d3 .titulo span{color:#5c6577;font-size:15px}
.d3 .tira{background:#fff;border-radius:16px;padding:18px 18px 14px}
.d3 .pines{position:relative;height:var(--alto,44px);display:flex;gap:4px}
.d3 .pines>div{position:relative;flex:var(--g) 1 0;min-width:64px}
.d3 .pin{position:absolute;bottom:0;transform:translateX(-50%);border:0;background:#232a36;color:#fff;font-weight:700;font-size:13px;border-radius:7px 7px 7px 0;padding:3px 7px;white-space:nowrap}
.d3 .pin.no{background:#b3402e}
.d3 .pin:hover{background:#3d5a99}
.d3 .seg{display:flex;gap:4px;height:58px}
.d3 .seg button{flex:var(--g) 1 0;min-width:64px;border:0;background:var(--c);color:#fff;text-align:left;padding:8px 10px;border-radius:8px;overflow:hidden;opacity:.55}
.d3 .seg button[aria-pressed=true]{opacity:1;box-shadow:0 0 0 3px #fff,0 0 0 5px var(--c)}
.d3 .seg b{display:block;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.d3 .seg small{font-size:12px;opacity:.9}
.d3 .ruta{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:0 0 6px}.d3 .ruta i{color:#9aa1ad;font-style:normal}.d3 .ruta button{display:flex;align-items:center;gap:6px;border:1px solid #d9dde4;border-left:4px solid var(--c);background:#fff;border-radius:8px;padding:5px 10px;font:inherit;font-size:14px;cursor:pointer;color:#1f2633}.d3 .ruta button[aria-pressed=true]{background:#1f2633;color:#fff;border-color:#1f2633;border-left-color:var(--c)}.d3 .ruta small{font-weight:700;opacity:.6}.d3 .ruta em{font-style:normal;font-size:12px;opacity:.6}
.d3 .mods{position:relative;height:var(--alto,24px);display:flex;gap:4px;margin-top:6px}
.d3 .mods>div{position:relative;flex:var(--g) 1 0;min-width:64px}
.d3 .mod{position:absolute;height:22px;min-width:max-content;padding:0 8px;border:1px solid var(--c);border-radius:6px;background:#fff;color:#232a36;font-size:11.5px;font-weight:600;line-height:20px;text-align:left;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;cursor:pointer}
.d3 .mod:hover,.d3 .mod.on{background:var(--c);color:#fff}
.mod-filtro{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:0 0 12px;padding:8px 12px;border-radius:8px;background:#f1ecfa;font-size:14px}
.mod-filtro .mod-arq{margin-left:auto;background:#3b2470;color:#fff}
.mod-filtro .mod-arq:disabled{opacity:.45;cursor:not-allowed}
.mod-filtro button{border:1px solid #3b2470;background:#fff;color:#3b2470;border-radius:6px;padding:3px 10px;font-size:13px;cursor:pointer}
.tipo-conv{display:inline-block;vertical-align:middle;margin-right:6px;padding:3px 10px;border-radius:999px;background:#e7e1f5;color:#3b2470;font-size:14px;font-weight:700}
.tipo-conv.msj{background:#dcf5e4;color:#14532d}
.d3 .reglas{display:flex;justify-content:space-between;font-size:12px;color:#7b8496;margin-top:6px}
.d3 .pest{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 12px}
.d3 .pest button{border:0;background:#dde2ec;color:#3a4357;padding:8px 16px;border-radius:99px;font-size:15px}
.d3 .pest button[aria-selected=true]{background:#232a36;color:#fff}
.d3 .pest .arq{background:#3b2470;color:#fff;font-weight:600}
.d3 .pest .arq:hover{background:#2c1a57}
.d3 .pest .arq:disabled{opacity:.45;cursor:not-allowed;background:#3b2470}
.d3 .panel{background:#fff;border-radius:16px;padding:20px 22px}
.d3 .cabflujo{display:flex;flex-wrap:wrap;gap:6px 24px;align-items:baseline;margin-bottom:16px}
.d3 .cabflujo h3{margin:0;font-size:22px}
.d3 .cabflujo span{color:#5c6577;font-size:14px}
.d3 .cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}
.d3 .cols h4{margin:0 0 8px;font-size:15px;color:#5c6577;font-weight:600}
.d3 .it{border:1px solid #e3e7ef;border-radius:10px;padding:9px 11px;margin-bottom:7px;cursor:pointer;font-size:14.5px;line-height:1.45;text-align:justify;hyphens:auto}
.d3 .it:hover{border-color:#b9c2d6}
.d3 .it .h{font-size:12px;color:#7b8496;display:block}
.d3 .it.k{border-color:#9fd2b8;background:#f0faf5}
.d3 .it.k .val{font-size:20px;font-weight:700;color:#1b6b47}
.d3 .it.no{border-color:#efb3a8;background:#fdf3f1}
.d3 .it.sel{box-shadow:0 0 0 2px #3d5a99}
.d3 .tabla th{background:#fff}
.d3 .filtro{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 14px;font-size:14px;color:#5c6577}
.d3 .filtro span{margin-right:4px}
.d3 .filtro button{display:inline-flex;align-items:center;gap:6px;border:1px solid #d3d9e5;background:#fff;color:#232a36;padding:6px 11px;border-radius:99px;font-size:14px}
.d3 .filtro button i{width:9px;height:9px;border-radius:50%;background:var(--c)}
.d3 .filtro button small{color:#7b8496;font-size:12px}
.d3 .filtro button[aria-pressed=true]{background:#232a36;border-color:#232a36;color:#fff}
.d3 .filtro button[aria-pressed=true] small{color:#c9cfdb}
.d3 .filtro button:disabled{opacity:.4;cursor:default}
.acciones .principal{background:#232a36;border-color:#232a36;color:#fff}
.acciones .principal:hover{background:#3a4357}
.v-vacio{padding:34px 20px;text-align:center}
.v-vacio p{margin:0 0 14px}
.v-btn{border:0;background:#232a36;color:#fff;padding:10px 18px;border-radius:10px;font-size:15px;margin-bottom:14px}
.v-chip{border:1px solid #d3d9e5;background:#fff;border-radius:99px;padding:3px 10px;font-size:13px;margin:2px}
.v-barra{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;margin-bottom:12px;font-size:14px}
.v-grupo{display:inline-flex;gap:6px;align-items:center}
.v-grupo button{border:1px solid #d3d9e5;background:#fff;border-radius:8px;padding:5px 11px;font-size:14px;min-width:34px}
.v-grupo button:hover{border-color:#9aa6bf}
.v-ley{display:inline-flex;gap:6px;align-items:center;font-size:12.5px;color:#5c6577}
.v-ley i{display:inline-block;width:16px;height:11px;border-radius:3px;margin-left:6px}
.v-ley .l-paso{border:2px solid #1f9d63;background:rgba(31,157,99,.12)}.v-ley .l-eleg{border:2px solid #1f9d63;background:rgba(31,157,99,.45)}
.v-ley .l-sono{border:2px dashed #1f9d63}.v-ley .l-no{border:2px solid #c0392b;background:rgba(192,57,43,.15)}
.v-cuerpo{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:16px}
.v-marco{height:72vh;overflow:auto;border:1px solid #e3e7ef;border-radius:12px;background:#f6f7fa;cursor:grab}
.v-marco.mov{cursor:grabbing}
.v-dec{margin-top:14px}.v-dec summary{cursor:pointer;font-weight:600;color:#3a4357}
.v-pct{display:inline-block;min-width:3.2em;text-align:center;font-variant-numeric:tabular-nums;color:#4b5563}
.v-escala{position:relative}
.v-lienzo{position:absolute;left:0;top:0;transform-origin:0 0}
.v-lienzo img{position:absolute;display:block;background:#fff;outline:1px solid #dde2ea;user-select:none;-webkit-user-drag:none}
.v-lienzo svg{position:absolute;left:0;top:0;overflow:visible;pointer-events:none}
.v-cap{position:absolute;transform:translateY(-100%);font-size:calc(15px / var(--z));font-weight:700;color:#3d5a99;white-space:nowrap}
.vh{position:absolute;border:calc(2.5px / var(--z)) solid #1f9d63;background:rgba(31,157,99,.10);border-radius:calc(6px / var(--z));cursor:pointer}
.vh.sono{border-style:dashed;background:transparent;border-color:rgba(31,157,99,.75)}
.vh.elegida{background:rgba(31,157,99,.30);border-width:calc(3.5px / var(--z))}
.vh.no{border-color:#c0392b;background:rgba(192,57,43,.13)}
.vh.act{box-shadow:0 0 0 calc(6px / var(--z)) rgba(255,205,60,.95)}
.vh .num{position:absolute;right:100%;top:50%;transform:translate(calc(-5px / var(--z)),-50%);z-index:2;min-width:calc(24px / var(--z));height:calc(24px / var(--z));padding:0 calc(5px / var(--z));border-radius:99px;background:#1f9d63;color:#fff;font-size:calc(13px / var(--z));font-weight:700;display:grid;place-items:center;line-height:1}
.vh.no .num{background:#c0392b}
.vh .badge{position:absolute;left:0;bottom:100%;transform:translateY(calc(-7px / var(--z)));z-index:2;background:#14532d;color:#fff;font-size:calc(14px / var(--z));font-weight:700;padding:calc(4px / var(--z)) calc(9px / var(--z));border-radius:calc(8px / var(--z));white-space:nowrap;box-shadow:0 1px 3px rgba(0,0,0,.25)}
.vh.no .badge{background:#9b2c22}
.v-lado{max-height:72vh;overflow:auto;font-size:14px}
.v-lado h4{margin:0 0 6px;font-size:15px}
.v-lado ol,.v-lado ul{margin:0 0 16px;padding:0;list-style:none}
.v-lado li button{display:block;width:100%;text-align:left;border:0;background:none;padding:6px 8px;border-radius:8px;line-height:1.35}
.v-lado li button:hover{background:#eef1f7}
.v-lado li.act button{background:#fff3c4}
.v-lado li.no b{color:#c0392b}
.d3 .nota{color:#5c6577;font-size:14px;line-height:1.6}

@media (max-width:860px){
 .d3 .cols{grid-template-columns:1fr}
}

.acciones{margin-left:auto;display:flex;gap:8px}
.acciones button,.acciones a{border:1px solid #cfd4da;background:#fff;color:#1d2125;padding:8px 14px;border-radius:9px;font-size:14px;text-decoration:none}
.acciones button:hover,.acciones a:hover{background:#f3f6fb}
.acciones .rep{background:#b5e61d;border-color:#3aa63a;color:#14210a;font-weight:700}.acciones .rep:hover{background:#a3d417}
.pr+.tts{margin-left:2px}

/* ---------- reproductor de la grabación ---------- */
.aud{background:#eceff5;font-family:"Nunito Sans",system-ui,sans-serif;color:#232a36}
.aud-in{max-width:none;margin:0;padding:22px clamp(16px,2.2vw,40px) 0}
.aud-caja{background:#fff;border-radius:18px;padding:16px 20px 14px;display:flex;gap:18px;align-items:center}
.aud-play{flex:none;width:54px;height:54px;border-radius:50%;border:0;background:#3b2470;color:#fff;display:grid;place-items:center}
.aud-play:hover{background:#2c1a57}.aud-play svg{width:22px;height:22px}
.aud-centro{flex:1;min-width:0}
.aud-cab{display:flex;gap:14px;align-items:baseline;font-size:13px;color:#5e666e;margin-bottom:4px;flex-wrap:wrap}
.aud-cab b{color:#232a36;font-size:14px}.aud-t{font-variant-numeric:tabular-nums}
.aud-ahora{margin-left:auto}.aud-ahora i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px}
.aud-onda{position:relative;height:74px;cursor:pointer;margin-top:18px}
.aud-onda canvas{width:100%;height:100%;display:block}
.aud-cabezal{position:absolute;top:-4px;bottom:-4px;width:2px;background:#3b2470;border-radius:2px;pointer-events:none}
.aud-mk{position:absolute;top:-19px;transform:translateX(-50%);border:0;background:#232a36;color:#fff;font-size:11px;font-weight:700;padding:1px 6px;border-radius:5px;white-space:nowrap;max-width:110px;overflow:hidden;text-overflow:ellipsis}
.aud-mk.no{background:#b42318}.aud-mk:hover{z-index:2;max-width:none}
.aud-flujos{position:relative;height:16px;margin-top:6px}
.aud-flujos button{position:absolute;top:0;height:16px;border:0;border-radius:4px;background:var(--c);opacity:.85;color:#fff;font-size:10px;font-weight:700;padding:0 5px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;text-align:left}
.aud-flujos button:hover{opacity:1}
.aud-lado{flex:none;display:flex;flex-direction:column;gap:6px}
.aud-lado button,.aud-lado a{border:1px solid #d5dae3;background:#fff;border-radius:8px;padding:4px 10px;font-size:13px;text-align:center;color:#232a36;text-decoration:none}
.aud-lado button:hover,.aud-lado a:hover{background:#f3f4f8}
.msj-caja{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:18px;background:#fff;border-radius:18px;padding:16px 20px}
.msj-caja h3{margin:0 0 10px;font-size:15px}
.chat{display:flex;flex-direction:column;gap:8px;max-height:420px;overflow:auto;padding-right:6px}
.msj{max-width:78%;padding:8px 12px;border-radius:12px;background:#f1f2f6;font-size:14px}
.msj span{display:block;font-size:11.5px;color:#6a7178;margin-bottom:2px}.msj p{white-space:pre-line;margin:0;white-space:pre-wrap;overflow-wrap:anywhere}
.msj.cl{align-self:flex-start;background:#dcf5e4}.msj.bot{align-self:flex-end;background:#ece6fa}.msj.ag{align-self:flex-end;background:#e6eefc}
.traza{list-style:none;margin:0;padding:0;max-height:420px;overflow:auto;display:grid;gap:4px}
.traza li{display:grid;grid-template-columns:70px 70px 1fr;gap:8px;align-items:baseline;padding:5px 8px;border-radius:6px;background:#f7f7fa;font-size:13.5px;font-variant-numeric:tabular-nums}
.traza b{color:#3b2470}.traza small{color:#6a7178}
@media (max-width:760px){.msj-caja{grid-template-columns:1fr}}
.aud-vacio{background:#fff;border-radius:18px;padding:14px 20px;font-size:14px;color:#5e666e}

/* ---------- botones Details / Architect ---------- */
.d3 .pest-der{margin-left:auto;display:flex;gap:8px}
.d3 .pest .det-b{background:#fff;color:#3b2470;box-shadow:inset 0 0 0 1.5px #3b2470;font-weight:600}
.d3 .pest .det-b:hover{background:#f1ecfa}

/* ---------- ventana Details ---------- */
#detalles{position:fixed;inset:auto;margin:0;z-index:40;border:1px solid #d9dde6;border-radius:14px;padding:0;width:min(1000px,94vw);height:min(720px,86vh);min-width:380px;min-height:240px;max-width:98vw;max-height:96vh;overflow:hidden;background:#fff;box-shadow:0 24px 60px rgba(20,20,40,.28);font-family:"Nunito Sans",system-ui,sans-serif;color:#232a36}
#detalles[open]{display:flex;flex-direction:column}
.dt-scroll{flex:1;overflow:auto;min-height:0;padding-bottom:58px}
.dt-flota{position:absolute;right:30px;bottom:16px;z-index:3;margin:0;padding:9px 16px;box-shadow:0 6px 18px rgba(59,36,112,.35)}
.dt-flota:hover{background:#2c1a57}
.dt-tam{position:absolute;right:0;bottom:0;width:22px;height:22px;cursor:nwse-resize;z-index:2;background:linear-gradient(135deg,transparent 0 45%,#b8bdc8 45% 52%,transparent 52% 64%,#b8bdc8 64% 71%,transparent 71%)}
.dt-borde-d{position:absolute;top:0;right:0;width:6px;bottom:22px;cursor:ew-resize}
.dt-borde-a{position:absolute;left:0;bottom:0;height:6px;right:22px;cursor:ns-resize}
.dt-cab{flex:none;background:#fff;display:flex;align-items:center;gap:12px;padding:14px 22px;border-bottom:1px solid #eceef2;z-index:1;cursor:move;user-select:none}
.dt-cab span{color:#6a7178;font-size:13px}.dt-cab .x{cursor:pointer}
.dt-pista{font-size:12px;color:#8a909a;padding:0 22px 10px}
.dt-cab h2{margin:0;font-size:19px}.dt-cab .x{margin-left:auto;border:0;background:#f1f2f6;border-radius:8px;width:34px;height:34px;font-size:18px}
.dt-cuerpo{padding:6px 22px 22px;display:grid;grid-template-columns:1fr 1fr;gap:4px 34px}
.dt-cuerpo section{min-width:0}.dt-cuerpo .ancho{grid-column:1/-1}
.dt-cuerpo h3{font-size:16px;margin:18px 0 6px;padding-bottom:6px;border-bottom:1px solid #e3e6ec}
.dt-kv{width:100%;border-collapse:collapse;font-size:14px}
.dt-kv td{padding:5px 0;text-align:justify;vertical-align:top;overflow-wrap:anywhere}.dt-kv td:first-child{font-weight:700;width:44%;padding-right:12px}
.dt-kv small{display:block;color:#6a7178;font-weight:400}
.dt-tab{width:100%;border-collapse:collapse;font-size:13.5px}
.dt-tab th{text-align:left;color:#6a7178;font-weight:600;padding:5px 8px;border-bottom:1px solid #e3e6ec}
.dt-tab td{padding:5px 8px;border-bottom:1px solid #f0f1f4;vertical-align:top;overflow-wrap:break-word;word-break:normal}
.dt-pd .dt-tab{table-layout:fixed}.dt-pd col.c1{width:150px}.dt-pd col.c2{width:32%}
.dt-pd td:nth-child(-n+2){overflow-wrap:break-word}.dt-pd td:first-child{color:#6a7178;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dt-pd td:nth-child(3){overflow-wrap:anywhere}
.dt-filtro{width:100%;height:34px;border:1px solid #cfd4da;border-radius:8px;padding:0 10px;font:inherit;margin:4px 0 8px}
.dt-nota{font-size:13px;color:#8a5a00;background:#fff7e6;border-radius:8px;padding:8px 10px;margin:10px 0 0}
.dt-pd{overflow:visible}
.dt-btn{display:inline-block;border:0;background:#3b2470;color:#fff;border-radius:8px;padding:6px 14px;font-size:14px;text-decoration:none;margin-top:8px}
@media (max-width:760px){.dt-cuerpo{grid-template-columns:1fr}.aud-caja{flex-wrap:wrap}}
</style></head>
<body>
<div class="barra">
  <div class="nom">Recorrido de la llamada<small id="sub"></small></div>
  <div class="buscar">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>
    <input id="q" type="search" placeholder="Buscar en toda la llamada (Ctrl+F): tecla, prompt, texto, variable, marca, flujo…" aria-label="Buscar en toda la llamada" autocomplete="off">
    <div class="resultados" id="res"></div>
  </div>
  <div class="acciones"><button id="guia" aria-pressed="false" title="Explica qué es cada parte del informe">📖 Guía</button><button data-a="vcargar" class="principal">Cargar Visio (PDF)</button><input type="file" id="vfile" accept="application/pdf,.pdf" multiple hidden><button id="copiar">Copiar resumen</button><button id="tel" aria-pressed="false" title="Panel para llamar y marcar las teclas">📞 Llamadas</button><a id="genesys" target="_blank" rel="noopener">Abrir en Genesys</a></div>
</div>
<section class="aud" id="audio"></section>
<div id="raiz"></div>
<dialog id="detalles" aria-labelledby="dt-titulo"></dialog>
<script type="text/plain" id="audio64">__AUDIO64__</script>
<script>__PDFJS__</script>
<script type="text/plain" id="pdfworker">__PDFWORKER__</script>
<div class="aviso" id="aviso" role="status"></div>
<script>
const M = __DATA__;
const L=M.llamada, F=M.flujos, P=M.pasos, VARS=M.variables, MAR=M.marcas, PART=M.participante, PROB=M.problemas;
const byId=Object.fromEntries(P.map(p=>[p.id,p]));
const COLOR={FRONT:"#41679b",PERSOS:"#4f7f5c",TRANSFER_TO_FLOW:"#8a7f93",HOGAR:"#b07a2c",OP_ADMINISTRATIVA:"#7a4e9b"};
F.forEach(f=>f.c=COLOR[f.corto]||"#58606b");
const KIND={tecla:"Marcó",sinrespuesta:"Sin respuesta",audio:"Escuchó",tarea:"Tarea",modulo:"Módulo común",datos:"Consulta a sistema",tabla:"Tabla de datos",transfer:"Transferencia",participante:"Datos del participante",tag:"External Tag",marca:"Marca",fin:"Fin del flujo",decision:"Decisión"};
let Q="";
const TX = __TEXTOS__, LINK = __LINK__, REGION = __REGION__;
const S={d3:{flujo:0,tab:"flujo",sel:null,filtro:-1,soloMod:false,mod:null}};

const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function hl(s){s=String(s??"");if(!Q)return esc(s);const low=s.toLowerCase();let o="",i=0,j;while((j=low.indexOf(Q,i))>=0){o+=esc(s.slice(i,j))+"<mark>"+esc(s.slice(j,j+Q.length))+"</mark>";i=j+Q.length}return o+esc(s.slice(i))}
const audTxt=l=>(l||[]).map(a=>a.t==="prompt"?a.codigo+(TX[a.codigo]?" ("+TX[a.codigo]+")":""):a.t==="tts"?a.texto:"dice "+a.texto).join(" ");
const audHtml=l=>(l||[]).map(a=>a.t==="prompt"?`<span class="pr">${hl(a.codigo)}</span>`+(TX[a.codigo]?` <span class="tts">“${hl(TX[a.codigo])}”</span>`:""):a.t==="tts"?`<span class="tts">“${hl(a.texto)}”</span>`:`<span class="sys">dice ${hl(a.texto)}</span>`).join(" ");
const fmtDur=s=>s>=60?`${Math.floor(s/60)} min ${s%60} s`:`${s} s`;
const quien=p=>p.tipo==="tecla"||p.tipo==="sinrespuesta"?"cli":p.tipo==="audio"?"ivr":"sis";
const QUIEN={cli:"Cliente",ivr:"IVR",sis:"Sistema"};

function frase(p){
 switch(p.tipo){
  case "tecla":{const e=p.elegida&&byId[p.elegida];return `Marcó <span class="tecla">${hl(p.valor)}</span>`+(e?` y eligió ${audHtml(e.audios)}`:"")+(p.pidio&&p.pidio.length?` al escuchar ${audHtml(p.pidio)}`:"")+(p.espera!==""?`, tardó ${p.espera} s`:"")}
  case "sinrespuesta":return `No marcó nada. Sonaron ${p.opciones.length} opciones y el menú quedó sin respuesta`;
  case "audio":return (p.titulo==="Opción de menú"?"Opción de menú: ":"")+audHtml(p.audios);
  case "tarea":return `Entró a ${hl(p.titulo)}`+(p.texto?` (${hl(p.texto)})`:"")+(p.salida?`, salida ${hl(p.salida)}`:"");
  case "modulo":return `Usó el módulo ${hl(p.titulo)}`+(p.texto&&p.texto!==p.titulo?` (${hl(p.texto)})`:"");
  case "datos":return `Consultó ${hl(p.titulo)}: ${hl(p.resultado)}`;
  case "tabla":return `Buscó en una tabla (${hl(p.titulo)}): ${hl(p.resultado)}`;
  case "transfer":return `Transfirió la llamada a ${hl(p.destino||"otro flujo")}`;
  case "participante":return `Guardó ${hl(p.texto)}`;
  case "tag":return `Puso el External Tag ${hl(p.texto)}`;
  case "marca":return `Marca ${hl(p.titulo)}`;
  case "fin":return hl(p.texto);
  case "decision":return `${hl(p.titulo)}: ${hl(p.resultado||"sin salida")}`;
 }
 return hl(p.titulo);
}
function detalle(p){
 const f=F[p.f];let rows=[["Hora",p.hora],["Flujo",f.nombre],["Dónde",p.ruta||"(nivel principal)"],["Tipo",KIND[p.tipo]]];
 if(p.audios)rows.push(["Sonó",audTxt(p.audios)]);
 if(p.pidio&&p.pidio.length)rows.push(["Se le pidió con",audTxt(p.pidio)]);
 if(p.opciones&&p.opciones.length)p.opciones.forEach((id,i)=>rows.push([`Opción ${i+1}`+(p.elegida===id?" (elegida)":""),audTxt(byId[id].audios)]));
 rows=rows.concat(p.detalle||[]);
 return `<table class="det">${rows.filter(r=>r[1]!==""&&r[1]!=null).map(r=>`<tr><td>${hl(r[0])}</td><td>${hl(r[1])}</td></tr>`).join("")}</table>`;
}
P.forEach(p=>{p._s=[KIND[p.tipo],p.titulo,p.texto,p.valor,p.destino,p.resultado,p.ruta,audTxt(p.audios),audTxt(p.pidio),p.hora,F[p.f].nombre,(p.detalle||[]).flat().join(" ")].join(" ").toLowerCase()});
VARS.forEach((v,i)=>{v.i=i;v._s=[v.nombre,v.valor,v.origen,v.ruta,F[v.f].nombre].join(" ").toLowerCase()});
MAR.forEach((m,i)=>{m.i=i;m._s=[m.codigo,m.ruta,F[m.f].nombre,m.hora].join(" ").toLowerCase()});
PART.forEach((d,i)=>{d.i=i;d._s=[d.nombre,d.valor,d.accion,F[d.f].nombre].join(" ").toLowerCase()});
const ok=x=>!Q||x._s.includes(Q);
const okF=x=>ok(x)&&(S.d3.filtro<0||x.f===S.d3.filtro)&&(!S.d3.soloMod||x.mod);
(function marcarCambios(){
 // Variables: cada flujo tiene las suyas. Los valores con que arranca el flujo (o el módulo) no son cambios;
 // sí lo es cada vez que una acción le pone un valor nuevo o distinto al que tenía.
 const INICIO=new Set(["Inicio del flujo","Entrada del módulo"]),ult={};
 [...VARS].sort((a,b)=>(a.ms||0)-(b.ms||0)||a.i-b.i).forEach(v=>{const k=v.f+"|"+v.nombre,ant=ult[k];
  if(!INICIO.has(v.origen)&&ant!==v.valor){v.mod=true;v.antes=ant}ult[k]=v.valor});
 // Datos del participante: viajan con la llamada entre flujos; cuenta cuando un flujo guarda un valor nuevo
 const ultP={};
 [...PART].sort((a,b)=>(a.ms||0)-(b.ms||0)||a.i-b.i).forEach(d=>{const ant=ultP[d.nombre];
  if(d.accion==="Guardó"&&ant!==d.valor){d.mod=true;d.antes=ant}ultP[d.nombre]=d.valor});
})();
const antesHtml=x=>x.mod?(x.antes===undefined?`<small class="antes">nuevo</small>`:`<small class="antes">antes: ${hl(String(x.antes).slice(0,120))}</small>`):"";

function filtroFlujos(lista,que){const f=S.d3.filtro,n=i=>lista.filter(x=>x.f===i&&ok(x)&&(!S.d3.soloMod||x.mod)).length,cambios=lista.some(x=>x.mod);
 return `<div class="filtro"><span>Ver ${que} de:</span><button aria-pressed="${f<0}" data-a="d3filtro" data-v="-1">Todos los flujos <small>${lista.filter(x=>ok(x)&&(!S.d3.soloMod||x.mod)).length}</small></button>${F.map((g,i)=>`<button aria-pressed="${f===i}" data-a="d3filtro" data-v="${i}" style="--c:${g.c}" ${n(i)?"":"disabled"}><i></i>${i+1}. ${esc(g.corto)} <small>${n(i)}</small></button>`).join("")}</div>`+(cambios?`<div class="leyenda-mod"><span><i></i>En verde: el flujo cambió el valor (abajo, el valor que tenía antes)</span><button class="chk" data-a="d3solomod" aria-pressed="${S.d3.soloMod}">${S.d3.soloMod?"☑":"☐"} Ver solo los que cambiaron</button></div>`:"")}
function tablaVars(){return `<table class="tabla"><thead><tr><th>Hora</th><th>Flujo</th><th>Variable</th><th>Valor</th><th>De dónde sale</th></tr></thead><tbody>${VARS.filter(okF).map(v=>`<tr data-k="v${v.i}" class="${v.mod?"mod":""}" ${v.mod?'title="Este flujo cambió el valor"':""}><td>${v.hora}</td><td>${hl(F[v.f].corto)}</td><td>${hl(v.nombre)}</td><td class="v"><span class="val">${hl(v.valor)}</span>${antesHtml(v)}</td><td>${hl(v.origen)}</td></tr>`).join("")||'<tr><td colspan="5" class="vacio">Nada coincide con la búsqueda.</td></tr>'}</tbody></table>`}
function tablaMarcas(){return `<table class="tabla"><thead><tr><th>Hora</th><th>Flujo</th><th>Marca</th><th>Dónde</th></tr></thead><tbody>${MAR.filter(okF).map(m=>`<tr data-k="m${m.i}"><td>${m.hora}</td><td>${hl(F[m.f].corto)}</td><td><b>${hl(m.codigo)}</b></td><td>${hl(m.ruta)}</td></tr>`).join("")||'<tr><td colspan="4" class="vacio">Nada coincide con la búsqueda.</td></tr>'}</tbody></table>`}
function tablaPart(){return `<table class="tabla"><thead><tr><th>Hora</th><th>Flujo</th><th>Qué hizo</th><th>Dato</th><th>Valor</th></tr></thead><tbody>${PART.filter(okF).map(d=>`<tr data-k="d${d.i}" class="${d.mod?"mod":""}" ${d.mod?'title="Este flujo cambió el valor"':""}><td>${d.hora}</td><td>${hl(F[d.f].corto)}</td><td>${d.accion}</td><td>${hl(d.nombre)}</td><td class="v"><span class="val">${hl(d.valor)}</span>${antesHtml(d)}</td></tr>`).join("")||'<tr><td colspan="5" class="vacio">Nada coincide con la búsqueda.</td></tr>'}</tbody></table>`}
const notas=()=>`<ul>${M.notas.map(n=>`<li>${esc(n)}</li>`).join("")}</ul>`;
const resumenFrase=()=>`El ${L.fecha} a las ${L.inicio.slice(0,5)} llamó el <b>${esc(L.ani)}</b>. Pasó por <b>${F.length} flujos</b> en ${fmtDur(L.duracion_s)}, marcó <b>${L.n_teclas} veces</b> y la llamada terminó porque <b>${esc(L.final.replace("El cliente cortó","el cliente cortó"))}</b>, después de escuchar el último menú tres veces sin responder.`;

/* ---------------- 3. LÍNEA DE VIDA ---------------- */
const MODS=(()=>{const out=[];P.filter(p=>p.tipo==="modulo").forEach(m=>{
  const prox=P.find(q=>q.f===m.f&&q.tipo==="modulo"&&q.titulo===m.titulo&&q.ms>m.ms);   // la misma llamada otra vez cierra esta
  const dentro=P.filter(q=>q.f===m.f&&q.id!==m.id&&q.ms>=m.ms&&(!prox||q.ms<prox.ms)&&(q.ruta||"").split(" / ").includes(m.titulo));
  out.push({id:m.id,f:m.f,nombre:m.titulo,ini:m.ms,fin:Math.max(m.ms,...dentro.map(q=>q.ms)),ids:new Set([m.id,...dentro.map(q=>q.id)])})});return out})();
const corto=n=>n.replace(/^(UCM|UFC)_(AR_)?(INB_)?/,"");
function R3(){const s=S.d3,f=F[s.flujo];
 const tabs=[["flujo","Este flujo"],["visio",VIS[f.nombre]?"Visio (cargado)":"Visio"],["variables",`Variables (${VARS.length})`],...(MAR.length?[["marcas",`Marcas (${MAR.length})`]]:[]),["participante",`Datos del participante (${PART.length})`],["tecnico","Pasos técnicos"],["notas","Sobre estos datos"]];
 let h=`<div class="zona"><div class="titulo"><h2>${EX.tipo?`<span class="tipo-conv ${EX.tipo==="Llamada"?"":"msj"}">${esc(EX.tipo)}</span> `:""}${esc(L.final)}</h2><span>${L.fecha}, ${L.inicio} a ${L.fin} (${fmtDur(L.duracion_s)})</span><span>ANI ${esc(L.ani)}</span><span>External Tag ${esc(L.external_tag||"")}</span><span>${L.n_teclas} teclas, ${PROB.length} problemas</span></div>
 <nav class="ruta" aria-label="Flujos por los que pasó">${F.map((g,i)=>`${i?"<i>→</i>":""}<button style="--c:${g.c}" aria-pressed="${i===s.flujo}" data-a="d3flujo" data-v="${i}" title="${esc(g.nombre)}"><small>${i+1}</small>${esc(g.nombre)}<em>${fmtDur(Math.round((g.fin_ms-g.ini_ms)/1000))}</em></button>`).join("")}</nav>
 ${P.some(p=>p.tipo==="tecla"||p.tipo==="sinrespuesta")||MODS.length?`<div class="tira"><div class="pines">${F.map((g,i)=>{const d=Math.max(1,g.fin_ms-g.ini_ms);return `<div style="--g:${d}">${P.filter(p=>p.f===i&&(p.tipo==="tecla"||p.tipo==="sinrespuesta")).map(p=>`<button class="pin ${p.tipo==="sinrespuesta"?"no":""}" style="left:${Math.min(96,Math.max(4,(p.ms-g.ini_ms)/d*100))}%" data-a="d3pin" data-v="${p.id}" title="${p.hora}">${p.tipo==="tecla"?esc(p.valor):"sin resp."}</button>`).join("")}</div>`}).join("")}</div>
 ${MODS.length?`<div class="mods">${F.map((g,i)=>{const d=Math.max(1,g.fin_ms-g.ini_ms);return `<div style="--g:${d}">${MODS.filter(m=>m.f===i).map(m=>`<button class="mod ${s.mod===m.id?"on":""}" style="left:${Math.max(0,(m.ini-g.ini_ms)/d*100)}%;width:${Math.max(0,(m.fin-m.ini)/d*100)}%;max-width:max(150px,${Math.max(0,(m.fin-m.ini)/d*100)}%);--c:${g.c}" data-a="d3mod" data-v="${m.id}" title="${esc(m.nombre)}, ${fmtDur(Math.round((m.fin-m.ini)/1000))}">${esc(corto(m.nombre))}</button>`).join("")}</div>`}).join("")}</div>`:""}
 <div class="reglas"><span>${L.inicio}</span><span>${L.fin}</span></div></div>`:""}
 <div class="pest" role="tablist">${tabs.map(([k,t])=>`<button role="tab" aria-selected="${s.tab===k}" data-a="d3tab" data-v="${k}">${t}</button>`).join("")}<span class="pest-der"><button class="det-b" data-a="detalles">Details</button><button class="arq" data-a="architect" ${f.instancia_id?`title="Abre el Replay de ${esc(f.nombre)} en Architect"`:`disabled title="Volvé a analizar la conversación para tener este botón"`}>Ir a Architect ↗</button></span></div><div class="panel">`;
 const item=p=>`<div class="it ${p.tipo==="tecla"?"k":""} ${p.problema?"no":""} ${s.sel===p.id?"sel":""}" data-k="p${p.id}" data-a="d3item" data-v="${p.id}" tabindex="0"><span class="h">${p.hora}${p.ruta?", "+hl(p.ruta.split(" / ").pop()):""}</span>${p.tipo==="tecla"?`<span class="val">${hl(p.valor)}</span> `:""}${p.tipo==="tecla"?frase(p).replace(/^Marcó <span class="tecla">[^<]*<\/span>( y )?/,""):frase(p)}${s.sel===p.id?detalle(p):""}</div>`;
 if(s.tab==="flujo"){
  const md=MODS.find(m=>m.id===s.mod&&m.f===s.flujo);
  const ps=P.filter(p=>p.f===s.flujo&&!p.oculto&&ok(p)&&(!md||md.ids.has(p.id)));
  if(md)h+=`<p class="mod-filtro">Mostrando solo lo que pasó dentro del módulo <b>${esc(md.nombre)}</b> <button data-a="d3mod" data-v="${md.id}">Ver todo el flujo</button><button class="mod-arq" data-a="architect" ${F[md.f].instancia_id?`title="Abre el Replay de ${esc(F[md.f].nombre)}, donde está la ejecución de ${esc(md.nombre)}"`:"disabled"}>Ver ejecución en Architect ↗</button></p>`;
  const col=(t,arr)=>`<div><h4>${t} (${arr.length})</h4>${arr.map(item).join("")||'<div class="nota">Nada en este flujo.</div>'}</div>`;
  h+=`<div class="cabflujo"><h3>${s.flujo+1}. ${esc(f.nombre)}</h3><span>${f.inicio} a ${f.fin}</span><span>Versión ${f.version}</span><span>Registro ${esc(f.nivel_log)}</span><span>${f.salida==="DISCONNECT"?"Acá se cortó la llamada":"Pasó a "+esc((F[s.flujo+1]||{}).nombre||"")}</span></div>`;
  const sist=col("Lo que hizo el sistema",ps.filter(p=>!["audio","tecla","sinrespuesta"].includes(p.tipo)));
  h+=esMsj()?`<div class="cols">${etapaMensajes(f)}${sist}</div>`
   :`<div class="cols">${col("Lo que escuchó",ps.filter(p=>p.tipo==="audio"))}${col("Lo que marcó",ps.filter(p=>p.tipo==="tecla"||p.tipo==="sinrespuesta"))}${sist}</div>`;
 }
 if(s.tab==="visio")h+=visioHTML();
 if(s.tab==="tecnico")h+=`<p class="nota">Pasos internos de ${esc(f.nombre)}, incluidas las decisiones.</p>`+P.filter(p=>p.f===s.flujo&&ok(p)).map(item).join("");
 if(s.tab==="variables")h+=filtroFlujos(VARS,"las variables")+tablaVars();
 if(s.tab==="marcas")h+=filtroFlujos(MAR,"las marcas")+tablaMarcas();
 if(s.tab==="participante")h+=filtroFlujos(PART,"los datos del participante")+tablaPart();
 if(s.tab==="notas")h+=`<div class="nota">${notas()}</div>`;
 return h+`</div></div>`;
}

/* ---------------- motor ---------------- */
const raiz=document.getElementById("raiz");
function render(){const m=raiz.querySelector(".v-marco"),sc=m?[m.scrollLeft,m.scrollTop]:null;raiz.className="d3";raiz.innerHTML=R3();acomodarPines();
 if(S.d3.tab==="visio"&&typeof aplicarZoom==="function"){aplicarZoom();const m2=raiz.querySelector(".v-marco");if(m2&&sc){m2.scrollLeft=sc[0];m2.scrollTop=sc[1]}}}
function acomodarPines(){apilar(".pines",".pin","bottom",26,44);apilar(".mods",".mod","top",26,24)}
function apilar(selCaja,selItem,lado,paso,base){const caja=raiz.querySelector(selCaja);if(!caja)return;const its=[...caja.querySelectorAll(selItem)];
 its.forEach(b=>b.style[lado]="0px");const filas=[];let max=0;
 its.map(b=>[b,b.getBoundingClientRect()]).sort((x,y)=>x[1].left-y[1].left).forEach(([b,r])=>{
  let n=0;while(filas[n]!==undefined&&filas[n]>r.left-3)n++;filas[n]=r.right;b.style[lado]=(n*paso)+"px";max=Math.max(max,n)});
 caja.style.setProperty("--alto",(base+max*paso)+"px")}
window.addEventListener("resize",acomodarPines);
function ir(k){
 const tipo=k[0],id=k.slice(1);
 if(tipo==="p"){const p=byId[+id];
  S.d3.flujo=p.f;S.d3.tab=p.oculto?"tecnico":"flujo";S.d3.sel=p.id;
 } else {const tab={v:"variables",m:"marcas",d:"participante"}[tipo];
  S.d3.tab=tab;S.d3.filtro=-1}
 render();
 const el=raiz.querySelector(`[data-k="${k}"]`);
 if(el){el.scrollIntoView({block:"center"});el.classList.remove("flash");void el.offsetWidth;el.classList.add("flash")}
}
function abrirArchitect(f){
 if(!f||!f.instancia_id)return;
 const url=`https://apps.${REGION}/architect/#/flowInstance/${encodeURIComponent(f.instancia_id)}`;
 const w=Math.round(screen.availWidth*.85),h=Math.round(screen.availHeight*.85);
 const x=Math.round((screen.availWidth-w)/2+(screen.availLeft||0)),y=Math.round((screen.availHeight-h)/2+(screen.availTop||0));
 const win=window.open(url,"architect_replay",`popup=yes,width=${w},height=${h},left=${x},top=${y}`);
 if(win)win.focus();
 else{const a=document.getElementById("aviso");a.innerHTML=`El navegador bloqueó la ventana. <a href="${url}" target="_blank" rel="noopener">Abrir Architect</a>`;a.classList.add("ver");setTimeout(()=>a.classList.remove("ver"),6000)}
}
document.addEventListener("click",e=>{
 const b=e.target.closest("[data-a]");if(!b)return;const a=b.dataset.a,v=b.dataset.v;
 if(a==="res"){cerrarRes();ir(v);return}
 if(a==="d3mod"){const m=MODS.find(x=>x.id===+v);S.d3.mod=S.d3.mod===m.id?null:m.id;S.d3.flujo=m.f;S.d3.sel=null;S.d3.tab="flujo";}
 if(a==="d3flujo"){S.d3.flujo=+v;S.d3.sel=null;S.d3.mod=null;if(["variables","marcas","participante"].includes(S.d3.tab))S.d3.filtro=+v;else if(S.d3.tab!=="tecnico"&&S.d3.tab!=="visio")S.d3.tab="flujo"}
 if(a==="d3pin"){const p=byId[+v];S.d3.flujo=p.f;S.d3.tab="flujo";S.d3.sel=p.id;render();ir("p"+v);return}
 if(a==="architect"){abrirArchitect(F[S.d3.flujo]);return}
 if(a==="detalles"){abrirDetalles();return}
 if(a==="d3pin"&&window.AUD)AUD.irA(byId[+v].ms,false);
 if(a==="d3tab")S.d3.tab=v;
 if(a==="d3filtro")S.d3.filtro=+v;
 if(a==="d3solomod")S.d3.soloMod=!S.d3.soloMod;
 if(a==="d3item")S.d3.sel=S.d3.sel===+v?null:+v;
 const y=window.scrollY;render();window.scrollTo(0,y);
});
window.addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&!e.shiftKey&&!e.altKey&&(e.key==="f"||e.key==="F")){e.preventDefault();const q=document.getElementById("q");q.focus();q.select()}},true);
document.addEventListener("keydown",e=>{if((e.key==="Enter"||e.key===" ")&&e.target.matches("[tabindex='0'][data-a]")){e.preventDefault();e.target.click()}
 if(e.key==="Escape")cerrarRes()});

/* búsqueda global */
const qi=document.getElementById("q"),res=document.getElementById("res");
function cerrarRes(){res.classList.remove("ver")}
qi.addEventListener("input",()=>{Q=qi.value.trim().toLowerCase();const y=window.scrollY;render();window.scrollTo(0,y);
 if(!Q){cerrarRes();return}
 const r=[];
 P.filter(p=>!p.oculto&&ok(p)).forEach(p=>r.push([`p${p.id}`,frase(p),`${KIND[p.tipo]} en ${F[p.f].corto}, ${p.hora}`]));
 VARS.filter(ok).forEach(v=>r.push([`v${v.i}`,`${hl(v.nombre)} = ${hl(String(v.valor).slice(0,90))}`,`Variable en ${F[v.f].corto}, ${v.hora}`]));
 MAR.filter(ok).forEach(m=>r.push([`m${m.i}`,hl(m.codigo),`Marca en ${F[m.f].corto}, ${m.hora}`]));
 PART.filter(ok).forEach(d=>r.push([`d${d.i}`,`${hl(d.nombre)} = ${hl(String(d.valor).slice(0,90))}`,`Dato del participante en ${F[d.f].corto}, ${d.hora}`]));
 P.filter(p=>p.oculto&&ok(p)).forEach(p=>r.push([`p${p.id}`,frase(p),`Decisión en ${F[p.f].corto}, ${p.hora}`]));
 res.innerHTML=`<div class="cab">${r.length?r.length+" resultados. Tocá uno para ir directo.":"No hay nada con ese texto en la llamada."}</div>`+r.slice(0,80).map(([k,t,w])=>`<button data-a="res" data-v="${k}"><span class="que">${esc(w)}</span>${t}</button>`).join("");
 res.classList.add("ver")});
qi.addEventListener("focus",()=>{if(Q)res.classList.add("ver")});
document.addEventListener("click",e=>{if(!e.target.closest(".buscar"))cerrarRes()},true);

document.getElementById("sub").textContent=`${L.conversation_id}, ${L.fecha} ${L.inicio}`;
const RESUMEN=[`ConversationId: ${L.conversation_id}`,`ANI: ${L.ani||""}`,`Fecha: ${L.fecha} ${L.inicio} a ${L.fin} (${fmtDur(L.duracion_s)})`,`Final: ${L.final}`,"Recorrido:"].concat(F.map((f,i)=>`  ${i+1}. ${f.corto}: ${f.teclas.length?f.teclas.join(", "):"sin teclas"}`)).concat(PROB.length?["Problemas:"].concat(PROB.map(x=>"  - "+x.texto)):[]).join("\n");
document.getElementById("copiar").addEventListener("click",()=>{const fin=()=>{const a=document.getElementById("aviso");a.textContent="Resumen copiado";a.classList.add("ver");setTimeout(()=>a.classList.remove("ver"),2200)};
 if(navigator.clipboard)navigator.clipboard.writeText(RESUMEN).then(fin,()=>{viejo();fin()});else{viejo();fin()}
 function viejo(){const t=document.createElement("textarea");t.value=RESUMEN;document.body.appendChild(t);t.select();document.execCommand("copy");t.remove()}});
document.getElementById("genesys").href=LINK;
/* ================= VISIO: cargar el PDF, unir páginas y marcar el camino ================= */
const VIS = {};                       // nombre de flujo -> {archivo, paginas, pos, enlaces, W, H, cache}
const VZ = {zoom: null, paso: -1, irA: false};
const PDF_OK = typeof pdfjsLib !== "undefined";
if (PDF_OK) {
  try {
    const src = document.getElementById("pdfworker").textContent;
    pdfjsLib.GlobalWorkerOptions.workerSrc = URL.createObjectURL(new Blob([src], {type: "text/javascript"}));
  } catch (e) { /* pdf.js usa el modo sin worker */ }
}
const normTxt = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const normId = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toUpperCase().replace(/[^A-Z0-9]/g, "");
const VACIAS = new Set(["es", "is", "el", "la", "los", "las", "de", "del", "si", "no", "y", "o", "a", "en", "un", "una", "al", "con", "por", "para", "que", "tiene", "has", "the", "of", "valida", "validar", "check", "decision", "switch"]);
const palabras = s => normTxt(String(s || "").replace(/([a-z0-9])([A-Z])/g, "$1 $2").replace(/([A-Z]+)([A-Z][a-z])/g, "$1 $2")).split(" ").filter(w => w.length > 1 && !VACIAS.has(w));
function parecido(nombre, b) {        // qué tanto se parece el nombre de la decisión al texto de la caja (0 a 1)
  const a = palabras(nombre); if (!a.length || !a.some(w => w.length > 2)) return 0;
  const t = b.pal || (b.pal = new Set(palabras(b.t))), pegado = b.cp.toLowerCase();
  return a.filter(w => t.has(w) || (w.length > 3 && pegado.includes(w))).length / a.length;
}
function desdoblar(s) {            // Visio exporta algunas negritas con cada letra repetida: "UUNNOO" -> "UNO"
  if (s.length >= 6 && s.length % 2 === 0) {
    for (let i = 0; i < s.length; i += 2) if (s[i] !== s[i + 1]) return s;
    let o = ""; for (let i = 0; i < s.length; i += 2) o += s[i]; return o;
  }
  return s;
}
function agrupar(items) {           // junta las líneas de texto que forman una misma caja
  const n = items.length, p = items.map((_, i) => i), f = i => p[i] === i ? i : (p[i] = f(p[i]));
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
    const a = items[i], b = items[j], h = Math.min(a.h, b.h), H = Math.max(a.h, b.h);
    if (H > h * 1.7) continue;
    const mismaLinea = Math.abs(a.y - b.y) < h * 0.5;
    const gapX = Math.max(a.x, b.x) - Math.min(a.x + a.w, b.x + b.w);
    const solapX = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
    const gapY = Math.max(a.y, b.y) - Math.min(a.y + a.h, b.y + b.h);
    if ((mismaLinea && gapX < h * 0.6) || (!mismaLinea && gapY < h * 0.8 && solapX > Math.min(a.w, b.w) * 0.2)) p[f(i)] = f(j);
  }
  const g = {}; items.forEach((it, i) => { (g[f(i)] = g[f(i)] || []).push(it); });
  return Object.values(g).map(l => {
    l.sort((a, b) => a.y - b.y || a.x - b.x);
    const x = Math.min(...l.map(i => i.x)), y = Math.min(...l.map(i => i.y));
    const x2 = Math.max(...l.map(i => i.x + i.w)), y2 = Math.max(...l.map(i => i.y + i.h));
    let t = "", prev = null;
    for (const i of l) { t += (prev ? (Math.abs(i.y - prev.y) < i.h * 0.5 ? " " : "\n") : "") + i.s; prev = i; }
    return {x, y, w: x2 - x, h: y2 - y, t: t.replace(/[ \t]+/g, " ").trim(), fs: Math.max(...l.map(i => i.h))};
  });
}
async function leerPdf(buf) {
  const pdf = await pdfjsLib.getDocument({data: new Uint8Array(buf)}).promise;
  const pags = [];
  for (let n = 1; n <= pdf.numPages; n++) {
    const pg = await pdf.getPage(n);
    const base = pg.getViewport({scale: 1});
    const S = Math.min(2.5, Math.sqrt(3e7 / (base.width * base.height)));
    const vp = pg.getViewport({scale: S});
    const cv = document.createElement("canvas"); cv.width = Math.ceil(vp.width); cv.height = Math.ceil(vp.height);
    const ctx = cv.getContext("2d", {willReadFrequently: true}); ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, cv.width, cv.height);
    await pg.render({canvasContext: ctx, viewport: vp}).promise;
    const d = ctx.getImageData(0, 0, cv.width, cv.height).data;   // recortar el blanco de alrededor
    let x0 = cv.width, y0 = cv.height, x1 = 0, y1 = 0;
    for (let y = 0; y < cv.height; y += 2) { const r = y * cv.width * 4;
      for (let x = 0; x < cv.width; x += 2) { const i = r + x * 4;
        if (d[i] < 235 || d[i + 1] < 235 || d[i + 2] < 235) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } } }
    if (x1 <= x0) { x0 = 0; y0 = 0; x1 = cv.width - 1; y1 = cv.height - 1; }
    const m = Math.round(12 * S); x0 = Math.max(0, x0 - m); y0 = Math.max(0, y0 - m); x1 = Math.min(cv.width - 1, x1 + m); y1 = Math.min(cv.height - 1, y1 + m);
    const w = x1 - x0 + 1, h = y1 - y0 + 1;
    const c2 = document.createElement("canvas"); c2.width = w; c2.height = h; c2.getContext("2d").drawImage(cv, x0, y0, w, h, 0, 0, w, h);
    const url = URL.createObjectURL(await new Promise(r => c2.toBlob(r, "image/png")));
    cv.width = cv.height = 0; c2.width = c2.height = 0;
    const tc = await pg.getTextContent(); const items = [], vistos = new Set();
    for (const it of tc.items) {
      let s = desdoblar(String(it.str || "").replace(/\s+/g, " ").trim()); if (!s) continue;
      const dup = s.match(/^(.+) \1$/); if (dup) s = dup[1];
      const t = pdfjsLib.Util.transform(vp.transform, it.transform), fh = Math.hypot(t[2], t[3]); if (!fh) continue;
      const iw = Math.max(it.width * S, s.length * fh * 0.35);
      const clave = s + "|" + Math.round((t[4] - x0) / 4) + "|" + Math.round((t[5] - y0) / 4);
      if (vistos.has(clave)) continue; vistos.add(clave);
      items.push({s, x: t[4] - x0, y: t[5] - fh - y0, w: iw, h: fh});
    }
    pags.push({url, w, h, bloques: agrupar(items)});
  }
  return pags;
}
function armar(v) {                  // ubica las páginas y las une por la caja que comparten
  const pags = v.paginas, pos = [{x: 0, y: 0}], enlaces = []; let W = pags[0].w, H = pags[0].h;
  for (let k = 1; k < pags.length; k++) {
    const pg = pags[k], fsMax = Math.max(...pg.bloques.map(b => b.fs));
    const tit = pg.bloques.find(b => b.fs >= fsMax * 0.98);
    pg.titulo = tit ? tit.t.split("\n").filter(l => l.trim().toLowerCase() !== "title").join(" ") : "";
    let mejor = null;
    const cands = pg.bloques.filter(b => b !== tit && normTxt(b.t).length > 8).sort((a, b) => a.y - b.y).slice(0, 3);
    for (const dst of cands) {
      const wd = new Set(normTxt(dst.t).split(" ").filter(x => x.length > 2));
      for (let q = 0; q < k; q++) for (const src of pags[q].bloques) {
        const ws = new Set(normTxt(src.t).split(" ").filter(x => x.length > 2)); if (!ws.size || !wd.size) continue;
        const comun = [...wd].filter(x => ws.has(x)).length, sc = comun / Math.max(wd.size, ws.size);
        if (sc >= 0.6 && (!mejor || sc > mejor.sc)) mejor = {sc, q, src, dst};
      }
      if (mejor) break;
    }
    const gap = 120;
    let x = 0;
    if (mejor) x = Math.max(0, pos[mejor.q].x + mejor.src.x + mejor.src.w / 2 - (mejor.dst.x + mejor.dst.w / 2));
    pos.push({x, y: H + gap}); H = H + gap + pg.h; W = Math.max(W, x + pg.w);
    if (mejor) enlaces.push({q: mejor.q, src: mejor.src, k, dst: mejor.dst});
  }
  Object.assign(v, {pos, enlaces, W, H, cache: {}});
}
function recorrido(v, fi) {          // cruza la llamada con las cajas del Visio
  if (v.cache[fi]) return v.cache[fi];
  const blocks = [];
  v.paginas.forEach((pg, pi) => pg.bloques.forEach(b => blocks.push({...b, pi, X: b.x + v.pos[pi].x, Y: b.y + v.pos[pi].y, up: b.t.toUpperCase(), cp: b.t.toUpperCase().replace(/\s+/g, ""), id: normId(b.t), nt: normTxt(b.t)})));
  const hits = new Map(), sin = [], decSin = [], rank = {sono: 0, paso: 1, elegida: 3, no: 3};
  const add = (b, ms, txt, kind, badge) => {
    let h = hits.get(b); if (!h) { h = {b, ev: [], kind, badges: []}; hits.set(b, h); }
    if (kind !== "sono") ultimo = b;
    h.ev.push({ms, txt}); if (rank[kind] > rank[h.kind]) h.kind = kind; if (badge && !h.badges.includes(badge)) h.badges.push(badge);
  };
  const porCodigo = c => { const re = new RegExp("(^|[^0-9])" + c + "(?![0-9])"); return blocks.filter(b => re.test(b.cp)); };
  const porNombre = n => { const id = normId(n), sin3 = id.replace(/^(UCM|DCM|UFC)/, ""); return id ? blocks.filter(b => b.id.includes(id) || (sin3.length > 8 && b.id.includes(sin3))) : []; };
  const ps = P.filter(p => p.f === fi);
  let ultimo = null;   // última caja del camino: si un nombre aparece varias veces, se elige la más cercana
  const masCerca = bs => { if (bs.length < 2 || !ultimo) return bs.slice(0, 1);
    const d = b => (b.pi === ultimo.pi ? 0 : 1e7) + Math.hypot(b.X + b.w / 2 - (ultimo.X + ultimo.w / 2), b.Y + b.h / 2 - (ultimo.Y + ultimo.h / 2));
    return [bs.slice().sort((a, b) => d(a) - d(b))[0]]; };
  const tieneModTransfer = ps.some(p => p.tipo === "modulo" && /TRANSFER/i.test(p.titulo));
  const ini = blocks.find(b => b.nt === "inicio"); if (ini) add(ini, F[fi].ini_ms, "Empieza el flujo", "paso");
  for (const p of ps) {
    if (p.tipo === "audio") {
      for (const a of p.audios || []) if (a.t === "prompt" && !/^P1402\d\d$/.test(a.codigo)) {   // "Marcá 1", "Marcá 2"... no
        const bs = porCodigo(a.codigo), op = p.titulo === "Opción de menú";
        bs.forEach(b => add(b, p.ms, `Sonó ${a.codigo}`, op ? "sono" : "paso"));
        if (!bs.length && !op) sin.push([p, `Audio ${a.codigo}`]);
      }
    } else if (p.tipo === "tecla") {
      const e = p.elegida && byId[p.elegida]; let lugar = [];
      if (e) for (const a of e.audios) if (a.t === "prompt" && !/^P1402\d\d$/.test(a.codigo)) lugar = lugar.concat(porCodigo(a.codigo));
      if (!lugar.length) for (const a of p.pidio || []) if (a.t === "prompt") lugar = lugar.concat(porCodigo(a.codigo));
      lugar.forEach(b => add(b, p.ms, `Marcó ${p.valor}`, "elegida", `Marcó ${p.valor}`));
      if (!lugar.length) sin.push([p, `Marcó ${p.valor}`]);
    } else if (p.tipo === "sinrespuesta") {
      const todas = blocks.filter(b => /no ingreso de opcion/.test(b.nt));
      let menu = [];
      for (const id of p.opciones || []) for (const a of byId[id].audios || []) if (a.t === "prompt" && !/^P1402\d\d$/.test(a.codigo)) menu = menu.concat(porCodigo(a.codigo));
      const no = [];
      if (menu.length) {
        const cx = menu.reduce((s, b) => s + b.X + b.w / 2, 0) / menu.length, cy = menu.reduce((s, b) => s + b.Y + b.h / 2, 0) / menu.length;
        const cerca = todas.filter(b => b.pi === menu[0].pi).sort((a, b) => Math.hypot(a.X + a.w / 2 - cx, a.Y + a.h / 2 - cy) - Math.hypot(b.X + b.w / 2 - cx, b.Y + b.h / 2 - cy))[0];
        if (cerca) no.push(cerca);
      } else if (todas.length) no.push(todas.filter(b => b.pi === 0)[0] || todas[0]);
      v.enlaces.forEach(e => { if (todas.includes(blocks.find(b => b.pi === e.k && b.x === e.dst.x && b.y === e.dst.y))) no.push(blocks.find(b => b.pi === e.k && b.x === e.dst.x && b.y === e.dst.y)); });
      no.forEach(b => add(b, p.ms, "No marcó nada", "no"));
      if (!no.length) sin.push([p, "No marcó nada"]);
    } else if (p.tipo === "marca") {
      const re = new RegExp("^" + p.titulo + "\\b"), bs = masCerca(blocks.filter(b => re.test(b.up.trim())));
      bs.forEach(b => add(b, p.ms, `Marca ${p.titulo}`, "paso"));
      if (!bs.length) sin.push([p, `Marca ${p.titulo}`]);
    } else if (p.tipo === "tarea") {
      const id = normId(p.titulo), bs = id.length > 3 ? masCerca(blocks.filter(b => b.id === id || b.id === "TAREA" + id)) : [];
      bs.forEach(b => add(b, p.ms, `Tarea ${p.titulo}`, "paso"));
    } else if (p.tipo === "transfer") {
      const bs = masCerca(porNombre(p.destino));
      bs.forEach(b => add(b, p.ms, `Transfiere a ${p.destino}`, "paso", "Transfiere"));
      if (!bs.length && p.destino && !tieneModTransfer) sin.push([p, `Transferencia a ${p.destino}`]);
    } else if (p.tipo === "decision" || p.tipo === "tabla") {
      const nombre = p.titulo || ""; if (!nombre || /^(decision|switch|data table lookup)$/i.test(nombre.trim())) continue;
      let mejor = 0, cand = [];
      for (const b of blocks) { const x = parecido(nombre, b) + (/\?/.test(b.t) ? 0.05 : 0); if (x > mejor + 1e-9) { mejor = x; cand = [b]; } else if (Math.abs(x - mejor) < 1e-9) cand.push(b); }
      const res = p.resultado || "";
      if (mejor >= 0.66) masCerca(cand).forEach(b => add(b, p.ms, `${p.tipo === "tabla" ? "Tabla" : "Decisión"} ${nombre}${res ? ": " + res : ""}`, "paso", res && p.tipo === "decision" ? res : ""));
      else decSin.push([p, `${nombre}${res ? " → " + res : ""}`]);
    } else if (p.tipo === "modulo" || p.tipo === "datos") {
      masCerca(porNombre(p.titulo)).forEach(b => add(b, p.ms, `${p.tipo === "modulo" ? "Módulo" : "Consulta"} ${p.titulo}`, "paso"));
      // destino final que recibe el módulo (por ejemplo, Common.input_next_flow)
      for (const [k, val] of p.detalle || []) if (/next_flow|targetflow|target_flow/i.test(k) && typeof val === "string" && val) {
        const bs = masCerca(porNombre(val));
        bs.forEach(b => add(b, p.ms + 1, `Va a ${val}`, "paso", "Destino"));
        if (!bs.length) sin.push([p, `Destino ${val}`]);
      }
    }
  }
  for (const h of hits.values()) {
    const n = h.ev.filter(e => e.txt === "No marcó nada").length;
    if (n) h.badges.push(n > 1 ? `No marcó (${n} veces)` : "No marcó");
  }
  const lista = [...hits.values()].map(h => ({...h, ms: Math.min(...h.ev.map(e => e.ms))})).sort((a, b) => a.ms - b.ms);
  let n = 0; lista.forEach(h => { if (h.kind !== "sono") h.n = ++n; });
  return v.cache[fi] = {lista, sin, decSin, numerados: lista.filter(h => h.n)};
}
const horaMs = ms => { const d = new Date(ms); return d.toLocaleTimeString("es-AR", {hour12: false}); };
function visioHTML() {
  const f = F[S.d3.flujo], v = VIS[f.nombre];
  if (VZ.cual !== S.d3.flujo + (v ? v.archivo : "")) { VZ.cual = S.d3.flujo + (v ? v.archivo : ""); VZ.zoom = null; VZ.paso = -1; }
  const otros = Object.keys(VIS);
  const chips = otros.length ? `<p class="nota">Visios cargados: ${otros.map(n => { const i = F.findIndex(g => g.nombre === n); return `<button class="v-chip" data-a="d3flujo" data-v="${i}">${esc(n.replace(/^UFC_AR_(INB_)?(MSV_)?/, ""))}</button>`; }).join(" ")}</p>` : "";
  if (!PDF_OK) return `<div class="v-vacio"><p>No se pudo cargar el lector de PDF de este informe.</p></div>`;
  if (!v) return `<div class="v-vacio"><p>Todavía no cargaste el Visio de <b>${esc(f.nombre)}</b>.</p>
    <button class="v-btn" data-a="vcargar">Cargar el PDF del Visio</button>
    <p class="nota">Podés elegir varios PDF a la vez o arrastrarlos a esta página. Cada uno se asigna al flujo por el nombre del archivo (por ejemplo, ${esc(f.nombre)}.pdf).</p>${chips}</div>`;
  const r = recorrido(v, S.d3.flujo), z = VZ.zoom || 0.3, tot = r.numerados.length;
  const otraPasada = F.map((g, i) => [g, i]).filter(([g, i]) => g.nombre === f.nombre && i !== S.d3.flujo);
  let h = `<div class="v-barra"><span><b>${esc(v.archivo)}</b>${v.paginas.length > 1 ? `, ${v.paginas.length} páginas unidas` : ""}</span>
   <span class="v-grupo"><button data-a="vzoom" data-v="-1" aria-label="Alejar" title="Ctrl −">−</button><button data-a="vzoom" data-v="0" title="Ctrl 0">Ajustar</button><span class="v-pct" title="Ctrl + / Ctrl − / Ctrl + rueda del mouse">${Math.round(z * 100)}%</span><button data-a="vzoom" data-v="1" aria-label="Acercar" title="Ctrl +">+</button></span>
   <span class="v-grupo"><button data-a="vpaso" data-v="-1">Paso anterior</button><span>${VZ.paso >= 0 ? `Paso ${VZ.paso + 1} de ${tot}` : `${tot} pasos`}</span><button data-a="vpaso" data-v="1">Paso siguiente</button></span>
   <span class="v-ley"><i class="l-paso"></i>Pasó <i class="l-eleg"></i>Marcó acá <i class="l-sono"></i>Sonó como opción <i class="l-no"></i>No marcó</span>
   <span class="v-grupo"><button data-a="vcargar">Cambiar PDF</button><button data-a="vquitar">Quitar</button></span></div>`;
  if (otraPasada.length) h += `<p class="nota">Este flujo corrió más de una vez en la llamada. Estás viendo la pasada ${S.d3.flujo + 1}; ${otraPasada.map(([g, i]) => `<button class="v-chip" data-a="d3flujo" data-v="${i}">ver la pasada ${i + 1}</button>`).join(" ")}</p>`;
  let lienzo = v.paginas.map((pg, i) => `<img src="${pg.url}" style="left:${v.pos[i].x}px;top:${v.pos[i].y}px;width:${pg.w}px;height:${pg.h}px" alt="Página ${i + 1} del Visio">` +
    (i ? `<div class="v-cap" style="left:${v.pos[i].x}px;top:${v.pos[i].y - 8}px">Página ${i + 1}${pg.titulo ? ": " + esc(pg.titulo) : ""}</div>` : "")).join("");
  lienzo += `<svg width="${v.W}" height="${v.H}" viewBox="0 0 ${v.W} ${v.H}">${v.enlaces.map(e => {
    const usada = r.lista.find(x => x.kind === "no" && x.b.pi === e.q && normTxt(x.b.t) === normTxt(e.src.t));
    const src = usada ? usada.b : e.src;
    const a = {x: v.pos[e.q].x + src.x + src.w / 2, y: v.pos[e.q].y + src.y + src.h + 14};
    const b = {x: v.pos[e.k].x + e.dst.x + e.dst.w / 2, y: v.pos[e.k].y + e.dst.y - 14};
    return `<path d="M${a.x},${a.y} C${a.x},${(a.y + b.y) / 2} ${b.x},${(a.y + b.y) / 2} ${b.x},${b.y}" fill="none" stroke="#3d5a99" stroke-width="${4 / z}" stroke-dasharray="${14 / z} ${9 / z}"/><circle cx="${b.x}" cy="${b.y}" r="${7 / z}" fill="#3d5a99"/>`;
  }).join("")}</svg>`;
  lienzo += r.lista.map((x, i) => { const b = x.b, pad = Math.max(6, b.h * 0.25);
    return `<div class="vh ${x.kind} ${x.n && r.numerados[VZ.paso] === x ? "act" : ""}" data-a="vhit" data-v="${i}" style="left:${b.X - pad}px;top:${b.Y - pad}px;width:${b.w + pad * 2}px;height:${b.h + pad * 2}px" title="${esc(x.ev.map(e => horaMs(e.ms) + " " + e.txt).join("\n"))}">${x.n ? `<span class="num">${x.n}</span>` : ""}${x.badges.length ? `<span class="badge">${esc(x.badges.join(", "))}</span>` : ""}</div>`; }).join("");
  h += `<div class="v-cuerpo"><div class="v-marco"><div class="v-escala" style="width:${v.W * z}px;height:${v.H * z}px"><div class="v-lienzo" style="width:${v.W}px;height:${v.H}px;transform:scale(${z});--z:${z}">${lienzo}</div></div></div>
   <aside class="v-lado"><h4>Camino en el Visio</h4><ol>${r.numerados.map((x, i) => `<li class="${r.numerados[VZ.paso] === x ? "act" : ""} ${x.kind}"><button data-a="vir" data-v="${i}"><b>${x.n}.</b> ${esc(horaMs(x.ms))} ${esc([...new Set(x.ev.map(e => e.txt))].join(", "))}</button></li>`).join("") || "<li>No encontré cajas que coincidan.</li>"}</ol>
   ${r.sin.length ? `<h4>No aparece en el Visio</h4><p class="nota">Pasó en la llamada pero no encontré su caja. Puede ser una diferencia entre el Visio y el flujo.</p><ul>${r.sin.map(([p, t]) => `<li><button data-a="vsin" data-v="${p.id}">${esc(p.hora)} ${esc(t)}</button></li>`).join("")}</ul>` : ""}
   ${r.decSin.length ? `<details class="v-dec"><summary>Decisiones sin caja en el Visio (${r.decSin.length})</summary><p class="nota">Nombre que tiene la decisión en Architect y por dónde salió. Si una debería estar marcada, pasame su nombre y el texto del rombo.</p><ul>${r.decSin.map(([p, t]) => `<li><button data-a="vsin" data-v="${p.id}">${esc(p.hora)} ${esc(t)}</button></li>`).join("")}</ul></details>` : ""}</aside></div>${chips}`;
  return h;
}
function aplicarZoom(centro) {
  const marco = raiz.querySelector(".v-marco"), v = VIS[F[S.d3.flujo].nombre]; if (!marco || !v) return;
  const esc0 = raiz.querySelector(".v-escala"), l = raiz.querySelector(".v-lienzo");
  if (!VZ.zoom) VZ.zoom = Math.min(1, (marco.clientWidth - 24) / v.W);
  const ax = centro && centro.x != null ? centro.x : marco.clientWidth / 2, ay = centro && centro.y != null ? centro.y : marco.clientHeight / 2;
  const z = VZ.zoom, cx = centro ? (marco.scrollLeft + ax) / centro.z : null, cy = centro ? (marco.scrollTop + ay) / centro.z : null;
  esc0.style.width = v.W * z + "px"; esc0.style.height = v.H * z + "px"; l.style.transform = `scale(${z})`; l.style.setProperty("--z", z);
  l.querySelectorAll("path").forEach(p => { p.setAttribute("stroke-width", 4 / z); p.setAttribute("stroke-dasharray", `${14 / z} ${9 / z}`); });
  l.querySelectorAll("circle").forEach(c => c.setAttribute("r", 7 / z));
  if (centro) { marco.scrollLeft = cx * z - ax; marco.scrollTop = cy * z - ay; }
  const pct = raiz.querySelector(".v-pct"); if (pct) pct.textContent = Math.round(z * 100) + "%";
}
function zoomMapa(factor, x, y) {   // factor 0 = ajustar a la ventana
  const old = VZ.zoom;
  if (!factor) { VZ.zoom = null; aplicarZoom(); return; }
  VZ.zoom = Math.min(4, Math.max(0.08, old * factor));
  if (VZ.zoom !== old) aplicarZoom({z: old, x, y});
}
function irAPaso() {
  const v = VIS[F[S.d3.flujo].nombre], marco = raiz.querySelector(".v-marco"); if (!v || !marco || VZ.paso < 0) return;
  const r = recorrido(v, S.d3.flujo), x = r.numerados[VZ.paso]; if (!x) return;
  if (VZ.zoom < 0.55) { VZ.zoom = 0.75; aplicarZoom(); }
  const z = VZ.zoom; marco.scrollTo({left: (x.b.X + x.b.w / 2) * z - marco.clientWidth / 2, top: (x.b.Y + x.b.h / 2) * z - marco.clientHeight / 2, behavior: "smooth"});
  const li = raiz.querySelector(".v-lado li.act"); if (li) li.scrollIntoView({block: "nearest"});
}
async function cargarArchivos(files) {
  if (!PDF_OK) { avisar("No se pudo cargar el lector de PDF"); return; }
  let ultimo = null;
  for (const file of files) {
    if (!/\.pdf$/i.test(file.name)) continue;
    avisar(`Leyendo ${file.name}…`, true);
    try {
      const paginas = await leerPdf(await file.arrayBuffer());
      const idArch = normId(file.name);
      // el flujo sale del nombre del archivo; si no lo dice, va al flujo que estás mirando
      const nombre = [...new Set(F.map(g => g.nombre))].sort((a, b) => b.length - a.length).find(n => idArch.includes(normId(n))) || F[S.d3.flujo].nombre;
      const v = {archivo: file.name, paginas}; armar(v);
      if (VIS[nombre]) VIS[nombre].paginas.forEach(p => URL.revokeObjectURL(p.url));
      VIS[nombre] = v; ultimo = nombre;
    } catch (e) { avisar(`No pude leer ${file.name}: ${e.message || e}`); console.error(e); }
  }
  if (ultimo) {
    if (F[S.d3.flujo].nombre !== ultimo) S.d3.flujo = F.findIndex(g => g.nombre === ultimo);
    S.d3.tab = "visio"; VZ.zoom = null; VZ.paso = -1; render(); avisar(`Visio de ${ultimo.replace(/^UFC_AR_(INB_)?(MSV_)?/, "")} cargado`);
  }
}
function avisar(t, fijo) { const a = document.getElementById("aviso"); a.textContent = t; a.classList.add("ver"); clearTimeout(avisar.t); if (!fijo) avisar.t = setTimeout(() => a.classList.remove("ver"), 2600); }
const vfile = document.getElementById("vfile");
vfile.addEventListener("change", () => { cargarArchivos([...vfile.files]); vfile.value = ""; });
document.addEventListener("dragover", e => { if ([...(e.dataTransfer.items || [])].some(i => i.kind === "file")) e.preventDefault(); });
document.addEventListener("drop", e => { const fs = [...(e.dataTransfer.files || [])].filter(f => /\.pdf$/i.test(f.name)); if (fs.length) { e.preventDefault(); cargarArchivos(fs); } });
document.addEventListener("click", e => {
  const b = e.target.closest("[data-a]"); if (!b) return; const a = b.dataset.a, v = +b.dataset.v;
  if (a === "vcargar") { vfile.click(); return; }
  if (!a.startsWith("v") || a === "vcargar") return;
  e.stopImmediatePropagation();
  const vi = VIS[F[S.d3.flujo].nombre];
  if (a === "vquitar") { if (vi) vi.paginas.forEach(p => URL.revokeObjectURL(p.url)); delete VIS[F[S.d3.flujo].nombre]; VZ.paso = -1; render(); return; }
  if (!vi) return;
  const r = recorrido(vi, S.d3.flujo);
  if (a === "vzoom") { zoomMapa(v === 0 ? 0 : v > 0 ? 1.25 : 1 / 1.25); return; }
  if (a === "vpaso") { const n = r.numerados.length; if (!n) return; VZ.paso = VZ.paso < 0 ? (v > 0 ? 0 : n - 1) : (VZ.paso + v + n) % n; render(); irAPaso(); return; }
  if (a === "vir") { VZ.paso = v; render(); irAPaso(); return; }
  if (a === "vhit") { const x = r.lista[v]; if (x && x.n) { VZ.paso = r.numerados.indexOf(x); render(); irAPaso(); } return; }
  if (a === "vsin") { ir("p" + v); return; }
}, true);
(function atajosZoom() {   // con el Visio a la vista, el zoom del navegador se reemplaza por el del mapa
  const marcoVisible = () => { const m = raiz.querySelector(".v-marco"); if (!m) return null; const r = m.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight ? m : null; };
  window.addEventListener("keydown", e => {
    if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
    const k = e.key, c = e.code;
    const mas = k === "+" || k === "=" || c === "NumpadAdd", menos = k === "-" || k === "_" || c === "NumpadSubtract", cero = k === "0" || c === "Numpad0";
    if (!(mas || menos || cero) || !marcoVisible()) return;
    e.preventDefault(); e.stopPropagation();
    zoomMapa(cero ? 0 : mas ? 1.25 : 1 / 1.25);
  }, {capture: true});
  window.addEventListener("wheel", e => {
    if (!e.ctrlKey && !e.metaKey) return;
    const m = marcoVisible(); if (!m) return;
    e.preventDefault();                                   // frena el zoom de la página
    const r = m.getBoundingClientRect(), dentro = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
    const d = e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1);
    const factor = Math.exp(-Math.max(-120, Math.min(120, d)) * 0.0022);
    zoomMapa(factor, dentro ? e.clientX - r.left : undefined, dentro ? e.clientY - r.top : undefined);  // acerca hacia el puntero
  }, {passive: false, capture: true});
})();
(function arrastrar() {   // mover el diagrama arrastrando con el mouse
  let s = null;
  document.addEventListener("mousedown", e => { const m = e.target.closest(".v-marco"); if (!m || e.target.closest(".vh")) return; s = {m, x: e.clientX, y: e.clientY, l: m.scrollLeft, t: m.scrollTop}; m.classList.add("mov"); e.preventDefault(); });
  document.addEventListener("mousemove", e => { if (!s) return; s.m.scrollLeft = s.l - (e.clientX - s.x); s.m.scrollTop = s.t - (e.clientY - s.y); });
  document.addEventListener("mouseup", () => { if (s) s.m.classList.remove("mov"); s = null; });
})();
(async function cargarEmbebidos() {   // Visios que el script encontró en la carpeta "visios"
  const emb = __VISIOS_JSON__;
  if (!emb.length || !PDF_OK) return;
  const files = emb.map(x => ({name: x.archivo, arrayBuffer: async () => Uint8Array.from(atob(x.b64), c => c.charCodeAt(0)).buffer}));
  const tab = S.d3.tab, fl = S.d3.flujo;
  await cargarArchivos(files);
  S.d3.tab = tab; S.d3.flujo = fl; render();
})();

const EX = __EXTRAS__ || {};
// Guía: «📖 Guía» → tocás un bloque y explica qué es; sin elegir ninguno, recorre bloque por bloque.
function tipoFlujo(f) {
  const t = String(f.tipo || "").toLowerCase(), n = f.nombre || "";
  if (/inboundshortmessage|inboundemail|inboundchat/.test(t) || /^InWA|inbound.*(wa|msg|mensaj)/i.test(n)) return "inmsg";
  if (/bot/.test(t) || /bot/i.test(n)) return "bot";
  if (/commonmodule/.test(t)) return "modulo";
  if (/workflow/.test(t)) return "workflow";
  if (/inqueue/.test(t)) return "cola";
  return EX.tipo === "Llamada" || /inboundcall/.test(t) || /INB/.test(n) ? "incall" : "otro";
}
const TIPOS_FLUJO = {
  inmsg: "Es un <b>Inbound Message Flow</b>: el flujo de entrada de los mensajes (WhatsApp). Recibe el primer mensaje del cliente, prepara datos (consultas, Data Actions, variables) y deriva: al bot, a una cola o a otro flujo. Casi no «habla» con el cliente, por eso suele tener las columnas de audio y teclas vacías y todo en «Lo que hizo el sistema».",
  bot: "Es un <b>flujo de bot</b> (Bot Flow / Digital Bot): el que conversa con el cliente, muestra menús y entiende lo que escribe. En WhatsApp sus opciones quedan en «Recorrido del bot».",
  modulo: "Es un <b>módulo común</b>: un pedazo de lógica reutilizable que llaman otros flujos.",
  workflow: "Es un <b>Workflow</b>: corre en segundo plano, sin hablar con el cliente (por ejemplo, registrar datos).",
  cola: "Es un <b>In-Queue flow</b>: lo que escucha el cliente mientras espera en una cola.",
  incall: "Es un <b>Inbound Call Flow</b> (IVR): atiende la llamada, reproduce audios, pide teclas y decide a dónde derivar.",
  otro: "Es un flujo de Architect.",
};
const BLOQUES = [
  ["#q", "Buscador", () => "Busca en <b>toda</b> la conversación a la vez: teclas, códigos y textos de prompts, variables, marcas, datos del participante y nombres de flujos. También se abre con <b>Ctrl+F</b>. Al tocar un resultado te lleva al flujo y a la pestaña donde está."],
  ["#guia", "Guía", () => "Este modo. Tocá cualquier bloque para ver qué es, o «Recorrer bloque por bloque». Para salir: <b>Esc</b> o «Salir»."],
  ['[data-a="vcargar"]', "Cargar Visio (PDF)", () => "Cargás el diagrama del flujo exportado de Visio en PDF. El informe lo muestra en la pestaña <b>Visio</b> y marca en verde el camino que siguió esta conversación (incluidos los rombos de decisión). Zoom con Ctrl+rueda o Ctrl + / −."],
  ["#copiar", "Copiar resumen", () => "Copia un resumen en texto (flujos, teclas, resultado, problemas) para pegarlo en un ticket, mail o chat."],
  ["#tel", "Llamadas", () => "Abre el panel de llamadas a la derecha. «Llamar» vuelve a llamar al número de esta llamada desde tu teléfono de Genesys y marca las mismas teclas con los mismos tiempos (si destildás «Marcar solas», avanzás vos con «Ingresá el próximo número»). Se escucha en el informe; también tiene teclado, Cortar y «Analizar esta llamada». Necesita el analizador abierto."],
  ["#genesys", "Abrir en Genesys", () => "Abre esta misma interacción en Genesys Cloud (la pantalla de la interacción en Analytics)."],
  ["#audio .msj-caja > section:first-child", "Conversación", () => "La transcripción del chat, en orden: <b>verde</b> lo que escribió el cliente, <b>violeta</b> lo que mandó el bot, y si hubo agente, sus mensajes. «(adjunto)» es una imagen, archivo o menú desplegable. Sale de la transcripción que guarda Genesys de la conversación de mensajes."],
  ["#audio .msj-caja > section:nth-child(2)", "Recorrido del bot", () => "La traza que deja el propio bot: cada vez que el cliente pasa por una opción del menú, el flujo guarda un dato del participante <code>IVR-REPORT|flujo|paso|fecha = código</code>. Acá se ordenan por hora: hora, código de la opción (O, A, A.1.1…) y flujo · número de paso. Si el paso vuelve a 1, el bot arrancó de nuevo el menú. El significado de cada código lo define quien armó el bot."],
  ["#audio:not(:has(.msj-caja))", "Grabación", () => "El audio de la llamada con su forma de onda. Arriba, las teclas marcadas en el momento en que se marcaron; abajo, la franja de flujos (en qué flujo estaba en cada segundo). Tocá la onda o una tecla para ir a ese momento; «x1» cambia la velocidad y «Bajar» descarga el MP3."],
  [".titulo", "Resultado", () => "Cómo terminó la conversación (el último «salida» de los flujos, por ejemplo FLOW_DISCONNECT o FLOW_EXIT), fecha y hora de inicio y fin, duración, ANI (quién llamó o escribió), External Tag, cantidad de teclas y de problemas detectados (errores o avisos de los flujos)."],
  [".ruta", "Flujos por los que pasó", () => "Todos los flujos que corrieron, en orden y con cuánto duró cada uno. Tocá uno para ver su detalle abajo. En mensajes, el primero suele ser el <b>Inbound Message Flow</b> (InWA…), que recibe el WhatsApp y deriva al bot; si aparece de nuevo es porque el cliente volvió a escribir o el bot lo devolvió."],
  [".tira", "Línea de tiempo", () => "Las teclas marcadas y los módulos comunes ubicados según el momento de cada flujo. Tocá un módulo para filtrar lo que pasó adentro de él."],
  [".pest", "Pestañas", () => "<b>Este flujo</b>: qué escuchó, marcó e hizo el sistema en el flujo elegido. <b>Visio</b>: el diagrama con el camino marcado. <b>Variables</b>: todas las variables con su valor (en verde las que cambiaron). <b>Marcas</b>: los puntos de control que dejó el flujo. <b>Datos del participante</b>: lo que se guardó o leyó como Participant Data. <b>Pasos técnicos</b>: cada bloque ejecutado, uno por uno. <b>Sobre estos datos</b>: de dónde sale todo y qué no se pudo leer."],
  [".det-b", "Details", () => "Abre en una ventana flotante los datos de la interacción como en Genesys: métricas, participantes y por qué se cortó cada uno, Participant Data y la grabación. Se puede mover y cambiar de tamaño."],
  [".arq", "Ir a Architect", () => "Abre en una ventana el <b>Replay</b> de esta ejecución del flujo en Architect, para seguirla bloque por bloque en el diseñador."],
  [".cabflujo", "Flujo elegido", () => { const f = F[S.d3.flujo]; return `<b>${esc(f.nombre)}</b>: ${TIPOS_FLUJO[tipoFlujo(f)]}<br>Muestra hora de inicio y fin, la versión publicada que corrió, el nivel de registro (si no es «all» puede faltar detalle) y cómo salió: a qué flujo pasó o si ahí se cortó.`; }],
  [".cols > div:nth-child(1)", esMsj() ? "Conversación en esta etapa" : "Lo que escuchó", () => esMsj() ? "Los mensajes del cliente y del bot que se mandaron mientras corría este flujo. En el Inbound Message Flow (InWA…) no hay charla: ahí se avisa a qué bot pasó." : "Los audios (prompts) que se reprodujeron en este flujo, con su código y el texto. En un flujo de mensajes o en un Inbound Message Flow suele estar vacío, porque no hay audio."],
  [".cols > div:nth-child(2)", esMsj() ? "Opciones del bot" : "Lo que marcó", () => esMsj() ? "Las opciones del menú por las que pasó el cliente en esta etapa (la traza IVR-REPORT del bot): hora, código y número de paso." : "Las teclas que ingresó el cliente, qué audio estaba escuchando y cuánto tardó. «Sin respuesta» es cuando no marcó nada a tiempo."],
  [".cols > div:nth-child(3)", "Lo que hizo el sistema", () => "Todo lo que hizo el flujo sin hablar con el cliente: entrar a módulos, Data Actions (con OK o error), decisiones, tablas, cambios de variables, transferencias. En un <b>Inbound Message Flow</b> es la parte principal: ahí se ve qué consultó y a dónde derivó."],
  ["#tel-panel", "Panel de llamadas", () => "Número, estado en vivo, Llamar o Cortar, «Ingresá el próximo número» (marca ya la que seguía, para saltear un audio), la lista de teclas, el teclado para marcar a mano y el estado del audio 🎧."],
];
const GUIA = { on: false, i: -1, lista: [] };
function bloquesVisibles() {
  return BLOQUES.map(([sel, tit, txt]) => ({ el: document.querySelector(sel), tit, txt })).filter(b => b.el && b.el.getClientRects().length && !b.el.closest("[hidden]"));
}
function guiaCaja() {
  let c = document.getElementById("guia-caja");
  if (!c) {
    c = document.createElement("div"); c.id = "guia-caja"; c.setAttribute("role", "dialog"); c.setAttribute("aria-live", "polite");
    document.body.appendChild(c);
    const bar = document.createElement("div"); bar.id = "guia-bar";
    bar.innerHTML = `<span>📖 Modo guía: tocá un bloque para ver qué es.</span><button data-g="todo">Recorrer bloque por bloque</button><button data-g="salir">Salir</button>`;
    document.body.appendChild(bar);
    const acc = e => { const b = e.target.closest("[data-g]"); if (!b) return; e.stopPropagation(); const g = b.dataset.g;
      if (g === "salir") guiaModo(false); else if (g === "todo") guiaMostrar(0); else if (g === "sig") guiaMostrar(GUIA.i + 1); else if (g === "ant") guiaMostrar(GUIA.i - 1); };
    c.addEventListener("click", acc); bar.addEventListener("click", acc);
  }
  return c;
}
function guiaModo(on) {
  GUIA.on = on; document.body.classList.toggle("guia-on", on);
  document.getElementById("guia").setAttribute("aria-pressed", on);
  guiaCaja();
  document.querySelectorAll(".guia-foco").forEach(x => x.classList.remove("guia-foco"));
  document.getElementById("guia-caja").hidden = true; GUIA.i = -1;
}
function guiaMostrar(i) {
  GUIA.lista = bloquesVisibles();
  if (i < 0 || i >= GUIA.lista.length) { if (i >= GUIA.lista.length) guiaModo(false); return; }
  GUIA.i = i;
  const b = GUIA.lista[i], c = guiaCaja();
  document.querySelectorAll(".guia-foco").forEach(x => x.classList.remove("guia-foco"));
  b.el.classList.add("guia-foco");
  b.el.scrollIntoView({ block: "center", behavior: "instant" });
  c.innerHTML = `<small>${i + 1} de ${GUIA.lista.length}</small><h4>${esc(b.tit)}</h4><p>${b.txt()}</p>
    <div class="guia-nav"><button data-g="ant" ${i ? "" : "disabled"}>◀ Anterior</button><button data-g="sig" class="principal">${i + 1 < GUIA.lista.length ? "Siguiente ▶" : "Terminar"}</button><button data-g="salir">Salir</button></div>`;
  c.hidden = false;
  const r = b.el.getBoundingClientRect(), w = c.offsetWidth, h = c.offsetHeight, m = 12;
  let top = r.bottom + m, left = Math.min(Math.max(m, r.left), innerWidth - w - m);
  if (top + h > innerHeight - m) top = r.top - h - m;            // no entra abajo: arriba
  if (top < m) { top = Math.max(m, Math.min(innerHeight - h - m, r.top + m)); left = r.right + m + w < innerWidth ? r.right + m : Math.max(m, r.left - w - m); }
  c.style.top = top + "px"; c.style.left = left + "px";
  c.querySelector('[data-g="sig"]').focus({ preventScroll: true });
}
document.getElementById("guia").addEventListener("click", e => { e.stopPropagation(); guiaModo(!GUIA.on); });
document.addEventListener("click", e => {            // en modo guía un click explica el bloque en vez de usarlo
  if (!GUIA.on || e.target.closest("#guia-caja,#guia-bar,#guia")) return;
  e.preventDefault(); e.stopPropagation();
  const lista = bloquesVisibles();
  const cands = lista.map((b, k) => [b, k]).filter(([b]) => b.el.contains(e.target)).sort((a, b2) => a[0].el.contains(b2[0].el) ? 1 : -1);
  guiaMostrar(cands.length ? cands[0][1] : 0);
}, true);
document.addEventListener("keydown", e => { if (GUIA.on && e.key === "Escape") { e.stopPropagation(); guiaModo(false); } }, true);

// Panel de llamadas: el analizador (ejecutar.bat) llama desde el teléfono de Genesys del usuario y marca las teclas.
// Genesys no deja meter su pantalla en otra página ni tocar sus botones desde afuera, así que el panel es propio.
const NUM_LLAMADO = (() => { if (L.numero_llamado) return String(L.numero_llamado).replace(/^tel:/, "");
  for (const pp of (EX.detalle && EX.detalle.participants) || []) for (const se of pp.sessions || []) if (se.mediaType === "voice" && se.dnis) return String(se.dnis).replace(/^tel:/, "").split(";")[0];
  return ""; })();
const LOCAL = "http://localhost:8765";   // mismo origen que la redirect URI del OAuth: Genesys solo acepta llamadas del navegador desde ese origen (CORS)
const TECLAS = P.filter(p => p.tipo === "tecla" && p.valor).map(p => ({ t: Math.max(0, p.ms - F[0].ini_ms), d: p.valor, pidio: audTxt(p.pidio).slice(0, 200) }));
const TEL = { abierto: false, timer: 0, est: null, sinServidor: false, editando: null };
function copiarTexto(t) { const viejo = () => { const x = document.createElement("textarea"); x.value = t; document.body.appendChild(x); x.select(); document.execCommand("copy"); x.remove(); };
  try { navigator.clipboard.writeText(t).catch(viejo); } catch (e) { viejo(); } }
async function telPedir(ruta, cuerpo) {
  const r = await fetch(LOCAL + ruta, cuerpo === undefined ? { cache: "no-store" } : { method: "POST", headers: { "Content-Type": "text/plain" }, body: JSON.stringify(cuerpo) });
  return r.json();
}
async function telOrden(ruta, cuerpo) {
  try { const j = await telPedir(ruta, cuerpo || {}); if (!j.ok) avisarTel(j.error || "No se pudo."); }
  catch (e) { TEL.sinServidor = true; pintarTel(); }
  telConsultar();
}
function avisarTel(t) { const a = document.getElementById("aviso"); a.textContent = t; a.classList.add("ver"); setTimeout(() => a.classList.remove("ver"), 6000); }
async function telConsultar() {
  clearTimeout(TEL.timer);
  if (!TEL.abierto) return;
  try { TEL.est = await telPedir("/estado"); TEL.sinServidor = false; } catch (e) { TEL.sinServidor = true; }
  pintarTel();
  TEL.timer = setTimeout(telConsultar, TEL.est && ["login", "llamando", "en_curso"].includes(TEL.est.fase) ? 400 : 1500);
}
function abrirTel(abrir) {
  TEL.abierto = abrir;
  document.body.classList.toggle("con-tel", abrir);
  document.getElementById("tel").setAttribute("aria-pressed", abrir);
  if (abrir) { pintarTel(); telConsultar(); } else clearTimeout(TEL.timer);
}
// Audio en esta página: el kit WebRTC de Genesys atiende la llamada acá. Necesita que el informe lo sirva el analizador
// (http://localhost:8765), porque abierto como archivo el navegador no deja usar el micrófono ni pedir el token.
const SERVIDO = location.origin === LOCAL || location.origin === "http://localhost:8765";
const AUDIO = { sdk: null, estado: SERVIDO ? "apagado" : "archivo", msg: "", el: null };
function cargarScript(src) { return new Promise((ok, mal) => { const x = document.createElement("script"); x.src = src; x.onload = ok; x.onerror = () => mal(new Error("no se pudo cargar " + src)); document.head.appendChild(x); }); }
async function iniciarAudio() {
  if (!SERVIDO) return false;
  const pintar = (estado, msg) => { AUDIO.estado = estado; AUDIO.msg = msg || ""; if (TEL.abierto) pintarTel(); };
  try {
    pintar("conectando", "Si el navegador lo pide, permití el micrófono.");
    const t = await (await fetch("/token", { cache: "no-store" })).json();
    if (!t.ok) throw new Error(t.error || "sin token");
    if (AUDIO.sdk) { AUDIO.sdk.setAccessToken(t.token); pintar("listo"); return true; }
    if (!window.GenesysCloudWebrtcSdk) await cargarScript("/vendor/genesys-cloud-webrtc-sdk.bundle.min.js");
    AUDIO.el = AUDIO.el || Object.assign(document.body.appendChild(document.createElement("audio")), { autoplay: true });
    const Sdk = window.GenesysCloudWebrtcSdk.GenesysCloudWebrtcSdk || window.GenesysCloudWebrtcSdk.default;
    const sdk = new Sdk({ accessToken: t.token, environment: t.region, allowedSessionTypes: ["softphone"], logLevel: "warn",
                          optOutOfTelemetry: true, defaults: { audioElement: AUDIO.el } });
    sdk.on("sdkError", e => pintar("error", (e && (e.message || e.type)) || "error del audio"));
    sdk.on("sessionStarted", () => pintar("en_llamada", "Escuchando la llamada acá."));
    sdk.on("sessionEnded", () => pintar("listo"));
    try {   // si Genesys no contesta, se llama igual (sin audio acá) en vez de quedar esperando
      await Promise.race([sdk.initialize(), new Promise((_, mal) => setTimeout(() => mal(new Error("Genesys no respondió en 15 s")), 15000))]);
    } catch (e) { try { sdk.destroy(); } catch (x) {} throw e; }
    AUDIO.sdk = sdk;
    const st = sdk.station;
    if (st && st.type && st.type !== "inin_webrtc_softphone") pintar("error", "Tu teléfono en Genesys no es WebRTC: elegí el WebRTC phone en Calls ⚙ para escuchar acá.");
    else pintar("listo", "Cerrá las pestañas de Genesys: si no, la llamada puede atenderla esa pestaña en vez de esta.");
    return true;
  } catch (e) { pintar("error", "No se pudo conectar el audio (" + (e.message || e) + "). La llamada sale igual: escuchala en Genesys."); return false; }
}
// número desde el que sale la llamada (callerId); se recuerda en este navegador
function aniActual() { const x = document.querySelector("#tel-panel .tel-ani"); return (x ? x.value : leerAni()).trim(); }
function leerAni() { try { return localStorage.getItem("tel-ani") || ""; } catch (e) { return ""; } }
function guardarAni(v) { try { localStorage.setItem("tel-ani", v); } catch (e) {} }
// lista de teclas: se edita en línea (valor y momento), se agregan o se borran antes de llamar
function enfocarEdicion() { const x = document.querySelector("#tel-panel .ed-d"); if (x) { x.focus(); x.select(); } }
function leerTiempo(v) {   // "1:05", "65" o "65s" → ms
  const m = String(v).trim().replace(/s$/i, "").match(/^(?:(\d+):)?(\d+(?:[.,]\d+)?)$/);
  return m ? Math.round(((+m[1] || 0) * 60 + parseFloat(m[2].replace(",", "."))) * 1000) : null;
}
function guardarEdicion() {
  const caja = document.getElementById("tel-panel"), k = TECLAS[TEL.editando]; if (!k) return;
  const d = caja.querySelector(".ed-d").value.replace(/[^0-9*#]/g, ""), t = leerTiempo(caja.querySelector(".ed-t").value);
  if (!d) return avisarTel("Poné qué marcar: números, * o #.");
  if (t === null) return avisarTel("El tiempo va como 0:15 (minutos:segundos) o en segundos.");
  k.d = d; k.t = t; TEL.editando = null;
  TECLAS.sort((a, b) => a.t - b.t);
  pintarTel(true);
}
async function repetirLlamada() {
  const n = (document.querySelector("#tel-panel .tel-num") || {}).value || NUM_LLAMADO;
  if (!n) return avisarTel("Poné el número al que querés llamar.");
  TEL.cargando = true; TEL.pct = 0; pintarTel();
  // shortcut: % estimado por tiempo (Genesys no informa avance); sube rápido y frena antes de 95 hasta que sale la llamada
  const reloj = setInterval(() => { TEL.pct += (95 - TEL.pct) * 0.06; const x = document.querySelector("#tel-panel .pct"); if (x) x.textContent = Math.floor(TEL.pct) + "%"; }, 200);
  try {
  const auto = (document.querySelector("#tel-panel .tel-auto") || { checked: true }).checked;
  if (!SERVIDO) {   // se reabre el informe desde el analizador para poder escuchar
    try { await telPedir("/estado"); } catch (e) { TEL.sinServidor = true; return pintarTel(); }
    location.href = `${LOCAL}/informe/${encodeURIComponent(decodeURIComponent(location.pathname.split("/").pop()))}#llamar=${encodeURIComponent(n.trim())}&auto=${auto ? 1 : 0}&ani=${encodeURIComponent(aniActual())}&k=${encodeURIComponent(JSON.stringify(TECLAS.map(t => [t.t, t.d, (t.pidio || "").slice(0, 80)])))}`;
    return;
  }
  await iniciarAudio();   // el audio tiene que estar listo antes de que salga la llamada
  TEL.pct = Math.max(TEL.pct, 80);
  await telOrden("/repetir", { numero: n.trim(), ani: aniActual(), teclas: TECLAS, auto });
  } finally { clearInterval(reloj); TEL.cargando = false; pintarTel(); }
}
if (SERVIDO && location.hash.startsWith("#llamar=")) {
  const q = new URLSearchParams(location.hash.slice(1)); history.replaceState(null, "", location.pathname);
  try { const k = JSON.parse(q.get("k") || "null"); if (Array.isArray(k)) TECLAS.splice(0, TECLAS.length, ...k.map(([t, d, pidio]) => ({ t: +t || 0, d: String(d), pidio: pidio || "" }))); } catch (e) {}   // teclas editadas antes de reabrir
  setTimeout(async () => { abrirTel(true); await telConsultar(); const num = document.querySelector("#tel-panel .tel-num"), au = document.querySelector("#tel-panel .tel-auto");
    if (num) num.value = q.get("llamar"); if (au) au.checked = q.get("auto") !== "0";
    if (q.get("ani") !== null) { guardarAni(q.get("ani")); const an = document.querySelector("#tel-panel .tel-ani"); if (an) an.value = q.get("ani"); }
    repetirLlamada(); }, 300);
}
function pintarTel(forzar) {
  let caja = document.getElementById("tel-panel");
  if (!caja) {
    caja = document.createElement("aside"); caja.id = "tel-panel"; caja.setAttribute("aria-label", "Llamadas");
    document.body.appendChild(caja);
    // pointerdown: el panel se redibuja seguido y un click podría caer entre dos dibujos; click queda para el teclado
    const accion = e => {
      if (e.type === "click" && e.detail !== 0) return;
      const b = e.target.closest("[data-t]"); if (!b || b.disabled) return;
      if (e.type === "pointerdown") e.preventDefault();
      const t = b.dataset.t;
      if (t === "cerrar") abrirTel(false);
      else if (t === "llamar") repetirLlamada();
      else if (t === "cortar") telOrden("/cortar");
      else if (t === "siguiente") telOrden("/siguiente");
      else if (t === "pausa") { const auto = !(TEL.est && TEL.est.auto); const c = caja.querySelector(".tel-auto"); if (c) c.checked = auto; telOrden("/auto", { auto }); }
      else if (t === "tecla") telOrden("/tecla", { d: b.dataset.v });
      else if (t === "editar") { TEL.editando = +b.dataset.i; pintarTel(true); enfocarEdicion(); }
      else if (t === "ok-ed") guardarEdicion();
      else if (t === "cancelar-ed") { const k = TECLAS[TEL.editando]; if (k && !k.d) TECLAS.splice(TEL.editando, 1); TEL.editando = null; pintarTel(true); }
      else if (t === "borrar-ed") { TECLAS.splice(TEL.editando, 1); TEL.editando = null; pintarTel(true); }
      else if (t === "agregar") { const ult = TECLAS[TECLAS.length - 1]; TECLAS.push({ t: ult ? ult.t + 5000 : 5000, d: "", pidio: "Agregada a mano" });
        TEL.editando = TECLAS.length - 1; pintarTel(true); enfocarEdicion(); }
      else if (t === "analizar") telOrden("/analizar");
      else if (t === "atendieron") telOrden("/atendieron");
      else if (t === "copiar") { copiarTexto(NUM_LLAMADO); avisarTel("Número copiado"); }
      else if (t === "reintentar") telConsultar();
    };
    caja.addEventListener("keydown", e => { if (e.target.matches(".ed-d,.ed-t")) { if (e.key === "Enter") guardarEdicion(); else if (e.key === "Escape") { e.stopPropagation(); accion({ type: "click", detail: 0, target: caja.querySelector('[data-t="cancelar-ed"]'), preventDefault() {} }); } } });
    caja.addEventListener("pointerdown", accion);
    caja.addEventListener("click", accion);
    caja.addEventListener("input", e => { if (e.target.classList.contains("tel-ani")) guardarAni(e.target.value.trim()); });
    caja.addEventListener("change", e => { if (e.target.classList.contains("tel-auto") && TEL.est && TEL.est.fase === "en_curso") telOrden("/auto", { auto: e.target.checked }); });
    caja.innerHTML = `<header><b>📞 Llamadas</b><button data-t="cerrar" aria-label="Cerrar">×</button></header><div class="tel-cuerpo"></div>`;
  }
  const cu = caja.querySelector(".tel-cuerpo"), e = TEL.est || { fase: "libre" }, enCurso = ["login", "llamando", "en_curso"].includes(e.fase);
  if (!forzar && document.activeElement && document.activeElement.matches(".tel-num,.tel-ani,.ed-d,.ed-t") && cu.dataset.fase === e.fase && !TEL.sinServidor) return;   // no cortar lo que está escribiendo
  cu.dataset.fase = e.fase;
  const numActual = (cu.querySelector(".tel-num") || {}).value, aniAct = (cu.querySelector(".tel-ani") || {}).value;
  const autoActual = cu.querySelector(".tel-auto") ? cu.querySelector(".tel-auto").checked : e.auto !== false;
  if (TEL.sinServidor) {
    cu.innerHTML = `<p class="tel-msg err">El analizador no está abierto. Abrí <b>ejecutar.bat</b> y tocá «Reintentar».</p>
      <button class="tel-b" data-t="reintentar">Reintentar</button>${NUM_LLAMADO ? `<button class="tel-b sec" data-t="copiar">Copiar ${esc(NUM_LLAMADO)}</button>` : ""}`;
    return;
  }
  if (enCurso) TEL.editando = null;
  const teclas = enCurso ? e.teclas || [] : TECLAS.map(t => ({ ...t, estado: "pendiente" }));   // sin llamada: la lista editable
  const prox = teclas.find(t => t.estado === "pendiente");
  const dur = e.t0 ? fmtT(Math.max(0, e.ahora - e.t0)) : "";
  const estados = { libre: "Lista para llamar", login: "Conectando…", llamando: "Llamando…", en_curso: "En curso " + dur, terminada: "Terminó", error: "No se pudo" };
  cu.innerHTML = `
    <label class="tel-lab">Número<input class="tel-num" ${enCurso ? "disabled" : ""} value="${esc(enCurso ? e.numero : (numActual !== undefined ? numActual : NUM_LLAMADO))}" placeholder="+54…"></label>
    <label class="tel-lab">Llamar desde (ANI)<input class="tel-ani" ${enCurso ? "disabled" : ""} value="${esc(enCurso ? (e.ani || "") : (aniAct !== undefined ? aniAct : leerAni()))}" placeholder="Vacío: el número de tu usuario en Genesys"></label>
    <div class="tel-estado f-${e.fase}"><i></i>${esc(estados[e.fase] || e.fase)}</div>
    ${e.msg && !["en_curso"].includes(e.fase) && e.fase !== "libre" ? `<p class="tel-msg ${e.fase === "error" ? "err" : ""}">${esc(e.msg)}</p>` : ""}
    ${e.fase === "llamando" ? `<button class="tel-b sec" data-t="atendieron" title="Si ya escuchás el IVR y el panel sigue en Llamando…">Ya atendieron: empezar a marcar</button>` : ""}
    ${enCurso ? `<button class="tel-b rojo" data-t="cortar">Cortar</button>` : TEL.cargando ? `<button class="tel-b verde cargando" disabled><span class="spin" aria-hidden="true"></span>Cargando… <span class="pct">${Math.floor(TEL.pct || 0)}%</span></button>` : `<button class="tel-b verde" data-t="llamar">${e.fase === "libre" ? "Llamar" : "↻ Volver a llamar"}</button>`}
    ${e.fase === "terminada" && e.conv ? `<button class="tel-b sec" data-t="analizar">Analizar esta llamada</button>` : ""}
    <label class="tel-sw"><input type="checkbox" class="tel-auto" ${autoActual ? "checked" : ""}> Marcar solas con los tiempos originales</label>
    ${teclas.length ? `<div class="tel-dos"><button class="tel-b prox" data-t="siguiente" ${e.fase === "en_curso" && prox ? "" : "disabled"}>
        Ingresá el próximo número${prox ? `: <b>${esc(prox.d)}</b>` : ""}
        ${prox && e.fase === "en_curso" && prox.en !== undefined ? `<small>se marca sola en ${Math.ceil(prox.en)} s</small>` : ""}</button>
        <button class="tel-b pausa ${e.auto === false ? "frenado" : ""}" data-t="pausa" ${e.fase === "en_curso" && prox ? "" : "disabled"} title="Frena o retoma el marcado automático">${e.auto === false ? "▶ Seguir" : "⏸ Frenar"}</button></div>` : `<p class="tel-msg">La llamada original no tiene teclas marcadas.</p>`}
    <ol class="tel-lista">${teclas.map((t, i) => i === TEL.editando ? `<li class="editando">
        <input class="ed-d" value="${esc(t.d)}" inputmode="tel" placeholder="Qué marcar" aria-label="Qué marcar">
        <input class="ed-t" value="${fmtT(t.t / 1000)}" placeholder="0:15" aria-label="Momento (minutos:segundos desde que atienden)">
        <button class="ed ok" data-t="ok-ed" title="Guardar" aria-label="Guardar">✓</button><button class="ed" data-t="cancelar-ed" title="Cancelar" aria-label="Cancelar">↺</button><button class="ed bo" data-t="borrar-ed" title="Borrar" aria-label="Borrar">🗑</button></li>`
      : `<li class="${t === prox ? "prox" : t.estado}"><span class="d">${esc(t.d)}</span><span class="q">${t.estado === "enviada" ? "✓ " : ""}${esc(t.pidio || "")}</span><span class="s">${fmtT(t.t / 1000)}</span>${!enCurso ? `<button class="ed" data-t="editar" data-i="${i}" aria-label="Cambiar ${esc(t.d)}" title="Cambiar qué se marca y cuándo">✎</button>` : ""}</li>`).join("")}</ol>
    ${!enCurso && TEL.editando === null ? `<button class="tel-b sec agregar" data-t="agregar">＋ Agregar tecla</button>` : ""}
    <div class="tel-pad">${["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"].map(d => `<button data-t="tecla" data-v="${d}" ${e.fase === "en_curso" ? "" : "disabled"}>${d}</button>`).join("")}</div>
    <p class="tel-audio a-${AUDIO.estado}">🎧 ${{archivo: "El audio se escucha acá: al llamar, el informe se reabre desde el analizador.", apagado: "El audio se escucha acá cuando llames.", conectando: "Conectando el audio…", listo: "Audio listo en esta página.", en_llamada: "Escuchando la llamada acá.", error: "Sin audio acá."}[AUDIO.estado]}${AUDIO.msg ? `<small>${esc(AUDIO.msg)}</small>` : ""}</p>
    ${(e.log || []).length ? `<pre class="tel-log">${esc(e.log.slice(-8).join("\n"))}</pre>` : ""}`;
}
document.getElementById("tel").addEventListener("click", () => abrirTel(!TEL.abierto));
const fmtT = s => { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
const fechaLarga = iso => iso ? new Date(iso).toLocaleString("es-AR", {weekday: "long", day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit"}) : "None";

/* ---------------- conversación de mensajes (WhatsApp, chat) ---------------- */
// Traza que dejan los bots en el Participant Data: «IVR-REPORT|<flujo>|<n>|<fecha>» = código del paso
function trazaBot() {
  const out = [];
  for (const pp of (EX.detalle && EX.detalle.participants) || [])
    for (const [k, v] of Object.entries(pp.attributes || {})) {
      const m = /^IVR-REPORT\|([^|]+)\|(\d+)\|(\d{4}-.+)$/.exec(k);
      if (m) out.push({flujo: m[1], n: +m[2], ts: m[3], cod: String(v)});
    }
  return out.sort((a, b) => a.ts.localeCompare(b.ts) || a.n - b.n);
}
const hhmm = t => { const d = new Date(t); return isNaN(d) ? esc(t || "") : d.toLocaleTimeString("es-AR", {hour12: false}); };
const quienMsj = m => m.fromUser ? ["ag", m.fromUser.name || "Agente"] : (m.fromExternalContact || /customer|external/i.test(m.purpose || "")) ? ["cl", "Cliente"] : ["bot", m.purpose && !/bot|ivr|workflow/i.test(m.purpose) ? m.purpose : "Bot"];
const texto = m => m.messageText || m.text || m.body || ((m.messageMediaAttachments || m.messageStickerAttachments || []).length ? "(adjunto)" : "");
function esMsj() { return !!((EX.transcripcion || []).length || trazaBot().length); }
// en mensajes, «Este flujo» muestra la charla y las opciones del bot que pasaron mientras corría ese flujo
function etapaMensajes(f) {
  const dentro = t => { const x = Date.parse(t); return x >= f.ini_ms - 1000 && x <= f.fin_ms + 1000; };
  const otroQueConversa = F.find(g => g !== f && tipoFlujo(g) !== "inmsg" && g.ini_ms < f.fin_ms && g.fin_ms > f.ini_ms);
  let chat;
  if (tipoFlujo(f) === "inmsg" && otroQueConversa)
    chat = `<div class="nota">Este es el flujo de entrada (Inbound Message Flow): no conversa con el cliente. Recibió el mensaje y lo pasó a <b>${esc(otroQueConversa.nombre)}</b>, que es donde está la charla.</div>`;
  else {
    const ms = (EX.transcripcion || []).filter(m => dentro(m.timestamp));
    chat = ms.map(m => { const [c, n] = quienMsj(m); return `<div class="msj ${c}"><span>${esc(n)} · ${hhmm(m.timestamp)}</span><p>${esc(texto(m))}</p></div>`; }).join("")
      || '<div class="nota">Nadie escribió mientras corría este flujo.</div>';
  }
  const op = trazaBot().filter(p => dentro(p.ts) && (p.flujo === f.nombre || tipoFlujo(f) !== "inmsg"));
  const ops = op.length ? `<ol class="traza">${op.map(p => `<li><span>${hhmm(p.ts)}</span><b>${esc(p.cod)}</b><small>paso ${p.n}</small></li>`).join("")}</ol>`
    : '<div class="nota">El bot no registró opciones en esta etapa.</div>';
  const nMs = tipoFlujo(f) === "inmsg" && otroQueConversa ? 0 : (EX.transcripcion || []).filter(m => dentro(m.timestamp)).length;
  return `<div><h4>Conversación en esta etapa (${nMs})</h4><div class="chat etapa">${chat}</div></div><div><h4>Opciones del bot (${op.length})</h4>${ops}</div>`;
}
function panelMensaje() {
  const T = EX.transcripcion || [], B = trazaBot();
  const chat = T.length ? T.map(m => { const [c, n] = quienMsj(m); return `<div class="msj ${c}"><span>${esc(n)} · ${hhmm(m.timestamp)}</span><p>${esc(texto(m))}</p></div>`; }).join("")
    : `<p class="nota">Sin transcripción${EX.grabacion_error ? ": " + esc(EX.grabacion_error) : ""}.</p>`;
  const bot = B.length ? `<ol class="traza">${B.map(p => `<li><span>${hhmm(p.ts)}</span><b>${esc(p.cod)}</b><small>${esc(p.flujo)} · paso ${p.n}</small></li>`).join("")}</ol>`
    : `<p class="nota">Sin traza del bot${EX.detalle_error ? ": " + esc(EX.detalle_error) : " en el Participant Data"}.</p>`;
  return `<div class="msj-caja"><section><h3>Conversación${T.length ? ` (${T.length})` : ""}</h3><div class="chat">${chat}</div></section><section><h3>Recorrido del bot${B.length ? ` (${B.length} pasos)` : ""}</h3>${bot}</section></div>`;
}

/* ---------------- reproductor ---------------- */
(function reproductor() {
  const caja = document.getElementById("audio"), G = EX.grabacion, b64 = document.getElementById("audio64").textContent.trim();
  if (!G || !b64) {
    if (EX.transcripcion || trazaBot().length) { caja.innerHTML = `<div class="aud-in">${panelMensaje()}</div>`; return; }
    if (EX.tipo && EX.tipo !== "Llamada") { caja.innerHTML = `<div class="aud-in"><div class="aud-vacio">Conversación de ${esc(EX.tipo)}: no tiene grabación de audio.</div></div>`; return; }
    const motivo = EX.grabacion_error || "este informe se generó con una versión anterior del analizador";
    caja.innerHTML = `<div class="aud-in"><div class="aud-vacio">Sin grabación: ${esc(motivo)}.</div></div>`;
    return;
  }
  // un MP3 por canal (cliente | IVR o agente): se mezclan en el navegador para escuchar las dos partes
  const pistas = b64.split("|").map(x => Uint8Array.from(atob(x), c => c.charCodeAt(0)));
  let url = URL.createObjectURL(new Blob([pistas[0]], {type: "audio/mpeg"}));
  const au = new Audio(url); au.preload = "auto";
  const t0 = Date.parse(G.startTime || G.originalRecordingStartTime || "") || F[0].ini_ms;
  let dur = (G.outputDurationMs || 0) / 1000 || (F[F.length - 1].fin_ms - t0) / 1000, picos = null;
  const ico = {play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5v15l13-7.5z"/></svg>', pausa: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M6 4h4.5v16H6zM13.5 4H18v16h-4.5z"/></svg>'};
  const marcas = P.filter(p => p.tipo === "tecla" || p.tipo === "sinrespuesta");
  caja.innerHTML = `<div class="aud-in"><div class="aud-caja">
    <button class="aud-play" aria-label="Reproducir o pausar (barra espaciadora)">${ico.play}</button>
    <div class="aud-centro">
      <div class="aud-cab"><b>Grabación</b><span class="aud-t">0:00 / ${fmtT(dur)}</span><span>${esc(fechaLarga(G.startTime))}</span><span class="aud-ahora"></span></div>
      <div class="aud-onda" title="Tocá para ir a ese momento"><canvas></canvas><div class="aud-mks"></div><div class="aud-cabezal" style="left:0"></div></div>
      <div class="aud-flujos"></div>
    </div>
    <div class="aud-lado"><button class="aud-vel" title="Velocidad">x1</button><a href="${url}" download="grabacion_${esc(L.conversation_id.slice(0, 8))}.mp3">Bajar</a></div>
  </div></div>`;
  const $ = s => caja.querySelector(s), cv = $("canvas"), onda = $(".aud-onda"), cab = $(".aud-cabezal"), btn = $(".aud-play"), tx = $(".aud-t"), ahora = $(".aud-ahora");
  const pos = ms => (ms - t0) / 1000;
  function ubicar() {
    $(".aud-mks").innerHTML = marcas.map(p => { const x = pos(p.ms) / dur * 100; return x < 0 || x > 100 ? "" :
      `<button class="aud-mk ${p.tipo === "sinrespuesta" ? "no" : ""}" style="left:${x}%" data-s="${pos(p.ms)}" title="${esc(p.hora)} ${esc(F[p.f].corto)}">${p.tipo === "tecla" ? esc(p.valor) : "sin resp."}</button>`; }).join("");
    $(".aud-flujos").innerHTML = F.map((f, i) => { const a = Math.max(0, pos(f.ini_ms)), b = Math.min(dur, pos(f.fin_ms)); return b <= a ? "" :
      `<button style="left:${a / dur * 100}%;width:${(b - a) / dur * 100}%;--c:${f.c}" data-f="${i}" data-s="${a}" title="${esc(f.nombre)} ${f.inicio} a ${f.fin}">${esc(f.corto)}</button>`; }).join("");
  }
  function dibujar() {
    const r = cv.getBoundingClientRect(), dpr = devicePixelRatio || 1; if (!r.width) return;
    cv.width = r.width * dpr; cv.height = r.height * dpr; const c = cv.getContext("2d"); c.scale(dpr, dpr);
    const n = Math.floor(r.width / 3), h = r.height, mitad = h / 2, prog = au.currentTime / dur;
    for (let i = 0; i < n; i++) {
      const v = picos ? picos[Math.floor(i / n * picos.length)] || 0 : 0.04;
      const alto = Math.max(1, v * (h - 4));
      c.fillStyle = i / n <= prog ? "#3b2470" : "#b9bec9";
      c.fillRect(i * 3, mitad - alto / 2, 2, alto);
    }
    cab.style.left = Math.min(100, prog * 100) + "%";
    tx.textContent = `${fmtT(au.currentTime)} / ${fmtT(dur)}`;
    const ms = t0 + au.currentTime * 1000, f = F.find(f => ms >= f.ini_ms && ms <= f.fin_ms);
    ahora.innerHTML = f ? `<i style="background:${f.c}"></i>Ahora en <b>${esc(f.corto)}</b>` : "";
  }
  async function calcularOnda() {
    try {
      const SR = 16000, ctx = new (window.OfflineAudioContext || window.webkitOfflineAudioContext)(1, SR, SR);
      const bufs = await Promise.all(pistas.map(p => ctx.decodeAudioData(p.buffer.slice(0))));
      const canales = bufs.flatMap(b => Array.from({ length: b.numberOfChannels }, (_, i) => b.getChannelData(i)));
      const largo = Math.max(...canales.map(c => c.length)), N = 1200, paso = Math.floor(largo / N) || 1, out = new Float32Array(N);
      dur = largo / SR || dur;
      if (pistas.length > 1) {   // mezcla a un WAV mono y lo pone en el reproductor (y en «Bajar»)
        const mez = new Int16Array(largo);
        for (let j = 0; j < largo; j++) { let v = 0; for (const c of canales) v += c[j] || 0; mez[j] = Math.max(-1, Math.min(1, v)) * 32767; }
        const cab = new DataView(new ArrayBuffer(44)), txt = (o, t) => [...t].forEach((ch, k) => cab.setUint8(o + k, ch.charCodeAt(0)));
        txt(0, "RIFF"); cab.setUint32(4, 36 + largo * 2, true); txt(8, "WAVEfmt "); cab.setUint32(16, 16, true); cab.setUint16(20, 1, true);
        cab.setUint16(22, 1, true); cab.setUint32(24, SR, true); cab.setUint32(28, SR * 2, true); cab.setUint16(32, 2, true);
        cab.setUint16(34, 16, true); txt(36, "data"); cab.setUint32(40, largo * 2, true);
        const t = au.currentTime, sonando = !au.paused;
        url = URL.createObjectURL(new Blob([cab, mez], { type: "audio/wav" }));
        au.src = url; au.currentTime = t; if (sonando) au.play();
        const baj = caja.querySelector(".aud-lado a"); if (baj) { baj.href = url; baj.download = baj.download.replace(/\.mp3$/, ".wav"); }
      }
      // cliente e IVR/agente vienen en canales distintos: se toma el pico de todos
      for (let i = 0; i < N; i++) { let m = 0; for (const datos of canales) for (let j = i * paso, k = Math.min(largo, j + paso); j < k; j += 4) { const a = Math.abs(datos[j]); if (a > m) m = a; } out[i] = m; }
      // se escala por el percentil 97 y no por el máximo: los clics de las pausas/transferencias aplastaban la voz
      const orden = Array.from(out).sort((x, y) => x - y), mx = orden[Math.floor(N * .97)] || orden[N - 1] || 1;
      picos = Array.from(out, v => Math.pow(Math.min(1, v / mx), .8));
    } catch (e) {
      if (G.onda && G.onda.length) { const mx = Math.max(...G.onda.map(Math.abs)) || 1; picos = G.onda.map(v => Math.abs(v) / mx); }
    }
    ubicar(); dibujar();
  }
  let anim = 0; const loop = () => { dibujar(); if (!au.paused) anim = requestAnimationFrame(loop); };
  au.addEventListener("loadedmetadata", () => { if (isFinite(au.duration) && au.duration) { dur = au.duration; ubicar(); dibujar(); } });
  au.addEventListener("play", () => { btn.innerHTML = ico.pausa; cancelAnimationFrame(anim); loop(); });
  au.addEventListener("pause", () => { btn.innerHTML = ico.play; dibujar(); });
  au.addEventListener("ended", () => { btn.innerHTML = ico.play; dibujar(); });
  btn.addEventListener("click", () => au.paused ? au.play() : au.pause());
  $(".aud-vel").addEventListener("click", e => { const v = [1, 1.25, 1.5, 2], i = (v.indexOf(au.playbackRate) + 1) % v.length; au.playbackRate = v[i]; e.target.textContent = "x" + v[i]; });
  const ir = (seg, tocar) => { au.currentTime = Math.max(0, Math.min(dur - 0.05, seg)); dibujar(); if (tocar) au.play(); };
  let arrastre = false;
  const desdeMouse = e => { const r = onda.getBoundingClientRect(); ir((e.clientX - r.left) / r.width * dur, false); };
  onda.addEventListener("mousedown", e => { if (e.target.closest(".aud-mk")) return; arrastre = true; desdeMouse(e); });
  addEventListener("mousemove", e => { if (arrastre) desdeMouse(e); });
  addEventListener("mouseup", () => { arrastre = false; });
  caja.addEventListener("click", e => {
    const mk = e.target.closest(".aud-mk"); if (mk) { ir(+mk.dataset.s - 2, true); return; }
    const fl = e.target.closest(".aud-flujos button"); if (fl) { ir(+fl.dataset.s, false); S.d3.flujo = +fl.dataset.f; if (S.d3.tab !== "visio" && S.d3.tab !== "tecnico") S.d3.tab = "flujo"; const y = scrollY; render(); scrollTo(0, y); }
  });
  addEventListener("keydown", e => { if (e.key === " " && (e.target === document.body || e.target === btn)) { e.preventDefault(); au.paused ? au.play() : au.pause(); } });
  addEventListener("resize", () => dibujar());
  window.AUD = {irA: (ms, tocar) => ir(pos(ms) - 2, tocar)};
  ubicar(); dibujar(); calcularOnda();
})();

/* ---------------- ventana Details ---------------- */
function abrirDetalles() {
  const dlg = document.getElementById("detalles"), D = EX.detalle, G = EX.grabacion;
  const kv = filas => `<table class="dt-kv">${filas.map(([k, v, sub]) => `<tr><td>${esc(k)}${sub ? `<small>${esc(sub)}</small>` : ""}</td><td>${v == null || v === "" ? "None" : esc(v)}</td></tr>`).join("")}</table>`;
  const durTxt = (a, b) => { const s = Math.round((Date.parse(b) - Date.parse(a)) / 1000); return isFinite(s) ? `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}` : ""; };
  const sinTel = x => String(x || "").replace(/^tel:/, "").replace(/^sip:/, "").replace(/@.*/, "");
  const PROP = {customer: "Cliente", external: "Externo", ivr: "IVR", acd: "Cola (ACD)", agent: "Agente", user: "Usuario", workflow: "Workflow", voicemail: "Buzón", station: "Estación", outbound: "Saliente", api: "API"};
  let h = "", pd = [];
  if (D) {
    const parts = D.participants || [];
    const corte = pp => { let r = ""; for (const s of pp.sessions || []) for (const g of s.segments || []) if (g.disconnectType) r = g.disconnectType; return r; };
    const nombre = pp => pp.participantName || sinTel((pp.sessions || [])[0] && (pp.sessions[0].ani || pp.sessions[0].addressFrom)) || pp.purpose;
    const internos = parts.filter(pp => ["agent", "user"].includes(pp.purpose)), externos = parts.filter(pp => ["customer", "external"].includes(pp.purpose));
    const media = ((parts.find(pp => pp.sessions && pp.sessions.length) || {}).sessions || [{}])[0].mediaType;
    const dir = {inbound: "Inbound", outbound: "Outbound"}[(D.originatingDirection || "").toLowerCase()] || D.originatingDirection;
    h += `<section><h3>Interaction Metrics</h3>${kv([
      ["Interaction Type", {voice: "Call", chat: "Chat", email: "Email", message: "Message", callback: "Callback"}[media] || media || "Call"],
      ["Interaction ID", D.conversationId || L.conversation_id], ["External Tag", D.externalTag || L.external_tag],
      ["Start Time", fechaLarga(D.conversationStart)], ["End Time", fechaLarga(D.conversationEnd)],
      ["Direction", dir], ["Duration", durTxt(D.conversationStart, D.conversationEnd)],
      ["Internal Participant(s)", internos.map(nombre).join(", ") || "", "Disconnect Reason: " + (internos.map(corte).filter(Boolean).join(", ") || "-")],
      ["External Participant(s)", externos.map(nombre).join(", ") || "", "Disconnect Reason: " + (externos.map(corte).filter(Boolean).join(", ") || "-")],
    ])}</section>`;
    h += grabacionHTML(G);
    h += `<section class="ancho"><h3>Participantes</h3><table class="dt-tab"><thead><tr><th>Tipo</th><th>Nombre / número</th><th>Entró</th><th>Salió</th><th>Motivo de corte</th></tr></thead><tbody>${parts.map(pp => {
      const segs = (pp.sessions || []).flatMap(s => s.segments || []), ini = segs.map(g => g.segmentStart).filter(Boolean).sort()[0], fin = segs.map(g => g.segmentEnd).filter(Boolean).sort().pop();
      return `<tr><td>${esc(PROP[pp.purpose] || pp.purpose)}</td><td>${esc(nombre(pp))}</td><td>${ini ? new Date(ini).toLocaleTimeString("es-AR", {hour12: false}) : ""}</td><td>${fin ? new Date(fin).toLocaleTimeString("es-AR", {hour12: false}) : ""}</td><td>${esc(corte(pp))}</td></tr>`; }).join("")}</tbody></table></section>`;
    for (const pp of parts) for (const [k, v] of Object.entries(pp.attributes || {})) pd.push([nombre(pp), k, v]);
  } else {
    h += `<section><h3>Interaction Metrics</h3>${kv([["Interaction ID", L.conversation_id], ["External Tag", L.external_tag], ["Start Time", L.fecha + " " + L.inicio], ["End Time", L.fecha + " " + L.fin], ["Duration", fmtT(L.duracion_s)], ["ANI", L.ani]])}
      <p class="dt-nota">Faltan datos de Genesys: ${esc(EX.detalle_error || "este informe se generó con una versión anterior del analizador")}.</p></section>`;
    h += grabacionHTML(G);
    pd = PART.filter(d => d.accion === "Guardó").map(d => [F[d.f].corto, d.nombre, d.valor]);
  }
  h += `<section class="ancho"><h3>Participant Data (${pd.length})</h3><input class="dt-filtro" placeholder="Filtrar datos…" aria-label="Filtrar Participant Data"><div class="dt-pd"><table class="dt-tab"><colgroup><col class="c1"><col class="c2"><col></colgroup><thead><tr><th>Participante</th><th>Dato</th><th>Valor</th></tr></thead><tbody>${pd.map(([a, k, v]) => `<tr data-s="${esc((a + " " + k + " " + v).toLowerCase())}"><td>${esc(a)}</td><td><b>${esc(k)}</b></td><td>${esc(v)}</td></tr>`).join("") || '<tr><td colspan="3">Sin datos.</td></tr>'}</tbody></table></div></section>`;
  dlg.innerHTML = `<div class="dt-cab" title="Arrastrá para mover"><h2 id="dt-titulo">Details</h2><span>${esc(L.conversation_id)}</span><button class="x" aria-label="Cerrar (Esc)">×</button></div><div class="dt-scroll"><div class="dt-cuerpo">${h}</div><div class="dt-pista">Arrastrá la barra de arriba para moverla, y los bordes o la esquina de abajo a la derecha para cambiar el tamaño.</div></div><a class="dt-btn dt-flota" href="${esc(LINK)}" target="_blank" rel="noopener">Abrir la interacción en Genesys ↗</a><div class="dt-borde-d" data-r="x"></div><div class="dt-borde-a" data-r="y"></div><div class="dt-tam" data-r="xy" title="Cambiar tamaño"></div>`;
  dlg.querySelector(".x").onclick = () => dlg.close();
  dlg.querySelector(".dt-filtro").oninput = e => { const q = e.target.value.toLowerCase(); dlg.querySelectorAll(".dt-pd tr[data-s]").forEach(tr => tr.hidden = q && !tr.dataset.s.includes(q)); };
  if (!dlg.open) {
    dlg.show();
    let pos = null; try { pos = JSON.parse(localStorage.getItem("detalles_pos") || "null"); } catch (e) {}
    if (pos && pos.w) { dlg.style.width = pos.w + "px"; dlg.style.height = pos.h + "px"; }
    const r = dlg.getBoundingClientRect();
    const x = pos ? pos.x : (innerWidth - r.width) / 2, y = pos ? pos.y : Math.max(16, (innerHeight - r.height) / 2);
    dlg.style.left = Math.max(0, Math.min(innerWidth - 120, x)) + "px"; dlg.style.top = Math.max(0, Math.min(innerHeight - 60, y)) + "px";
  }
  dlg.querySelector(".x").focus();
}
(function ventanaDetalles() {   // mover arrastrando el título, cerrar con Esc y recordar tamaño y lugar
  const dlg = document.getElementById("detalles"); let m = null;
  const guardar = () => { if (!dlg.open) return; const r = dlg.getBoundingClientRect(); try { localStorage.setItem("detalles_pos", JSON.stringify({x: r.left, y: r.top, w: r.width, h: r.height})); } catch (e) {} };
  let t = null;
  dlg.addEventListener("mousedown", e => { const h = e.target.closest("[data-r]"); if (!h) return; const r = dlg.getBoundingClientRect(); t = {modo: h.dataset.r, x: e.clientX, y: e.clientY, w: r.width, h: r.height}; e.preventDefault(); e.stopPropagation(); }, true);
  addEventListener("mousemove", e => { if (!t) return;
    if (t.modo.includes("x")) dlg.style.width = Math.max(380, Math.min(innerWidth * .98, t.w + e.clientX - t.x)) + "px";
    if (t.modo.includes("y")) dlg.style.height = Math.max(240, Math.min(innerHeight * .96, t.h + e.clientY - t.y)) + "px"; });
  addEventListener("mouseup", () => { if (t) guardar(); t = null; });
  dlg.addEventListener("mousedown", e => { const c = e.target.closest(".dt-cab"); if (!c || e.target.closest("button")) return; const r = dlg.getBoundingClientRect(); m = {dx: e.clientX - r.left, dy: e.clientY - r.top}; e.preventDefault(); });
  addEventListener("mousemove", e => { if (!m) return; dlg.style.left = Math.max(-dlg.offsetWidth + 120, Math.min(innerWidth - 120, e.clientX - m.dx)) + "px"; dlg.style.top = Math.max(0, Math.min(innerHeight - 50, e.clientY - m.dy)) + "px"; });
  addEventListener("mouseup", () => { if (m) guardar(); m = null; });
  new ResizeObserver(() => guardar()).observe(dlg);
  addEventListener("keydown", e => { if (e.key === "Escape" && dlg.open) dlg.close(); });
})();
function grabacionHTML(G) {
  if (!G) return `<section><h3>Recording Information</h3><p class="dt-nota">Sin grabación: ${esc(EX.grabacion_error || "este informe se generó con una versión anterior del analizador")}.</p></section>`;
  const f = x => x ? new Date(x).toLocaleDateString("es-AR") : "None";
  const link = document.querySelector(".aud-lado a");
  return `<section><h3>Recording Information</h3><table class="dt-kv">${[
    ["Recording Role", G.recordingFileRole], ["Inicio", fechaLarga(G.startTime)], ["Fin", fechaLarga(G.endTime)],
    ["Duración", G.outputDurationMs ? fmtT(G.outputDurationMs / 1000) : (G.startTime && G.endTime ? fmtT((Date.parse(G.endTime) - Date.parse(G.startTime)) / 1000) : "")], ["Estado del archivo", G.fileState],
    ["Archive Date", f(G.archiveDate)], ["Delete Date", f(G.deleteDate)], ["Exported Date", f(G.exportedDate || G.exportDate)],
    ["Grabaciones en la llamada", G.cantidad]].map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v == null || v === "" ? "None" : esc(v)}</td></tr>`).join("")}</table>
    ${link ? `<a class="dt-btn" href="${link.href}" download="${esc(link.getAttribute("download"))}">Download</a>` : ""}</section>`;
}

render();
</script>
</body></html>"""
