
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import Optional
from threading import Lock
from collections import deque
import urllib.request
import urllib.parse
import urllib.error
import json
import time
import os

app = FastAPI(title="ALASKA FINDER", version="5.4")

PLACE_ID = "109983668079237"
API_KEY = os.getenv("ALASKA_API_KEY", "")

CACHE_SECONDS = 60
REPORT_TTL = 300

cache = {"time": 0, "servers": []}
reports = deque(maxlen=1000)
request_lock = Lock()
last_request = 0
blocked_until = 0


class Report(BaseModel):
    job_id: str
    income: float = Field(ge=0)
    brainrot: str = Field(min_length=1, max_length=100)
    playing: Optional[int] = Field(default=None, ge=0)
    max_players: Optional[int] = Field(default=None, ge=0)


def roblox_request(url):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ALASKA-FINDER/5.4",
            "Accept": "application/json"
        }
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def join_url(job_id):
    return (
        "https://www.roblox.com/games/start?placeId="
        + PLACE_ID
        + "&gameInstanceId="
        + urllib.parse.quote(job_id)
    )


@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse(r"""
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ALASKA FINDER 5.4</title>
<style>
*{box-sizing:border-box}
body{
 margin:0;padding:20px 10px;min-height:100vh;
 background:linear-gradient(145deg,#041321,#103650,#176b89);
 color:#eafaff;font-family:Arial,sans-serif
}
main{max-width:650px;margin:auto}
.panel{
 padding:22px;background:#071b2dee;
 border:1px solid #7bdfff;border-radius:20px;
 box-shadow:0 0 30px #36caff33
}
h1{text-align:center;color:#b9efff;letter-spacing:3px}
.sub{text-align:center;color:#9bdcf2}
label{display:block;margin-top:15px}
input{
 width:100%;padding:13px;margin-top:8px;
 background:#061727;color:white;
 border:1px solid #75dfff;border-radius:10px;font-size:17px
}
button{
 padding:13px;border:0;border-radius:11px;
 background:linear-gradient(135deg,#a4efff,#268cb9);
 color:#052033;font-weight:bold;font-size:15px;
 cursor:pointer
}
.row{display:flex;gap:10px;margin-top:15px}
.row button{flex:1}
.status{margin-top:15px;white-space:pre-wrap;color:#b8efff}
.server{
 background:#102b40;border:1px solid #4ebbd877;
 border-radius:13px;padding:15px;margin-top:13px
}
.name{font-size:19px;color:#b9efff;font-weight:bold}
.info{color:#c8e9f5;line-height:1.7}
.join{
 display:inline-block;margin-top:10px;padding:10px 18px;
 background:#8deaff;border-radius:9px;color:#052033;
 text-decoration:none;font-weight:bold
}
.small{font-size:12px;color:#8ebbd0;line-height:1.5}
</style>
</head>
<body>
<main>
<div class="panel">
<h1>❄ ALASKA FINDER ❄</h1>
<p class="sub">SERVER SCANNER · VERSION 5.4</p>

<label>Ingreso mínimo en millones por segundo</label>
<input id="income" type="number" min="0" step="1" value="50">

<div class="row">
<button id="search" onclick="buscarServidores()">SERVIDORES</button>
<button onclick="buscarBrainrots()">BRAINROTS</button>
</div>

<div id="status" class="status">❄ Sistema listo.</div>
<div id="results"></div>

<p class="small">
Los servidores muestran jugadores disponibles.
Los Brainrots e ingresos requieren reportes reales.
</p>
</div>
</main>

<script>
const statusBox=document.getElementById("status");
const results=document.getElementById("results");

function errorText(data){
 const d=data && data.detail;
 if(typeof d==="string")return d;
 if(d!==undefined && d!==null)return JSON.stringify(d);
 return JSON.stringify(data)||"Error desconocido";
}

async function getJSON(url){
 const response=await fetch(url);
 let data;
 try{data=await response.json()}
 catch(e){throw new Error("Respuesta inválida")}
 if(!response.ok)throw new Error(errorText(data));
 return data;
}

function tarjeta(s,brainrot){
 const div=document.createElement("div");
 div.className="server";

 if(brainrot){
  const name=document.createElement("div");
  name.className="name";
  name.textContent="❄ "+s.brainrot;
  div.appendChild(name);

  const income=document.createElement("div");
  income.className="info";
  income.textContent="Ingreso: "+s.income+"M/s";
  div.appendChild(income);
 }else{
  const name=document.createElement("div");
  name.className="name";
  name.textContent="Servidor público";
  div.appendChild(name);
 }

 const players=document.createElement("div");
 players.className="info";
 players.textContent="Jugadores: "+
  (s.playing===null || s.playing===undefined
   ?"No disponible":s.playing)+
  (s.maxPlayers===null || s.maxPlayers===undefined
   ?"":" / "+s.maxPlayers);

 div.appendChild(players);

 const link=document.createElement("a");
 link.className="join";
 link.href=s.join_url;
 link.textContent="❄ JOIN";
 div.appendChild(link);

 results.appendChild(div);
}

async function buscarServidores(){
 const btn=document.getElementById("search");
 btn.disabled=true;
 results.innerHTML="";
 statusBox.textContent="❄ Buscando servidores públicos...";
 try{
  const data=await getJSON("/servers?pages=2");
  statusBox.textContent="Servidores encontrados: "+data.total;
  (data.servers||[]).forEach(s=>tarjeta(s,false));
 }catch(e){
  statusBox.textContent="⚠ "+e.message;
 }finally{
  btn.disabled=false;
 }
}

async function buscarBrainrots(){
 results.innerHTML="";
 const min=Math.max(0,Number(document.getElementById("income").value)||0);
 statusBox.textContent="❄ Buscando Brainrots de "+min+"M/s o más...";
 try{
  const data=await getJSON("/find?min_income="+encodeURIComponent(min));
  statusBox.textContent="Brainrots encontrados: "+data.total;
  (data.results||[]).forEach(s=>tarjeta(s,true));
  if(!data.total){
   statusBox.textContent=
    "No hay reportes reales de Brainrots con ese ingreso.";
  }
 }catch(e){
  statusBox.textContent="⚠ "+e.message;
 }
}
</script>
</body>
</html>
""")


