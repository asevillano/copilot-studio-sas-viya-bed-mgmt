"""Siembra el contenido sintético de Microsoft 365 de la demo de gestión de camas en un tenant de demo con
Microsoft Graph, según <caso>/seed/seed-config.json.

Crea, con la cuenta con la que inicies sesión (la de la persona que hace la demo):
  - el sitio de SharePoint del caso (un grupo de Microsoft 365 privado con los compañeros como miembros),
  - la carpeta del caso (con subcarpetas) en la biblioteca de documentos del sitio,
  - los correos: recibidos en la Bandeja de entrada y enviados por ti en Elementos enviados,
    con remitente, destinatarios y fecha simulados,
  - las reuniones de Teams con los compañeros y, si se indica, mensajes en el chat de la reunión,
  - uno o varios chats de grupo con los compañeros y sus mensajes.

Las fechas son relativas al día de la demo (--fecha-demo, por defecto hoy): "D 08:30", "D-1 19:40", "D+1 13:00".
El MCP de camas debe tener como fecha de cierre (DEMO_AS_OF) el día anterior a la demo: 'verificar' lo comprueba.

Los datos del tenant (tenant, cuenta de la demo, compañeros y sitio) se leen de config.local.json en la raíz del
repositorio (no se publica; ver config.example.json). Lo que haya en config.local.json prevalece sobre seed-config.json.

Uso:
  python sembrar_contenido.py <carpeta_caso> todo [--fecha-demo AAAA-MM-DD]
  python sembrar_contenido.py <carpeta_caso> sitio|sharepoint|correos|reuniones|teams|verificar|limpiar [opciones]

Formato de seed-config.json:
  {"sitio": {"nombre": "...", "alias": "...", "descripcion": "..."},   # o "url" de un sitio existente
   "companeros": ["upn1", "upn2"],
   "carpeta": "Nombre-Carpeta", "sharepoint_local": "datos/salida/SharePoint/Nombre-Carpeta",
   "correos": "datos/correos.json",              # cada correo: from, to, date ("D-1 19:40"), subject, body, folder
   "chats": [{"topic": "...", "mensajes": "datos/teams/chat.md"}],  # bloques "**Autor – D-1 07:55**\\ntexto"
   "reuniones": [{"subject": "...", "start": "D 08:30", "end": "D 09:00", "body": "...",
                  "chat": "datos/teams/chat-reunion.md"}],      # "chat" opcional: mensajes en el chat de la reunión
   "busquedas": [["driveItem", "texto"], ["message", "texto"], ["chatMessage", "texto"]]}

Es idempotente para una misma fecha de demo. Para sembrar otra fecha, ejecuta antes 'limpiar'. Solo para tenants de demo.
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlparse
from zoneinfo import ZoneInfo

import msal
import requests

sys.stdout.reconfigure(encoding="utf-8")

CONFIG_LOCAL = Path(__file__).resolve().parents[2] / "config.local.json"
LOCAL = json.loads(CONFIG_LOCAL.read_text(encoding="utf-8")).get("m365", {}) if CONFIG_LOCAL.exists() else {}
TENANT = os.environ.get("DEMO_TENANT_ID") or LOCAL.get("tenantId") or "organizations"
CLIENT_ID = "14d82eec-204b-4c2f-b7e8-296a70dab67e"  # Microsoft Graph Command Line Tools (cliente público de Microsoft)
LOGIN_HINT = os.environ.get("DEMO_ACCOUNT") or LOCAL.get("demoAccount")
SCOPES = ["User.Read", "User.ReadBasic.All", "Sites.ReadWrite.All", "Mail.ReadWrite", "Calendars.ReadWrite",
          "Chat.ReadWrite", "ChatMessage.Send", "ChannelMessage.Read.All", "Group.ReadWrite.All", "OnlineMeetings.ReadWrite"]
CACHE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "camas-mcp-demo" / "graph-token-cache.bin"
G = "https://graph.microsoft.com/v1.0"
TZ = "Romance Standard Time"
MADRID = ZoneInfo("Europe/Madrid")
CARPETAS_CORREO = {"inbox": "Bandeja de entrada", "sentitems": "Elementos enviados"}


# ---------- autenticación y utilidades ----------
def token():
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    cache = msal.SerializableTokenCache()
    if CACHE.exists():
        cache.deserialize(CACHE.read_text())
    app = msal.PublicClientApplication(CLIENT_ID, authority=f"https://login.microsoftonline.com/{TENANT}",
                                       token_cache=cache)
    res = None
    accts = [x for x in app.get_accounts() if not LOGIN_HINT or x["username"].lower() == LOGIN_HINT.lower()]
    if accts:
        res = app.acquire_token_silent(SCOPES, account=accts[0])
    if not res:
        print("Abriendo el navegador para iniciar sesión (acepta los permisos la primera vez)...")
        res = app.acquire_token_interactive(SCOPES, login_hint=LOGIN_HINT, prompt="select_account")
    if "access_token" not in res:
        sys.exit(f"Error de inicio de sesión: {res.get('error_description', res)}")
    if cache.has_state_changed:
        CACHE.write_text(cache.serialize())
    return res["access_token"]


class Graph:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {token()}"
        self.s.headers["Prefer"] = f'outlook.timezone="{TZ}"'

    def call(self, method, url, ok=(200, 201, 202, 204), **kw):
        url = url if url.startswith("http") else G + url
        timeout = kw.pop("timeout", 60)
        for intento in range(4):
            try:
                r = self.s.request(method, url, timeout=timeout, **kw)
            except requests.exceptions.Timeout:
                print(f"  (sin respuesta de Graph en {timeout}s, reintento {intento + 1})", flush=True)
                continue
            if r.status_code in (429, 502, 503, 504):
                time.sleep(int(r.headers.get("Retry-After", 3 + intento * 3)))
                continue
            break
        else:
            raise RuntimeError(f"{method} {url} -> sin respuesta tras 4 intentos")
        if r.status_code not in ok:
            raise RuntimeError(f"{method} {url} -> {r.status_code}: {r.text[:400]}")
        return r.json() if r.content and "json" in r.headers.get("Content-Type", "") else None

    def get(self, url, **kw):
        return self.call("GET", url, **kw)

    def post(self, url, body, **kw):
        return self.call("POST", url, json=body, **kw)


class Caso:
    def __init__(self, carpeta_caso: Path, fecha_demo: str | None = None):
        self.raiz = carpeta_caso.resolve()
        self.cfg = json.loads((self.raiz / "seed" / "seed-config.json").read_text(encoding="utf-8"))
        # config.local.json (no se publica) prevalece: compañeros reales y sitio ya creado en el tenant
        if LOCAL.get("companeros"):
            self.cfg["companeros"] = LOCAL["companeros"]
        if LOCAL.get("sitio"):
            self.cfg["sitio"] = {**self.cfg.get("sitio", {}), **LOCAL["sitio"]}
        self.carpeta = self.cfg["carpeta"]
        self.local_sp = self.raiz / self.cfg["sharepoint_local"]
        self.ficha = self.raiz / "seed" / ".estado-siembra.json"
        self.estado = json.loads(self.ficha.read_text(encoding="utf-8")) if self.ficha.exists() else {}
        previa = self.estado.get("fecha_demo")
        self.fecha_demo = date.fromisoformat(fecha_demo or previa or date.today().isoformat())
        if previa and fecha_demo and previa != fecha_demo and any(k in self.estado for k in ("correos", "reuniones", "chats")):
            sys.exit(f"Ya hay contenido sembrado para la demo del {previa}. Ejecuta 'limpiar' antes de sembrar el {fecha_demo}.")
        self.estado["fecha_demo"] = self.fecha_demo.isoformat()

    def guardar(self):
        self.ficha.write_text(json.dumps(self.estado, indent=2, ensure_ascii=False), encoding="utf-8")

    def fecha(self, texto) -> datetime:
        """Convierte "D-1 19:40" (relativa al día de la demo) o una fecha ISO en una fecha con zona de Madrid."""
        m = re.fullmatch(r"D([+-]\d+)?\s+(\d{1,2}):(\d{2})", texto.strip())
        if not m:
            d = datetime.fromisoformat(texto)
            return d if d.tzinfo else d.replace(tzinfo=MADRID)
        dia = self.fecha_demo + timedelta(days=int(m.group(1) or 0))
        return datetime(dia.year, dia.month, dia.day, int(m.group(2)), int(m.group(3)), tzinfo=MADRID)

    def expandir(self, texto: str) -> str:
        """Sustituye {D}, {D-2}, {D+1}… por la fecha correspondiente (dd/mm), para que las cifras citadas en correos y
        chats lleven su fecha explícita y no se confundan con la fecha del mensaje."""
        return re.sub(r"\{D([+-]\d+)?\}",
                      lambda m: f"{self.fecha_demo + timedelta(days=int(m.group(1) or 0)):%d/%m}", texto)

    def correos(self):
        lista = json.loads((self.raiz / self.cfg["correos"]).read_text(encoding="utf-8"))
        return [{**c, "date": self.fecha(c["date"]).isoformat(), "subject": self.expandir(c["subject"]),
                 "body": self.expandir(c["body"])} for c in lista]

    def mensajes(self, fichero):
        texto = (self.raiz / fichero).read_text(encoding="utf-8")
        bloques = re.findall(r"\*\*(.+?) – (D[+-]?\d*\s+\d{1,2}:\d{2})\*\*\n(.+?)(?=\n\n\*\*|\Z)", texto, re.S)
        return [(autor, self.fecha(f).strftime("%d/%m/%Y %H:%M"), self.expandir(cuerpo.strip())) for autor, f, cuerpo in bloques]

    def companeros(self, a):
        return a.companeros or self.cfg.get("companeros", [])


def direcciones(texto):
    return [{"emailAddress": {"name": n.strip(" ,;"), "address": a}} for n, a in re.findall(r"([^<>]*?)<([^<>]+)>", texto)]


def resolver_biblioteca(g, url_sitio, nombre):
    u = urlparse(url_sitio)
    path = u.path.rstrip("/")
    sitio = g.get(f"/sites/{u.hostname}:{path}" if path else f"/sites/{u.hostname}")
    if not nombre:
        return g.get(f"/sites/{sitio['id']}/drive")
    drives = g.get(f"/sites/{sitio['id']}/drives")["value"]
    for d in drives:
        if d["name"].lower() == nombre.lower():
            return d
    sys.exit(f"No encuentro la biblioteca '{nombre}'. Disponibles: {', '.join(d['name'] for d in drives)}")


# ---------- comandos ----------
def _url_sitio(a, caso):
    url = a.sitio or caso.estado.get("sitio", {}).get("url") or caso.cfg.get("sitio", {}).get("url")
    if not url:
        sys.exit("No hay sitio: ejecuta antes 'sitio' o indica --sitio <url>.")
    return url


def cmd_sitio(g, a, caso):
    """Crea un grupo privado de Microsoft 365 (y con él su sitio de SharePoint) con los compañeros como miembros."""
    cfg = caso.cfg.get("sitio", {})
    if a.sitio or cfg.get("url"):
        caso.estado["sitio"] = {"url": a.sitio or cfg["url"]}
        print(f"  se usa el sitio indicado: {caso.estado['sitio']['url']}")
        return
    yo = g.get("/me?$select=id")
    grupos = g.get(f"/groups?$filter=mailNickname eq '{cfg['alias']}'&$select=id,displayName")["value"]
    if grupos:
        grupo = grupos[0]
        print(f"  ya existe el grupo {grupo['displayName']}")
    else:
        miembros = [yo["id"]] + [g.get(f"/users/{u}?$select=id")["id"] for u in caso.companeros(a)]
        grupo = g.post("/groups", {
            "displayName": cfg["nombre"], "mailNickname": cfg["alias"], "description": cfg.get("descripcion", ""),
            "groupTypes": ["Unified"], "mailEnabled": True, "securityEnabled": False, "visibility": "Private",
            "owners@odata.bind": [f"{G}/users/{yo['id']}"],
            "members@odata.bind": [f"{G}/users/{m}" for m in dict.fromkeys(miembros)],
        })
        print(f"  grupo creado: {cfg['nombre']}")
    # SharePoint aprovisiona el sitio del grupo en segundo plano: puede tardar unos minutos
    for intento in range(40):
        try:
            sitio = g.get(f"/groups/{grupo['id']}/sites/root?$select=id,webUrl")
            break
        except RuntimeError as e:
            if not re.search(r"-> (404|400)", str(e)):
                raise
            print(f"  esperando a que SharePoint cree el sitio ({intento + 1})...", flush=True)
            time.sleep(15)
    else:
        sys.exit("El sitio aún no está listo; vuelve a ejecutar 'sitio' dentro de unos minutos.")
    caso.estado["sitio"] = {"grupo_id": grupo["id"], "url": sitio["webUrl"]}
    print(f"OK sitio: {sitio['webUrl']}")


def cmd_sharepoint(g, a, caso):
    drive = resolver_biblioteca(g, _url_sitio(a, caso), a.biblioteca)
    for p in sorted(x for x in caso.local_sp.rglob("*") if x.is_file()):
        rel = p.relative_to(caso.local_sp).as_posix()
        try:
            g.call("PUT", f"/drives/{drive['id']}/root:/{quote(caso.carpeta)}/{quote(rel)}:/content", data=p.read_bytes())
            print(f"  subido  {rel}")
        except RuntimeError as e:
            if "423" not in str(e):
                raise
            print(f"  BLOQUEADO  {rel} (abierto en Office o en una tarea; ciérralo y vuelve a ejecutar 'sharepoint')")
    carpeta = g.get(f"/drives/{drive['id']}/root:/{quote(caso.carpeta)}")
    caso.estado["sharepoint"] = {"sitio": _url_sitio(a, caso), "biblioteca": drive["name"], "drive_id": drive["id"],
                                 "url": carpeta["webUrl"]}
    print(f"OK carpeta: {carpeta['webUrl']}")


def _clave(asunto, fecha_utc):
    return f"{asunto}|{fecha_utc[:16]}"


def _asuntos(g, carpeta):
    msgs = g.get(f"/me/mailFolders/{carpeta}/messages?$select=id,subject,receivedDateTime&$top=500")["value"]
    return {_clave(m.get("subject"), m.get("receivedDateTime") or ""): m["id"] for m in msgs}


def _fecha_utc(c):
    return datetime.fromisoformat(c["date"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cmd_correos(g, a, caso):
    yo = g.get("/me?$select=displayName,mail,userPrincipalName")
    mi_correo = yo.get("mail") or yo["userPrincipalName"]
    ids = caso.estado.setdefault("correos", {})
    existentes = {f: _asuntos(g, f) for f in CARPETAS_CORREO}
    for c in caso.correos():
        carpeta = c.get("folder", "inbox")
        fecha = _fecha_utc(c)
        clave = _clave(c["subject"], fecha)
        if clave in existentes[carpeta]:
            ids[f"{carpeta}|{clave}"] = existentes[carpeta][clave]
            print(f"  ya existe  [{CARPETAS_CORREO[carpeta]}] {c['subject']} ({c['date'][:10]})")
            continue
        if carpeta == "sentitems":
            remitente = {"emailAddress": {"name": yo["displayName"], "address": mi_correo}}
            para = direcciones(c["to"])
        else:
            remitente = direcciones(c["from"])[0]
            para = [{"emailAddress": {"name": direcciones(c["to"])[0]["emailAddress"]["name"], "address": mi_correo}}]
        msg = g.post(f"/me/mailFolders/{carpeta}/messages", {
            "subject": c["subject"], "body": {"contentType": "Text", "content": c["body"]},
            "from": remitente, "sender": remitente, "toRecipients": para,
            "singleValueExtendedProperties": [
                {"id": "Integer 0x0E07", "value": "1"},       # PR_MESSAGE_FLAGS: leído y no borrador
                {"id": "SystemTime 0x0E06", "value": fecha},  # fecha de entrega
                {"id": "SystemTime 0x0039", "value": fecha},  # fecha de envío
            ],
        })
        if carpeta == "inbox":
            g.call("PATCH", f"/me/messages/{msg['id']}", json={"isRead": False})
        ids[f"{carpeta}|{clave}"] = msg["id"]
        print(f"  creado     [{CARPETAS_CORREO[carpeta]}] {c['subject']} ({c['date'][:10]})")
    print("OK correos")


def _buscar_reunion(g, caso, r):
    dia = caso.fecha(r["start"]).astimezone(timezone.utc)
    desde, hasta = (dia - timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%SZ"), (dia + timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%SZ")
    vista = g.get(f"/me/calendarView?startDateTime={desde}&endDateTime={hasta}"
                  "&$select=id,subject,start,onlineMeeting&$top=50")["value"]
    return [e for e in vista if e.get("subject") == r["subject"]]


def _publicar(g, chat_id, mensajes):
    """Publica los mensajes con el autor y la hora simulados; no repite si ya estaban."""
    previos = g.get(f"/chats/{chat_id}/messages?$top=50")["value"]
    if any("[Simulado" in (m.get("body") or {}).get("content", "") for m in previos):
        print("    los mensajes ya estaban publicados")
        return None
    ids = []
    for autor, fecha, cuerpo in mensajes:
        parrafos = "".join(f"<p>{p}</p>" for p in cuerpo.split("\n") if p.strip())
        html = f"<p><b>[Simulado – {autor} · {fecha}]</b></p>{parrafos}"
        ids.append(g.post(f"/chats/{chat_id}/messages", {"body": {"contentType": "html", "content": html}})["id"])
        print(f"    publicado  {autor} {fecha}")
    return ids


def _chat_de_reunion(g, url):
    for _ in range(6):  # la reunión en línea puede tardar unos segundos en estar disponible
        reuniones = g.get(f"/me/onlineMeetings?$filter=JoinWebUrl eq '{quote(url, safe='')}'&$select=chatInfo")["value"]
        if reuniones:
            return reuniones[0]["chatInfo"]["threadId"]
        time.sleep(5)
    return None


def _reunion_teams(g, a, caso, r, clave, ev):
    """Devuelve el hilo del chat de la reunión de Teams. Si Exchange no generó la reunión de Teams (calendario sin
    proveedores de reuniones en línea, habitual en tenants de demo), la crea con la API de reuniones en línea y
    añade el enlace al evento del calendario."""
    teams = caso.estado.setdefault("reuniones_teams", {})
    if clave in teams:
        return teams[clave]["chat"]
    url = (ev.get("onlineMeeting") or {}).get("joinUrl")
    if url:
        return _chat_de_reunion(g, url)
    inicio, fin = caso.fecha(r["start"]), caso.fecha(r["end"])
    om = g.post("/me/onlineMeetings", {
        "subject": r["subject"],
        "startDateTime": inicio.astimezone(timezone.utc).isoformat(), "endDateTime": fin.astimezone(timezone.utc).isoformat(),
        "participants": {"attendees": [{"upn": u, "role": "attendee"} for u in caso.companeros(a)]},
    })
    enlace = om["joinWebUrl"]
    cuerpo = (caso.expandir(r.get("body", "")) + "<p>________________________________________</p>"
              f'<p><b>Reunión de Microsoft Teams</b><br><a href="{enlace}">Unirse a la reunión ahora</a></p>')
    g.call("PATCH", f"/me/events/{ev['id']}", json={
        "body": {"contentType": "HTML", "content": cuerpo},
        "location": {"displayName": "Reunión de Microsoft Teams", "locationUri": enlace}})
    teams[clave] = {"id": om["id"], "joinUrl": enlace, "chat": om["chatInfo"]["threadId"]}
    print("    reunión de Teams creada y enlazada al evento")
    return teams[clave]["chat"]


def cmd_reuniones(g, a, caso):
    ids = caso.estado.setdefault("reuniones", {})
    chats = caso.estado.setdefault("chats_reunion", {})
    asistentes = [{"emailAddress": {"address": u}, "type": "required"} for u in caso.companeros(a)]
    for r in caso.cfg.get("reuniones", []):
        clave = f"{r['subject']} · {r['start']}"
        existentes = _buscar_reunion(g, caso, r)
        if existentes:
            ev = existentes[0]
            print(f"  ya existe  {clave}")
        else:
            inicio, fin = caso.fecha(r["start"]), caso.fecha(r["end"])
            ev = g.post("/me/events", {
                "subject": r["subject"], "body": {"contentType": "HTML", "content": caso.expandir(r.get("body", ""))},
                "start": {"dateTime": inicio.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": TZ},
                "end": {"dateTime": fin.strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": TZ},
                "attendees": asistentes, "allowNewTimeProposals": False,
                # Con "location", reunión presencial; sin ella, reunión de Teams
                **({"location": {"displayName": r["location"]}, "isOnlineMeeting": False} if r.get("location")
                   else {"isOnlineMeeting": True, "onlineMeetingProvider": "teamsForBusiness"}),
            })
            print(f"  creada     {r['subject']} ({inicio:%d/%m/%Y %H:%M}, con {', '.join(caso.companeros(a))})")
        ids[clave] = ev["id"]
        if r.get("location"):
            continue
        hilo = _reunion_teams(g, a, caso, r, clave, ev)
        if r.get("chat") and clave not in chats:
            if not hilo:
                print("    AVISO: no encuentro el chat de la reunión; repite 'reuniones' en unos minutos")
                continue
            publicados = _publicar(g, hilo, caso.mensajes(r["chat"]))
            if publicados is not None:
                chats[clave] = {"chat": hilo, "mensajes": publicados}
    print("OK reuniones")


def cmd_teams(g, a, caso):
    yo = g.get("/me?$select=id")
    otros = [g.get(f"/users/{u}?$select=id,displayName") for u in caso.companeros(a)]
    estado = caso.estado.setdefault("chats", {})
    for chat in caso.cfg.get("chats", []):
        topic = chat["topic"]
        chat_id = estado.get(topic, {}).get("chat")
        if not chat_id:
            for c in g.get("/me/chats?$top=50&$select=id,topic,chatType")["value"]:
                if c.get("topic") == topic:
                    chat_id = c["id"]
                    break
        if not chat_id:
            miembro = lambda uid: {"@odata.type": "#microsoft.graph.aadUserConversationMember", "roles": ["owner"],
                                   "user@odata.bind": f"{G}/users('{uid}')"}
            chat_id = g.post("/chats", {"chatType": "group", "topic": topic,
                                        "members": [miembro(yo["id"])] + [miembro(o["id"]) for o in otros]})["id"]
            print(f"  chat creado: {topic} (con {', '.join(o['displayName'] for o in otros)})")
        else:
            print(f"  chat: {topic}")
        publicados = _publicar(g, chat_id, caso.mensajes(chat["mensajes"]))
        estado[topic] = {"chat": chat_id, "mensajes": publicados if publicados is not None
                         else estado.get(topic, {}).get("mensajes", [])}
    print("OK mensajes de Teams")


def cmd_verificar(g, a, caso):
    filas = []

    def comprobar(nombre, fn):
        try:
            fn()
        except RuntimeError as e:
            caido = bool(re.search(r"-> 5\d\d|sin respuesta", str(e)))
            filas.append((nombre, "sin servicio" if caido else "error",
                          "el servicio no responde; reinténtalo más tarde" if caido else str(e)[:80]))

    def sharepoint():
        sp = caso.estado.get("sharepoint")
        if not sp:
            filas.append(("SharePoint", "no sembrado", "-"))
            return
        n = len(list(x for x in caso.local_sp.rglob("*") if x.is_file()))
        filas.append(("SharePoint", f"{n} ficheros locales", sp["url"]))

    def correos():
        lista = caso.correos()
        for f, nombre in CARPETAS_CORREO.items():
            esperados = [c for c in lista if c.get("folder", "inbox") == f]
            if esperados:
                hay = _asuntos(g, f)
                n = sum(_clave(c["subject"], _fecha_utc(c)) in hay for c in esperados)
                filas.append((f"Correos ({nombre})", f"{n}/{len(esperados)}", ""))

    def reuniones():
        for r in caso.cfg.get("reuniones", []):
            ok = _buscar_reunion(g, caso, r)
            clave = f"{r['subject']} · {r['start']}"
            detalle = f"{r['subject']} · {caso.fecha(r['start']):%d/%m/%Y %H:%M}"
            if ok and not r.get("location"):
                con_teams = clave in caso.estado.get("reuniones_teams", {}) or (ok[0].get("onlineMeeting") or {}).get("joinUrl")
                detalle += " · Teams" if con_teams else " · SIN enlace de Teams"
            if r.get("chat") and clave in caso.estado.get("chats_reunion", {}):
                detalle += f" · {len(caso.estado['chats_reunion'][clave]['mensajes'])} mensajes en su chat"
            filas.append(("Reunión", "creada" if ok else "no existe", detalle))

    def teams():
        for chat in caso.cfg.get("chats", []):
            info = caso.estado.get("chats", {}).get(chat["topic"])
            if not info:
                filas.append(("Teams", "no sembrado", chat["topic"]))
                continue
            msgs = g.get(f"/chats/{info['chat']}/messages?$top=50")["value"]
            n = sum("[Simulado" in (m.get("body") or {}).get("content", "") for m in msgs)
            filas.append(("Teams", f"{n} mensajes", chat["topic"]))

    def mcp():
        # El contenido habla del cierre de ayer: el MCP debe tener DEMO_AS_OF = día anterior a la demo
        despliegue = caso.raiz.parent / "hospital-bed-mcp" / "deployment.json"
        if not despliegue.exists():
            return
        url = json.loads(despliegue.read_text(encoding="utf-8"))["mcp_url"].removesuffix("/mcp") + "/healthz"
        try:
            as_of = requests.get(url, timeout=30).json()["as_of"]
        except (requests.RequestException, ValueError, KeyError) as e:
            filas.append(("MCP de camas", "sin respuesta", str(e)[:80]))
            return
        esperado = (caso.fecha_demo - timedelta(days=1)).isoformat()
        filas.append(("MCP de camas", "OK" if as_of == esperado else "DESFASADO",
                      f"as_of={as_of}" + ("" if as_of == esperado else
                      f"; fija DEMO_AS_OF={esperado} (ver contenido-m365/README.md)")))

    def busquedas():
        # La búsqueda de Microsoft 365 es la que usa Work IQ: si aquí no aparece, el agente tampoco lo encontrará aún.
        for tipo, consulta in caso.cfg.get("busquedas", []):
            try:
                r = g.post("/search/query", {"requests": [{"entityTypes": [tipo], "query": {"queryString": consulta}, "size": 5}]})
                total = sum(c.get("total", 0) for h in r["value"] for c in h.get("hitsContainers", []))
                filas.append((f"Índice ({tipo})", "indexado" if total else "pendiente", f"'{consulta}': {total} resultados"))
            except RuntimeError as e:
                caido = bool(re.search(r"-> 5\d\d|sin respuesta", str(e)))
                filas.append((f"Índice ({tipo})", "sin servicio" if caido else "error", "" if caido else str(e)[:80]))

    filas.append(("Fecha de la demo", caso.fecha_demo.isoformat(), "fechas relativas: D = este día"))
    for nombre, fn in (("SharePoint", sharepoint), ("Correos", correos), ("Reuniones", reuniones), ("Teams", teams)):
        comprobar(nombre, fn)
    mcp()
    busquedas()
    print(f"\n{'Elemento':28} {'Estado':14} Detalle")
    for f in filas:
        print(f"{f[0]:28} {f[1]:14} {f[2]}")


def cmd_limpiar(g, a, caso):
    for clave, mid in caso.estado.get("correos", {}).items():
        g.call("DELETE", f"/me/messages/{mid}", ok=(204, 404))
        print(f"  borrado correo   {clave}")
    for asunto, eid in caso.estado.get("reuniones", {}).items():
        g.call("DELETE", f"/me/events/{eid}", ok=(204, 404))
        print(f"  borrada reunión  {asunto}")
    for asunto, om in caso.estado.get("reuniones_teams", {}).items():
        g.call("DELETE", f"/me/onlineMeetings/{om['id']}", ok=(204, 404))
        print(f"  borrada reunión de Teams  {asunto}")
    chats = list(caso.estado.get("chats", {}).items()) + list(caso.estado.get("chats_reunion", {}).items())
    for nombre, info in chats:
        for mid in info.get("mensajes", []):
            g.call("POST", f"/me/chats/{info['chat']}/messages/{mid}/softDelete", ok=(204, 404))
        if info.get("mensajes"):
            print(f"  borrados los mensajes de «{nombre}»")
    for k in ("correos", "reuniones", "reuniones_teams", "chats", "chats_reunion"):
        caso.estado.pop(k, None)
    print("El sitio y la carpeta de SharePoint no se borran (no dependen de la fecha); elimínalos a mano si quieres.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("caso", help="carpeta del caso (la que contiene seed/seed-config.json)")
    ap.add_argument("comando", choices=["todo", "sitio", "sharepoint", "correos", "reuniones", "teams", "verificar", "limpiar"])
    ap.add_argument("--fecha-demo", help="día de la demo, AAAA-MM-DD (por defecto, el ya sembrado o hoy)")
    ap.add_argument("--sitio", help="URL de un sitio existente; si no se indica, se usa o se crea el de seed-config.json")
    ap.add_argument("--biblioteca", help="nombre de la biblioteca (por defecto, la de documentos del sitio)")
    ap.add_argument("--companeros", nargs="+", help="UPN de los compañeros (por defecto, los de config.local.json o seed-config.json)")
    a = ap.parse_args()
    if a.fecha_demo:
        try:
            date.fromisoformat(a.fecha_demo)
        except ValueError:
            ap.error("--fecha-demo debe tener el formato AAAA-MM-DD")

    caso = Caso(Path(a.caso), a.fecha_demo)
    if a.comando in ("todo", "sitio", "reuniones", "teams") and not caso.companeros(a):
        ap.error("faltan compañeros: indícalos en config.local.json (m365.companeros) o con --companeros")
    g = Graph()
    pasos = {"sitio": cmd_sitio, "sharepoint": cmd_sharepoint, "correos": cmd_correos,
             "reuniones": cmd_reuniones, "teams": cmd_teams}
    try:
        if a.comando == "todo":
            print(f"Demo del {caso.fecha_demo:%d/%m/%Y} (D). El MCP debe tener DEMO_AS_OF={caso.fecha_demo - timedelta(days=1)}.")
            for nombre, f in pasos.items():
                print(f"\n== {nombre} ==")
                try:
                    f(g, a, caso)
                except RuntimeError as e:
                    print(f"  ERROR en {nombre}: {str(e)[:200]} (repite este paso más tarde)")
                caso.guardar()
            cmd_verificar(g, a, caso)
        else:
            {**pasos, "verificar": cmd_verificar, "limpiar": cmd_limpiar}[a.comando](g, a, caso)
    finally:
        caso.guardar()


if __name__ == "__main__":
    main()
