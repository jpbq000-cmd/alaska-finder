from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import List
from collections import deque
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote
import urllib.request
import json
import os
import time

app = FastAPI(title="ALASKA FINDER", version="7.0")

PLACE_ID = "109983668079237"
API_KEY = os.getenv("ALASKA_API_KEY")
REPORT_TTL = 120
SEEN_LIMIT = 3000

reports = {}
seen_ids = set()
seen_order = deque()

pagination = {"Asc": None, "Desc": None}
next_sort_order = "Asc"


class Brainrot(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    income: float = Field(gt=0)
    rarity: str = Field(default="Unknown", max_length=50)


class ServerReport(BaseModel):
    server_id: str = Field(min_length=1, max_length=100)
    brainrots: List[Brainrot]


def remember_server(server_id):
    if server_id in seen_ids:
        return False

    seen_ids.add(server_id)
    seen_order.append(server_id)

    while len(seen_order) > SEEN_LIMIT:
        old = seen_order.popleft()
        seen_ids.discard(old)

    return True


def get_report(server_id):
    report = reports.get(server_id)

    if not report:
        return None

    if time.time() - report["updated"] > REPORT_TTL:
        reports.pop(server_id, None)
        return None

    return report


@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <!DOCTYPE html>
    <html lang="es">
    <head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>ALASKA FINDER 7.0</title>
    <style>
    *{box-sizing:border-box}
    body{
      margin:0;background:#07111f;color:#eaf6ff;
      font-family:Arial,sans-serif;padding:20px
    }
    .panel{
      max-width:650px;margin:auto;background:#101f32;
      border:1px solid #245078;border-radius:15px;padding:20px
    }
    h1{color:#8bdcff;text-align:center;margin:5px}
    .sub{text-align:center;color:#91a9bd;font-size:13px}
    input,button{
      width:100%;padding:12px;margin-top:10px;
      border-radius:9px;border:1px solid #315779;
      background:#0a1727;color:white
    }
    button{
      background:#147eb5;border:0;font-weight:bold;
      cursor:pointer
    }
    .server{
      background:#0a1727;border:1px solid #25435e;
      border-radius:10px;padding:12px;margin-top:10px
    }
    .join{display:block;text-align:center;background:#147eb5;
      color:white;text-decoration:none;padding:10px;
      border-radius:8px;margin-top:10px}
    .muted{color:#91a9bd;font-size:12px}
    </style>
    </head>
    <body>
    <div class="panel">
      <h1>❄ ALASKA FINDER 7.0</h1>
      <div class="sub">PUBLIC SERVER SCANNER</div>
      <input id="minimum" type="number" value="100000000"
        placeholder="Ingreso mínimo">
      <button onclick="scan()">BUSCAR SERVIDORES</button>
      <div id="status" class="muted"></div>
      <div id="results"></div>
    </div>
    <script>
    async function scan(){
      const status=document.getElementById('status');
      const results=document.getElementById('results');
      status.textContent='Consultando servidores públicos...';
      results.innerHTML='';
      try{
        const r=await fetch('/servers?pages=5');
        const data=await r.json();
        if(!r.ok) throw new Error(data.detail||'Error');
        const min=Number(document.getElementById('minimum').value);
        let count=0;
        for(const s of data.servers){
          const matches=(s.brainrots||[]).filter(b=>b.income>=min);
          const div=document.createElement('div');
          div.className='server';
          div.innerHTML=
            '<b>Servidor público</b><br>'+
            '<span class="muted">Jugadores: '+s.players+
            '/'+s.max_players+'</span><br>'+
            '<span class="muted">'+
            (matches.length?'Brainrots reportados: '+matches.length:
            'Sin reportes verificados')+'</span>'+
            '<a class="join" target="_blank" rel="noopener" href="'+
            s.join_url+'">JOIN</a>';
          results.appendChild(div);
          count++;
        }
        status.textContent='Servidores consultados: '+count+
          ' | Páginas: '+data.pages_scanned;
      }catch(e){
        status.textContent='Error: '+e.message;
      }
    }
    </script>
    </body>
    </html>
    """


@app.get("/health")
def health():
    return {
        "status": "online",
        "name": "ALASKA FINDER",
        "version": "7.0"
    }


@app.get("/servers")
def public_servers(
    pages: int = Query(default=5, ge=1, le=10),
    min_income: float = Query(default=100000000, ge=0)
):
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
                + urlencode(params)
            )

            request = urllib.request.Request(
                url,
                headers={"User-Agent": "ALASKA-FINDER/7.0"}
            )

            with urllib.request.urlopen(request, timeout=20) as response:
                data = json.loads(response.read().decode())

            pages_scanned += 1

            for server in data.get("data", []):
                server_id = server.get("id")

                if not server_id or server_id in scanned_ids:
                    continue

                scanned_ids.add(server_id)
                report = get_report(server_id)

                brainrots = []
                if report:
                    brainrots = [
                        b for b in report["brainrots"]
                        if b["income"] >= min_income
                    ]

                results.append({
                    "server_id": server_id,
                    "players": server.get("playing", 0),
                    "max_players": server.get("maxPlayers", 0),
                    "has_report": report is not None,
                    "brainrots": brainrots,
                    "join_url": (
                        "https://www.roblox.com/games/start?"
                        "placeId=" + PLACE_ID +
                        "&gameInstanceId=" + quote(server_id)
                    )
                })

            cursor = data.get("nextPageCursor")

            if not cursor:
                break

        pagination[sort_order] = cursor

        return {
            "name": "ALASKA FINDER",
            "version": "7.0",
            "minimum_income": min_income,
            "total": len(results),
            "pages_scanned": pages_scanned,
            "sort_order": sort_order,
            "has_more": bool(cursor),
            "servers": results
        }

    except HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail="Roblox respondió HTTP " + str(error.code)
        )
    except URLError as error:
        raise HTTPException(
            status_code=502,
            detail="Error de conexión con Roblox: " + str(error)
        )
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail="Error consultando servidores: " + str(error)
        )


@app.post("/report")
def report(
    data: ServerReport,
    x_api_key: str = Header(default="")
):
    if not API_KEY or x_api_key != API_KEY:
        raise HTTPException(
            status_code=401,
            detail="API key incorrecta"
        )

    reports[data.server_id] = {
        "brainrots": [
            b.model_dump() for b in data.brainrots
        ],
        "updated": time.time()
    }

    return {"success": True, "reported": len(data.brainrots)}


@app.get("/find")
def find(
    min_income: float = Query(default=100000000, ge=0)
):
    results = []
    now = time.time()

    for server_id in list(reports.keys()):
        report_data = get_report(server_id)

        if not report_data:
            continue

        for brainrot in report_data["brainrots"]:
            if brainrot["income"] >= min_income:
                results.append({
                    **brainrot,
                    "server_id": server_id,
                    "join_url": (
                        "https://www.roblox.com/games/start?"
                        "placeId=" + PLACE_ID +
                        "&gameInstanceId=" + quote(server_id)
                    )
                })

    results.sort(
        key=lambda item: item["income"],
        reverse=True
    )

    return {
        "name": "ALASKA FINDER",
        "minimum_income": min_income,
        "total": len(results),
        "results": results
    }
