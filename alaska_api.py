
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from typing import List
import time
import os

app = FastAPI(
    title="ALASKA FINDER",
    description="Brainrot Finder API",
    version="2.0"
)

API_KEY = os.getenv("ALASKA_API_KEY")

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
        "version": "2.0",
        "status": "online"
    }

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
            brainrot.model_dump()
            for brainrot in data.brainrots
        ],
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

    results.sort(
        key=lambda item: item["income"],
        reverse=True
    )

    return {
        "name": "ALASKA FINDER",
        "total": len(results),
        "minimum_income": min_income,
        "results": results
    }
