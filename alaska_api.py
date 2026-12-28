
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List
import time
import os
import json
import urllib.request
import urllib.parse

app = FastAPI(title="ALASKA FINDER", version="4.0")

API_KEY = os.getenv("ALASKA_API_KEY")
PLACE_ID = "109983668079237"
servers = {}


class Brainrot(BaseModel):
    name: str
    income: float
    rarity: str


class ServerReport(BaseModel):
    server_id: str
    brainrots: List[Brainrot]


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
    margin: 0;
    min-height: 100vh;
    font-family: Arial, sans-serif;
    color: #eafaff;
    background: linear-gradient(160deg,#061b35,#0b4770,#62bce0);
    overflow-x: hidden;
}
.snow {
    position: fixed;
    inset: 0;
    pointer-events: none;
    opacity: .7;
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
header {
    text-align: center;
    padding: 45px 15px 25px;
}
h1 {
    margin: 0;
    font-size: clamp(34px,8vw,60px);
    letter-spacing: 4px;
    color: #dffaff;
    text-shadow: 0 0 20px #7bdfff;
}
.subtitle {
    color: #bcecff;
    letter-spacing: 3px;
    margin-top: 12px;
}
.mountains {
    height: 95px;
    background: linear-gradient(135deg,transparent 35%,#e8faff 36% 48%,transparent 49%),
                linear-gradient(45deg,transparent 35%,#b9eaff 36% 48%,transparent 49%);
    background-size: 180px 100px;
    opacity: .8;
}
main {
    width: min(900px,92%);
    margin: auto;
    padding-bottom: 40px;
}
.panel {
    background: rgba(5,30,57,.78);
    border: 1px solid #8cddff;
    border-radius: 20px;
    padding: 24px;
    box-shadow: 0 0 25px rgba(95,210,255,.2);
    margin-bottom: 20px;
}
h2 { color: #a9eaff; margin-top: 0; }
button, .join {
    display: inline-block;
    border: 0;
    border-radius: 12px;
    padding: 14px 20px;
    background: linear-gradient(90deg,#a5eaff,#e6fbff);
    color: #073052;
    font-weight: bold;
    text-decoration: none;
    cursor: pointer;
    margin: 5px 4px;
}
button:hover, .join:hover { filter: brightness(1.12); }
#status { color: #bdeaff; margin: 15px 0; }
.server {
    border: 1px solid #4e9fc6;
    border-radius: 12px;
    padding: 15px;
    margin-top: 12px;
    background: rgba(35,100,140,.25);
}
.small { color: #b9dcec; font-size: 13px; }
footer {
    text-align: center;
    color: #c5eaff;
    padding: 20px;
    font-size: 13px;
}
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
        <p>Encuentra servidores públicos disponibles.</p>
        <button onclick="buscarServidores()">❄ BUSCAR SERVIDORES</button>
        <div id="status">Esperando búsqueda...</div>
        <div id="servers"></div>
    </section>

    <section class="panel">
        <h2>💎 BRAINROT FINDER</h2>
        <p>Busca reportes de Brainrots que generen más de 40M/s.</p>
        <button onclick="buscarBrainrots()">BUSCAR BRAINROTS</button>
        <div id="brainrotStatus"></div>
        <div id="brainrots"></div>
    </section>

    <section class="panel">
        <h2>🌨 INFORMACIÓN</h2>
        <p>ALASKA FINDER permite consultar servidores públicos
        de Roblox y buscar Brainrots que hayan sido reportados
        mediante la API.</p>
        <p class="small">La API pública de Roblox no permite ver
        automáticamente los Brainrots que otros jugadores tienen
        en sus bases.</p>
        <a class="join" href="/docs">ABRIR API</a>
    </section>
</main>

<footer>❄ ALASKA FINDER 4.0 • EXPLORA EL HIELO ❄</footer>

<script>
async function buscarServidores() {
    const status = document.getElementById("status");
    const area = document.getElementById("servers");
    status.textContent = "❄ Buscando servidores...";
    area.innerHTML = "";

    try {
        const response = await fetch("/servers");
        if (!response.ok) throw new Error("Error consultando Roblox");
        const data = await response.json();

        status.textContent = "🏔 Servidores encontrados: " + data.total;

        data.servers.forEach((server, index) => {
            const card = document.createElement("div");
            card.className = "server";

            const title = document.createElement("strong");
            title.textContent = "❄ Servidor " + (index + 1);

            const players = document.createElement("p");
            players.textContent = "Jugadores: " + server.players +
                " / " + server.max_players;

            const link = document.createElement("a");
            link.className = "join";
            link.href = server.join_url;
            link.textContent = "ENTRAR AL SERVIDOR";

            card.append(title, players, link);
            area.appendChild(card);
        });
    } catch (error) {
        status.textContent = "⚠ No se pudieron cargar los servidores.";
    }
}

async function buscarBrainrots() {
    const status = document.getElementById("brainrotStatus");
    const area = document.getElementById("brainrots");
    status.textContent = "Buscando reportes...";
    area.innerHTML = "";

    try {
        const response = await fetch("/find?min_income=40000000");
        if (!response.ok) throw new Error("Error");
        const data = await response.json();

        status.textContent = "💎 Resultados encontrados: " + data.total;

        data.results.forEach(item => {
            const card = document.createElement("div");
            card.className = "server";
            card.textContent = item.name + " • " +
                item.income.toLocaleString() + "/s • " + item.rarity;
            area.appendChild(card);
        });

        if (data.total === 0) {
            area.textContent = "Todavía no hay Brainrots reportados.";
        }
    } catch (error) {
        status.textContent = "⚠ No se pudieron cargar los reportes.";
    }
}
</script>
</body>
</html>
"""


@app.get("/servers")
def public_servers():
    url = (
        "https://games.roblox.com/v1/games/"
        + PLACE_ID
        + "/servers/Public?sortOrder=Asc&limit=100&excludeFullGames=true"
    )

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ALASKA-FINDER/4.0"}
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode())

        results = []

        for server in data.get("data", []):
            server_id = server.get("id")
            if not server_id:
                continue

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

        return {
            "name": "ALASKA FINDER",
            "total": len(results),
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
def find(min_income: float = 40000000):
    results = []

    for server_id, server in list(servers.items()):
        if time.time() - server["updated"] > 120:
            continue

        for brainrot in server["brainrots"]:
            if brainrot["income"] > min_income:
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
