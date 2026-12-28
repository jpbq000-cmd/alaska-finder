
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from typing import List
import time
import os
import json
import urllib.request
import urllib.parse

app = FastAPI(title="ALASKA FINDER", version="3.0")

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

@app.get("/")
def home():
    return {
        "name": "ALASKA FINDER",
        "version": "3.0",
        "status": "online"
    }

@app.get("/servers")
def public_servers():
    url = (
        "https://games.roblox.com/v1/games/"
        + PLACE_ID
        + "/servers/Public?sortOrder=Asc&limit=100&excludeFullGames=true"
    )

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "ALASKA-FINDER/3.0"}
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
