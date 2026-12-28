
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import Optional
from threading import Lock
from collections import deque
import urllib.request
import urllib.parse
import urllib.error
import json
import time
import os

app = FastAPI(title="ALASKA FINDER", version="5.3")

PLACE_ID = "109983668079237"
API_KEY = os.getenv("ALASKA_API_KEY", "")

CACHE_SECONDS = 60
REPORT_TTL = 120
REQUEST_COOLDOWN = 60

cache = {"time": 0, "servers": [], "cursor": None}
reports = deque(maxlen=500)
request_lock = Lock()
last_request = 0
blocked_until = 0


class Report(BaseModel):
    job_id: str
    income: float
    brainrot: Optional[str] = "Desconocido"


def roblox_request(url):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ALASKA-FINDER/5.3",
            "Accept": "application/json"
        }
    )

    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse(r"""
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ALASKA FINDER</title>
<style>
*{box-sizing:border-box}
body{
 margin:0;min-height:100vh;color:#eafaff;
 font-family:Arial,sans-serif;
 background:linear-gradient(145deg,#061321,#102e49,#176080);
 overflow-x:hidden
}
.snow{
 position:fixed;inset:0;pointer-events:none;
 background-image:
 radial-gradient(white 1px,transparent 1px),
 radial-gradient(#bcecff 1px,transparent 1px);
 background-size:45px 45px,75px 75px;
 animation:snow 12s linear infinite;opacity:.35
}
@keyframes snow{to{background-position:0 400px,70px 500px}}
main{width:min(92%,650px);margin:35px auto;position:relative}
.panel{
 background:#071b2ddd;border:1px solid #7bdfff66;
 border-radius:20px;padding:22px;
 box-shadow:0 0 30px #30caff22
}
h1{text-align:center;color:#b9efff;letter-spacing:4px}
.sub{text-align:center;color:#8fcde4}
button{
 border:0;border-radius:12px;padding:13px 17px;
 background:linear-gradient(135deg,#8deaff,#268cb9);
 color:#052033;font-weight:bold;font-size:15px;
 cursor:pointer
}
button:disabled{opacity:.5}
input{
 width:100%;padding:13px;border-radius:10px;
 border:1px solid #75dfff;background:#061727;
 color:white;margin:8px 0 15px
}
.row{display:flex;gap:10px;flex-wrap:wrap}
.row button{flex:1}
.server{
 background:#102b40;border:1px solid #4ebbd855;
 border-radius:12px;padding:14px;margin-top:12px
}
.server strong{color:#a9edff}
.join{display:inline-block;margin-top:10px;text-decoration:none}
.status{color:#a9eaff;white-space:pre-wrap;margin-top:14px}
.small{font-size:12px;color:#8ebbd0}
</style>
</head>
<body>
<div class="snow"></div>
<main>
<div class="panel">
<h1>❄ ALASKA FINDER ❄</h1>
<p class="sub">PUBLIC SERVER SCANNER · VERSION 5.3</p>

<label>Ingreso mínimo (millones)</label>
<input id="income" type="number" min="0" value="50">

<div class="row">
<button id="search" onclick="buscarServidores()">BUSCAR SERVIDORES</button>
<button onclick="buscarBrainrots()">BUSCAR BRAINROTS</button>
</div>

<div id="status" class="status">❄ Sistema listo. Presiona BUSCAR SERVIDORES.</div>
<div id="results"></div>
<p class="small">
ALASKA FINDER · Los servidores públicos muestran sus plazas disponibles.
Los ingresos y Brainrots requieren reportes legítimos del juego.
</p>
</div>
</main>

<script>
const statusBox=document.getElementById("status");
const results=document.getElementById("results");

function errorText(data,fallback){
 const detail=data && data.detail;
 if(typeof detail==="string") return detail;
 if(detail!==undefined && detail!==null) return JSON.stringify(detail);
 return JSON.stringify(data)||fallback;
}

async function getJSON(url){
 const response=await fetch(url);
 let data;
 try{data=await response.json()}
 catch(e){throw new Error("Respuesta inválida del servidor")}
 if(!response.ok) throw new Error(errorText(data,"Error consultando servidor"));
 return data;
}

async function buscarServidores(){
 const btn=document.getElementById("search");
 btn.disabled=true;
 statusBox.textContent="❄ Buscando servidores públicos...";
 results.innerHTML="";
 try{
  const data=await getJSON("/servers?pages=2");
  statusBox.textContent="❄ Servidores encontrados: "+data.total;
  (data.servers||[]).forEach(s=>{
   const div=document.createElement("div");
   div.className="server";
   const title=document.createElement("strong");
   title.textContent="Servidor público";
   const info=document.createElement("p");
   info.textContent="Jugadores: "+s.playing+" / "+s.maxPlayers;
   const link=document.createElement("a");
   link.className="join";
   link.href=s.join_url;
   link.textContent="❄ JOIN";
   link.style.color="#a9edff";
   div.append(title,info,link);
   results.appendChild(div);
  });
 }catch(e){
  statusBox.textContent="⚠ "+e.message;
 }finally{
  btn.disabled=false;
 }
}

async function buscarBrainrots(){
 statusBox.textContent="❄ Buscando reportes...";
 results.innerHTML="";
 try{
  const min=Number(document.getElementById("income").value)||0;
  const data=await getJSON("/find?min_income="+encodeURIComponent(min));
  statusBox.textContent="Reportes encontrados: "+data.total;
  (data.results||[]).forEach(s=>{
   const div=document.createElement("div");
   div.className="server";
   const name=document.createElement("strong");
   name.textContent=s.brainrot||"Brainrot";
   const info=document.createElement("p");
   info.textContent="Ingreso: "+s.income+"M";
   const link=document.createElement("a");
   link.className="join";
   link.href=s.join_url;
   link.textContent="❄ JOIN";
   link.style.color="#a9edff";
   div.append(name,info,link);
   results.appendChild(div);
  });
  if(!data.total) statusBox.textContent="No hay reportes disponibles para ese ingreso.";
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
        "version": "5.3",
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
                detail="Roblox pidió esperar. Intenta más tarde."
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
                params = {
                    "sortOrder": "Asc",
                    "limit": "100"
                }
                if cursor:
                    params["cursor"] = cursor

                url = (
                    "https://games.roblox.com/v1/games/"
                    + PLACE_ID
                    + "/servers/Public?"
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
                        "join_url": (
                            "https://www.roblox.com/games/start?placeId="
                            + PLACE_ID
                            + "&gameInstanceId="
                            + urllib.parse.quote(job_id)
                        )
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
                retry = e.headers.get("Retry-After", "60")
                try:
                    wait = max(60, int(retry))
                except ValueError:
                    wait = 60
                blocked_until = time.time() + wait
                raise HTTPException(
                    status_code=429,
                    detail="Roblox limitó las consultas. Espera "
                    + str(wait)
                    + " segundos."
                )

            raise HTTPException(
                status_code=e.code,
                detail="Roblox respondió con HTTP " + str(e.code)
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
            "join_url": (
                "https://www.roblox.com/games/start?placeId="
                + PLACE_ID
                + "&gameInstanceId="
                + urllib.parse.quote(r["job_id"])
            )
        })

    return {
        "total": len(results),
        "results": results
    }
