from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List
from collections import deque
import time
import os
import json
import urllib.request
import urllib.parse
import urllib.error

app = FastAPI(title="ALASKA FINDER", version="5.0")

API_KEY = os.getenv("ALASKA_API_KEY")
PLACE_ID = "109983668079237"

# Reportes enviados por el cliente/ejecutor. Se conservan durante 120 segundos.
servers = {}

# Estado de paginación: Roblox entrega cursores para recorrer distintas páginas.
pagination = {"Asc": None, "Desc": None}
next_sort_order = "Asc"

# Evita volver a mostrar IDs que ya aparecieron recientemente.
seen_server_ids = set()
seen_server_order = deque()
SEEN_LIMIT = 3000


class Brainrot(BaseModel):
    name: str
    income: float
    rarity: str


class ServerReport(BaseModel):
    server_id: str
    brainrots: List[Brainrot]


def remember_server(server_id: str) -> bool:
    """Devuelve True si el servidor es nuevo en el historial reciente."""
    if server_id in seen_server_ids:
        return False
    seen_server_ids.add(server_id)
    seen_server_order.append(server_id)
    while len(seen_server_order) > SEEN_LIMIT:
        old_id = seen_server_order.popleft()
        seen_server_ids.discard(old_id)
    return True


@app.get("/", response_class=HTMLResponse)
def home():
    return """
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ALASKA FINDER</title>
<style>
* { box-sizing: border-box; }
body {
    margin: 0; min-height: 100vh; font-family: Arial, sans-serif;
    color: #eafaff;
    background: linear-gradient(160deg,#061b35,#0b4770,#62bce0);
    overflow-x: hidden;
}
.snow {
    position: fixed; inset: 0; pointer-events: none; opacity: .7;
    background-image:
      radial-gradient(3px 3px at 20px 30px,white,transparent),
      radial-gradient(2px 2px at 80px 100px,white,transparent),
      radial-gradient(3px 3px at 150px 60px,white,transparent);
    background-size: 200px 180px;
    animation: snowfall 9s linear infinite;
}
@keyframes snowfall {
    from { background-position: 0 0; }
    to { background-position: 0 500px; }
}
header { text-align: center; padding: 35px 15px 20px; }
h1 {
    margin: 0; font-size: clamp(34px,8vw,60px); letter-spacing: 4px;
    color: #dffaff; text-shadow: 0 0 20px #7bdfff;
}
.subtitle { color: #bcecff; letter-spacing: 2px; margin-top: 12px; }
.mountains {
    height: 75px;
    background: linear-gradient(135deg,transparent 35%,#e8faff 36% 48%,transparent 49%),
                linear-gradient(45deg,transparent 35%,#b9eaff 36% 48%,transparent 49%);
    background-size: 180px 100px; opacity: .8;
}
main { width: min(900px,92%); margin: auto; padding-bottom: 40px; }
.panel {
    background: rgba(5,30,57,.84); border: 1px solid #8cddff;
    border-radius: 20px; padding: 20px;
    box-shadow: 0 0 25px rgba(95,210,255,.2); margin-bottom: 20px;
}
h2 { color: #a9eaff; margin-top: 0; }
button, .join {
    display: inline-block; border: 0; border-radius: 12px;
    padding: 13px 17px; background: linear-gradient(90deg,#a5eaff,#e6fbff);
    color: #073052; font-weight: bold; text-decoration: none;
    cursor: pointer; margin: 5px 4px;
}
button:hover, .join:hover { filter: brightness(1.12); }
button:disabled { opacity: .6; cursor: wait; }
#status, #brainrotStatus { color: #bdeaff; margin: 15px 0; }
.server {
    border: 1px solid #4e9fc6; border-radius: 12px; padding: 15px;
    margin-top: 12px; background: rgba(35,100,140,.25);
}
.small { color: #b9dcec; font-size: 13px; }
label { display:block; margin: 12px 0 6px; color:#c9f1ff; }
input {
    width:100%; padding:13px; border-radius:10px;
    border:1px solid #8cddff; background:#082b49; color:white; font-size:17px;
}
input[type=range] { padding:0; accent-color:#9be7ff; }
.value { font-size:24px; color:#8de0ff; font-weight:bold; }
.row { display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
.row > * { flex:1; min-width:110px; }
footer { text-align:center; color:#c5eaff; padding:20px; font-size:13px; }
</style>
</head>
<body>
<div class="snow"></div>
<header>
    <h1>❄ ALASKA FINDER ❄</h1>
    <div class="subtitle">STEAL A BRAINROT • SERVER FINDER</div>
</header>
<div class="mountains"></div>
<main>
    <section class="panel">
        <h2>🏔 BUSCADOR DE SERVIDORES</h2>
        <p>Busca páginas nuevas de servidores públicos y evita repetir los IDs vistos recientemente.</p>
        <div class="row">
            <button id="searchButton" onclick="buscarServidores()">❄ BUSCAR MÁS SERVIDORES</button>
            <button onclick="limpiarLista()">LIMPIAR LISTA</button>
        </div>
        <div id="status">Esperando búsqueda...</div>
        <div id="servers"></div>
        <p class="small">La búsqueda automática se actualiza cada 45 segundos. Roblox puede limitar las consultas.</p>
    </section>

    <section class="panel">
        <h2>💎 FILTRO DE BRAINROTS</h2>
        <label for="incomeInput">Ingreso mínimo (millones por segundo)</label>
        <div class="value" id="incomeLabel">50M/s</div>
        <input id="incomeInput" type="range" min="1" max="1000" step="1" value="50"
               oninput="actualizarIngreso(this.value)">
        <div class="row">
            <input id="incomeNumber" type="number" min="0.01" step="any" value="50"
                   aria-label="Ingreso mínimo en millones"
                   onchange="actualizarIngreso(this.value)">
            <button onclick="buscarBrainrots()">BUSCAR BRAINROTS</button>
        </div>
        <p class="small">Puedes escribir cualquier cantidad. Ejemplo: 50 = 50M/s; 1000 = 1B/s.</p>
        <div id="brainrotStatus"></div>
        <div id="brainrots"></div>
    </section>

    <section class="panel">
        <h2>🌨 INFORMACIÓN</h2>
        <p>ALASKA FINDER consulta servidores públicos de Roblox y reportes de Brainrots enviados mediante la API.</p>
        <p class="small">La API pública de Roblox no muestra automáticamente los Brainrots que otros jugadores tienen en sus bases. El filtro solo encuentra reportes recibidos y vigentes.</p>
        <a class="join" href="/docs">ABRIR API</a>
    </section>
</main>
<footer>❄ ALASKA FINDER 5.0 • EXPLORA EL HIELO ❄</footer>
<script>
let refreshTimer = null;
let searching = false;

function actualizarIngreso(value) {
    let n = Number(value);
    if (!Number.isFinite(n) || n < 0) n = 0;
    document.getElementById("incomeInput").value = Math.min(1000, Math.max(1, n));
    document.getElementById("incomeNumber").value = n;
    let shown = n >= 1000 ? (n / 1000).toLocaleString() + "B" : n.toLocaleString() + "M";
    document.getElementById("incomeLabel").textContent = shown + "/s";
}

function limpiarLista() {
    document.getElementById("servers").innerHTML = "";
    document.getElementById("status").textContent = "Lista visual limpiada. El historial anti-repetidos del servidor se conserva.";
}

async function buscarServidores() {
    if (searching) return;
    searching = true;
    const status = document.getElementById("status");
    const area = document.getElementById("servers");
    const button = document.getElementById("searchButton");
    button.disabled = true;
    status.textContent = "❄ Buscando páginas de servidores...";
    try {
        const response = await fetch("/servers?pages=5");
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Error consultando Roblox");

        status.textContent = "🏔 Nuevos: " + data.new_total +
            " • Revisados: " + data.scanned_total +
            " • Páginas: " + data.pages_scanned +
            " • Orden: " + data.sort_order;

        data.servers.forEach((server, index) => {
            const card = document.createElement("div");
            card.className = "server";
            const title = document.createElement("strong");
            title.textContent = "❄ Servidor nuevo " + (index + 1);
            const players = document.createElement("p");
            players.textContent = "Jugadores: " + server.players + " / " + server.max_players;
            const link = document.createElement("a");
            link.className = "join";
            link.href = server.join_url;
            link.textContent = "ENTRAR AL SERVIDOR";
            card.append(title, players, link);
            area.appendChild(card);
        });
        if (data.new_total === 0) {
            status.textContent += " • No aparecieron IDs nuevos en esta consulta. Intenta de nuevo más tarde.";
        }
    } catch (error) {
        status.textContent = "⚠ " + error.message;
    } finally {
        searching = false;
        button.disabled = false;
    }
}

async function buscarBrainrots() {
    const status = document.getElementById("brainrotStatus");
    const area = document.getElementById("brainrots");
    status.textContent = "Buscando reportes...";
    area.innerHTML = "";
    const millions = Number(document.getElementById("incomeNumber").value);
    if (!Number.isFinite(millions) || millions < 0) {
        status.textContent = "⚠ Escribe un mínimo válido.";
        return;
    }
    try {
        const response = await fetch("/find?min_income=" + encodeURIComponent(millions * 1000000));
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Error");
        status.textContent = "💎 Resultados encontrados: " + data.total +
            " • Mínimo: " + millions.toLocaleString() + "M/s";
        data.results.forEach(item => {
            const card = document.createElement("div");
            card.className = "server";
            card.textContent = item.name + " • " +
                item.income.toLocaleString() + "/s • " + item.rarity;
            area.appendChild(card);
        });
        if (data.total === 0) area.textContent = "Todavía no hay Brainrots reportados que alcancen ese mínimo.";
    } catch (error) {
        status.textContent = "⚠ " + error.message;
    }
}

// Actualiza los resultados de servidores automáticamente cada 45 segundos.
refreshTimer = setInterval(buscarServidores, 45000);
</script>
</body>
</html>
"""


