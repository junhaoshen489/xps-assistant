"""Local Ollama gateway for invited XPS users. Start with python server.py."""
import asyncio
import base64
import json
import re
import secrets
import sys
import shutil
import subprocess
from contextlib import asynccontextmanager, suppress
from urllib.parse import quote

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

PAGES = "https://junhaoshen489.github.io"
MODEL = "qwen2.5vl:3b"
MAX_IMAGE = 12 * 1024 * 1024
SYSTEM = "用中文根据当前谱图回答，区分观察与推断。看不清请说明，不编造峰面积或化学态。"
users = {}
jobs = {}
queue = asyncio.Queue(maxsize=3)


async def worker(client):
    while True:
        owner, job = await queue.get()
        try:
            job["state"] = "running"
            response = await client.post("/api/chat", json={
                "model": MODEL, "stream": False, "messages": job.pop("messages"),
                "options": {"num_predict": 768},
            })
            response.raise_for_status()
            answer = response.json()["message"]["content"].strip()
            if not answer:
                raise ValueError("empty reply")
            job.update(state="done", answer=answer)
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
            job.update(state="error", error="主机推理失败，请联系主机管理员检查 Ollama 日志。")
        finally:
            queue.task_done()


async def tunnel():
    print("Connecting to Cloudflare Quick Tunnel...", flush=True)
    proc = subprocess.Popen(
        ["cloudflared", "tunnel", "--url", "http://127.0.0.1:8765"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        while line := await asyncio.to_thread(proc.stdout.readline):
            print("[cloudflared]", line.decode("utf-8", errors="backslashreplace").rstrip().encode("ascii", errors="backslashreplace").decode("ascii"), flush=True)
            match = re.search(rb"https://[a-z0-9-]+\.trycloudflare\.com", line)
            if match:
                print("Share this page:", PAGES + "/xps-assistant/?server=" +
                      quote(match[0].decode(), safe=""), flush=True)
        code = await asyncio.to_thread(proc.wait)
        print(f"Tunnel closed (exit {code}). Check the cloudflared messages above.", flush=True)
    finally:
        if proc.poll() is None:
            with suppress(ProcessLookupError):
                proc.terminate()
            await asyncio.to_thread(proc.wait)
        proc.stdout.close()


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(base_url="http://127.0.0.1:11434", timeout=300, trust_env=False) as client:
        app.state.client = client
        tasks = [asyncio.create_task(worker(client))]
        if getattr(app.state, "open_tunnel", False):
            tasks.append(asyncio.create_task(tunnel()))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=[PAGES], allow_methods=["GET", "POST"],
                   allow_headers=["Authorization", "Content-Type", "ngrok-skip-browser-warning"])


def owner(request):
    key = request.headers.get("Authorization", "").removeprefix("Bearer ")
    if key not in users:
        raise HTTPException(401, "访问码无效或主机已重启。")
    return users[key]


@app.get("/api/tags")
async def tags(request: Request):
    owner(request)
    try:
        reply = await app.state.client.get("/api/tags", timeout=5)
        reply.raise_for_status()
        return {"models": [{"name": MODEL}] if any(m["name"] == MODEL for m in reply.json()["models"]) else []}
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(503, "主机 Ollama 未就绪。")


@app.post("/api/jobs", status_code=202)
async def submit(request: Request):
    user = owner(request)
    limit = MAX_IMAGE * 4 // 3 + 150000
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise HTTPException(413, "图片过大。")
        body.extend(chunk)
    try:
        data = json.loads(body)
        messages = data["messages"]
        if not isinstance(messages, list) or not 2 <= len(messages) <= 8:
            raise ValueError()
        clean = [{"role": "system", "content": SYSTEM}]
        for item in messages[1:]:
            role, content = item["role"], item["content"]
            if role not in ("user", "assistant") or not isinstance(content, str) or len(content) > 10000:
                raise ValueError()
            clean.append({"role": role, "content": content})
        image = messages[-1]["images"][0]
        if clean[-1]["role"] != "user" or not isinstance(image, str) or not image:
            raise ValueError()
        raw = base64.b64decode(image, validate=True)
        if len(raw) > MAX_IMAGE or not (raw.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")) or
                                         raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"):
            raise ValueError()
        clean[-1]["images"] = [image]
    except (ValueError, TypeError, KeyError, IndexError, RecursionError):
        raise HTTPException(400, "图片或消息格式无效。")
    previous = jobs.get(user)
    if previous and previous["state"] in ("queued", "running"):
        raise HTTPException(429, "你的上一条请求仍在处理。")
    job = {"id": secrets.token_urlsafe(16), "state": "queued", "messages": clean}
    if queue.full():
        raise HTTPException(429, "主机队列已满，请稍后重试。")
    jobs[user] = job
    queue.put_nowait((user, job))
    return {"id": job["id"]}


@app.get("/api/jobs/{job_id}")
async def status(job_id: str, request: Request):
    job = jobs.get(owner(request))
    if not job or job["id"] != job_id:
        raise HTTPException(404, "任务不存在。")
    return {k: v for k, v in job.items() if k != "messages"}


if __name__ == "__main__":
    use_cloudflare = "--cloudflare" in sys.argv[1:]
    if use_cloudflare and not shutil.which("cloudflared"):
        raise SystemExit("Install cloudflared first: winget install --id Cloudflare.cloudflared -e")
    for number in range(1, 5):
        key = secrets.token_urlsafe(24)
        users[key] = number
        print(f"User {number} access code: {key}", flush=True)
    app.state.open_tunnel = use_cloudflare
    uvicorn.run(app, host="127.0.0.1", port=8765, access_log=False, limit_concurrency=16)
