
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import List
from collections import deque
from threading import Lock
import time
import os
import json
import urllib.request
import urllib.parse
import urllib.error

app = FastAPI(title="ALASKA FINDER", version="5.2")

API_KEY = os.getenv("ALASKA_API_KEY")
PLACE_ID = "109983668079237"

# Reportes de Brainrots
servers = {}

# Paginacion
pagination = {"Asc": None, "Desc": None}
next_sort_order = "Asc"

# Historial de servidores
seen_server_ids = set()
seen_server_order = deque()
SEEN_LIMIT = 3000

# Proteccion 429 y cache
request_lock = Lock()
server_cache = None
cache_time = 0
CACHE_SECONDS = 60
cooldown_until = 0


class Brainrot(BaseModel):
    name: str
    income: float
    rarity: str


class ServerReport(BaseModel):
    server_id: str
    brainrots: List[Brainrot]


def remember_server(server_id):
    if server_id in seen_server_ids:
        return False

    seen_server_ids.add(server_id)
    seen_server_order.append(server_id)

    while len(seen_server_order) > SEEN_LIMIT:
        old = seen_server_order.popleft()
        seen_server_ids.discard(old)

    return True


@app.get("/", response_class=HTMLResponse)
def home():
    return """
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ALASKA FINDER 5.2</title>
<style>
*{box-sizing:border-box}
body{
margin:0;padding:15px;min-height:100vh;
font-family:Arial;color:#eafaff;
background:linear-gradient(150deg,#04152d,#07517c,#62bce0)
}
main{max-width:650px;margin:auto}
header{text-align:center;padding:20px}
h1{font-size:36px;color:#e4faff;text-shadow:0 0 18px #80ddff}
.panel{
background:#082b49e8;border:1px solid #8cddff;
border-radius:17px;padding:18px;margin:16px 0;
box-shadow:0 0 20px #64d7ff30
}
h2{color:#a9eaff}
button,.join{
display:inline-block;padding:13px 15px;margin:5px;
border:0;border-radius:10px;
background:linear-gradient(90deg,#a5eaff,#e6fbff);
color:#073052;font-weight:bold;text-decoration:none;
cursor:pointer
}
input{
width:100%;padding:13px;border-radius:10px;
border:1px solid #8cddff;background:#082b49;
color:white;font-size:17px
}
#status,#brainrotStatus{color:#bdeaff;margin:15px 0}
.server{
border:1px solid #4e9fc6;border-radius:12px;
padding:14px;margin:12px 0;background:#23648c55
}
.small{font-size:13px;color:#b9dcec}
</style>
</head>
<body>
<main>
<header>
<h1>❄ ALASKA FINDER ❄</h1>
<div>STEAL A BRAINROT • SERVER FINDER</div>
<div>VERSION 5.2</div>
</header>

<section class="panel">
<h2>🏔 BUSCADOR DE SERVIDORES</h2>
<button id="searchButton" onclick="buscarServidores()">
❄ BUSCAR SERVIDORES
</button>
<button onclick="limpiarLista()">LIMPIAR</button>
<div id="status">Esperando búsqueda...</div>
<div id="servers"></div>
<p class="small">Los resultados se guardan temporalmente para reducir consultas.</p>
</section>

<section class="panel">
<h2>💎 FILTRO DE BRAINROTS</h2>
<label>Ingreso mínimo en millones por segundo</label>
<input id="incomeNumber" type="number"
min="0" step="any" value="50">
<p class="small">50 = 50M/s. 1000 = 1B/s.</p>
<button onclick="buscarBrainrots()">BUSCAR BRAINROTS</button>
<div id="brainrotStatus"></div>
<div id="brainrots"></div>
</section>

<section class="panel">
<h2>🌨 INFORMACIÓN</h2>
<p>Buscador de servidores públicos y reportes recibidos.</p>
<p class="small">
Los Brainrots necesitan reportes enviados por un cliente autorizado.
No se detectan automáticamente mediante la lista pública de Roblox.
</p>
<a class="join" href="/docs">ABRIR API</a>
</section>
</main>

<script>
let searching = false;

function limpiarLista(){
document.getElementById("servers").innerHTML="";
document.getElementById("status").textContent="Lista limpiada.";
}

async function buscarServidores(){
if(searching)return;
searching=true;

const status=document.getElementById("status");
const area=document.getElementById("servers");
const button=document.getElementById("searchButton");

button.disabled=true;
status.textContent="❄ Buscando servidores...";

try{
const response=await fetch("/servers?pages=1");
const data=await response.json();

if(!response.ok){
throw new Error(data.detail||"Error consultando servidores");
}

status.textContent=
"🏔 Nuevos: "+data.new_total+
" • Revisados: "+data.scanned_total+
(data.cached?" • Caché":"");

data.servers.forEach((server,index)=>{
const card=document.createElement("div");
card.className="server";

const title=document.createElement("strong");
title.textContent="❄ Servidor "+(index+1);

const players=document.createElement("p");
players.textContent="Jugadores: "+
server.players+" / "+server.max_players;

const link=document.createElement("a");
link.className="join";
link.href=server.join_url;
link.textContent="JOIN";

card.append(title,players,link);
area.appendChild(card);
});

if(data.new_total===0){
status.textContent+=" • No hay IDs nuevos en esta consulta.";
}

}catch(error){
status.textContent="⚠ "+error.message;
}finally{
searching=false;
button.disabled=false;
}
}

async function buscarBrainrots(){
const status=document.getElementById("brainrotStatus");
const area=document.getElementById("brainrots");
const millions=Number(document.getElementById("incomeNumber").value);

area.innerHTML="";

if(!Number.isFinite(millions)||millions<0){
status.textContent="Cantidad no válida.";
return;
}

status.textContent="Buscando reportes...";

try{
const response=await fetch(
"/find?min_income="+encodeURIComponent(millions*1000000)
);
const data=await response.json();

if(!response.ok)throw new Error(data.detail||"Error");

status.textContent="💎 Resultados: "+data.total;

data.results.forEach(item=>{
const card=document.createElement("div");
card.className="server";
card.textContent=item.name+" • "+
Number(item.income).toLocaleString()+"/s • "+
item.rarity;
area.appendChild(card);
});

if(data.total===0){
area.textContent="No hay reportes que alcancen ese mínimo.";
}
}catch(error){
status.textContent="⚠ "+error.message;
}
}

// Una busqueda inicial y despues cada 90 segundos
buscarServidores();
setInterval(buscarServidores,90000);
</script>
</body>
</html>
"""