@app.get("/servers")
def public_servers(pages: int = Query(default=5, ge=1, le=10)):
    global next_sort_order

    sort_order = next_sort_order
    next_sort_order = "Desc" if sort_order == "Asc" else "Asc"
    cursor = pagination[sort_order]
    results = []
    scanned_ids = set()
    pages_scanned = 0

    try:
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
                headers={"User-Agent": "ALASKA-FINDER/5.0"}
            )
            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode())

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
                # Se llegó al final de este orden; la próxima vuelta comienza desde el inicio.
                break

        pagination[sort_order] = cursor
        return {
            "name": "ALASKA FINDER",
            "total": len(results),
            "new_total": len(results),
            "scanned_total": len(scanned_ids),
            "pages_scanned": pages_scanned,
            "sort_order": sort_order,
            "has_more": bool(cursor),
            "servers": results
        }

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail="No se pudo consultar Roblox: " + str(error)
        )


@app.post("/report")
def report(data: ServerReport, x_api_key: str = Header(default="")):
    if not API_KEY or x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")

    servers[data.server_id] = {
        "brainrots": [b.model_dump() for b in data.brainrots],
        "updated": time.time()
    }
    return {"success": True}


@app.get("/find")
def find(min_income: float = Query(default=40000000, ge=0)):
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

    results.sort(key=lambda item: item["income"], reverse=True)
    return {
        "name": "ALASKA FINDER",
        "total": len(results),
        "minimum_income": min_income,
        "results": results
    }