@app.get("/health")
def health():
    return {
        "name": "ALASKA FINDER",
        "version": "5.4",
        "status": "online"
    }


@app.get("/servers")
def get_servers(pages: int = Query(2, ge=1, le=3)):
    global last_request, blocked_until

    now = time.time()

    with request_lock:
        if now < blocked_until:
            raise HTTPException(
                status_code=429,
                detail="Roblox pidió esperar antes de otra consulta."
            )

        if now - cache["time"] < CACHE_SECONDS and cache["servers"]:
            return {
                "total": len(cache["servers"]),
                "servers": cache["servers"],
                "cached": True
            }

        if now - last_request < 5:
            raise HTTPException(
                status_code=429,
                detail="Espera unos segundos antes de buscar otra vez."
            )

        last_request = now
        found = []
        cursor = None

        try:
            for _ in range(pages):
                params = {"sortOrder": "Asc", "limit": "100"}
                if cursor:
                    params["cursor"] = cursor

                url = (
                    "https://games.roblox.com/v1/games/"
                    + PLACE_ID + "/servers/Public?"
                    + urllib.parse.urlencode(params)
                )

                data = roblox_request(url)

                for server in data.get("data", []):
                    job_id = server.get("id")
                    if not job_id:
                        continue

                    found.append({
                        "id": job_id,
                        "playing": server.get("playing", 0),
                        "maxPlayers": server.get("maxPlayers", 0),
                        "join_url": join_url(job_id)
                    })

                cursor = data.get("nextPageCursor")
                if not cursor:
                    break

            cache["servers"] = found
            cache["time"] = time.time()

            return {
                "total": len(found),
                "servers": found,
                "cached": False
            }

        except urllib.error.HTTPError as e:
            if e.code == 429:
                blocked_until = time.time() + 60
                raise HTTPException(
                    status_code=429,
                    detail="Roblox limitó las consultas. Espera 60 segundos."
                )
            raise HTTPException(
                status_code=e.code,
                detail="Error de Roblox HTTP " + str(e.code)
            )

        except Exception as e:
            raise HTTPException(
                status_code=502,
                detail="No se pudo consultar Roblox: " + str(e)
            )


@app.post("/report")
def report_brainrot(
    report: Report,
    x_api_key: Optional[str] = Header(default=None)
):
    if not API_KEY or x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")

    reports.append({
        "job_id": report.job_id,
        "income": report.income,
        "brainrot": report.brainrot,
        "playing": report.playing,
        "maxPlayers": report.max_players,
        "time": time.time()
    })

    return {"status": "ok"}


@app.get("/find")
def find_brainrots(min_income: float = Query(50, ge=0)):
    now = time.time()

    fresh = [
        r for r in reports
        if now - r["time"] <= REPORT_TTL
        and r["income"] >= min_income
    ]

    results = []
    for r in fresh:
        results.append({
            "brainrot": r["brainrot"],
            "income": r["income"],
            "playing": r["playing"],
            "maxPlayers": r["maxPlayers"],
            "join_url": join_url(r["job_id"])
        })

    return {
        "total": len(results),
        "results": results,
        "min_income": min_income
    }