@app.get("/servers")
def public_servers(
    pages: int = Query(default=1, ge=1, le=3)
):
    global next_sort_order
    global server_cache, cache_time, cooldown_until

    # Evitar consultas simultaneas
    if not request_lock.acquire(blocking=False):
        if server_cache:
            return {**server_cache, "cached": True}
        raise HTTPException(
            status_code=429,
            detail="Busqueda en curso. Intenta mas tarde."
        )

    try:
        now = time.time()

        # Reutilizar cache
        if server_cache and now - cache_time < CACHE_SECONDS:
            return {**server_cache, "cached": True}

        # Respetar cooldown de Roblox
        if now < cooldown_until:
            if server_cache:
                return {**server_cache, "cached": True}
            wait = int(cooldown_until - now) + 1
            raise HTTPException(
                status_code=429,
                detail=f"Roblox esta limitando consultas. Espera {wait} segundos."
            )

        sort_order = next_sort_order
        cursor = pagination[sort_order]

        results = []
        scanned_ids = set()
        pages_scanned = 0

        for _ in range(pages):
            params = {
                "sortOrder": sort_order,
                "limit": "100",
                "excludeFullGames": "true"
            }

            if cursor:
                params["cursor"] = cursor

            url = (
                "https://games.roblox.com/v1/games/"
                + PLACE_ID
                + "/servers/Public?"
                + urllib.parse.urlencode(params)
            )

            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "ALASKA-FINDER/5.2",
                    "Accept": "application/json"
                }
            )

            try:
                with urllib.request.urlopen(
                    request, timeout=20
                ) as response:
                    data = json.loads(
                        response.read().decode()
                    )

            except urllib.error.HTTPError as error:
                if error.code == 429:
                    retry = error.headers.get("Retry-After", "60")
                    try:
                        wait = max(60, int(retry))
                    except ValueError:
                        wait = 60

                    cooldown_until = time.time() + wait

                    if server_cache:
                        return {
                            **server_cache,
                            "cached": True,
                            "notice": "Roblox limita consultas. Mostrando cache."
                        }

                    raise HTTPException(
                        status_code=429,
                        detail=f"Roblox pide esperar {wait} segundos."
                    )

                raise HTTPException(
                    status_code=502,
                    detail=f"Roblox respondio HTTP {error.code}"
                )

            pages_scanned += 1

            for server in data.get("data", []):
                server_id = server.get("id")

                if not server_id or server_id in scanned_ids:
                    continue

                scanned_ids.add(server_id)

                if remember_server(server_id):
                    results.append({
                        "server_id": server_id,
                        "players": server.get("playing"),
                        "max_players": server.get("maxPlayers"),
                        "join_url": (
                            "roblox://experiences/start?placeId="
                            + PLACE_ID
                            + "&gameInstanceId="
                            + urllib.parse.quote(server_id)
                        )
                    })

            cursor = data.get("nextPageCursor")

            if not cursor:
                break

        pagination[sort_order] = cursor
        next_sort_order = (
            "Desc" if sort_order == "Asc" else "Asc"
        )

        output = {
            "name": "ALASKA FINDER",
            "version": "5.2",
            "total": len(results),
            "new_total": len(results),
            "scanned_total": len(scanned_ids),
            "pages_scanned": pages_scanned,
            "sort_order": sort_order,
            "has_more": bool(cursor),
            "cached": False,
            "servers": results
        }

        server_cache = output
        cache_time = time.time()

        return output

    finally:
        request_lock.release()


@app.post("/report")
def report(
    data: ServerReport,
    x_api_key: str = Header(default="")
):
    if not API_KEY or x_api_key != API_KEY:
        raise HTTPException(
            status_code=401,
            detail="Invalid API key"
        )

    servers[data.server_id] = {
        "brainrots": [
            b.model_dump() for b in data.brainrots
        ],
        "updated": time.time()
    }

    return {"success": True}


@app.get("/find")
def find(
    min_income: float = Query(default=40000000, ge=0)
):
    results = []
    now = time.time()

    for server_id, server in list(servers.items()):
        if now - server["updated"] > 120:
            continue

        for brainrot in server["brainrots"]:
            if brainrot["income"] >= min_income:
                results.append({
                    **brainrot,
                    "server_id": server_id
                })

    results.sort(
        key=lambda item: item["income"],
        reverse=True
    )

    return {
        "name": "ALASKA FINDER",
        "version": "5.2",
        "total": len(results),
        "minimum_income": min_income,
        "results": results
    }
