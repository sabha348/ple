"""Local-only pass-through model proxy for development runs (never used in evaluation).

Serves the google-cloud model names the kit expects (e.g. `gpt-oss-120b` and the
judge alias `gpt-oss-120b-judge`) on http://0.0.0.0:$PORT/v1/chat/completions and
forwards each request body unchanged except for the model name, streaming the
upstream bytes back. It replaced a LiteLLM proxy whose stream conversion dropped
gpt-oss tool calls.

Mirrors the evaluation gateway's defaults: a harness request without a reasoning
level gets the model's highest (`high` for gpt-oss), judge requests (`-judge`)
keep the provider default, and provider-hosted tools are refused with 400.

Upstream keys are injected by the environment's network proxy, so none is stored.
Usage: MODEL_PROXY_KEY=... python passthrough.py  (routes in ROUTES below)
"""

import json
import os
import ssl

import aiohttp
from aiohttp import web

# served name -> (upstream base URL, upstream model id)
ROUTES = {
    "gpt-oss-120b": ("https://api.hub.sybil.com/v1", "openai/gpt-oss-120b"),
    "gemma-4-26b": ("https://api.hub.sybil.com/v1", "google/gemma-4-26B-A4B-it"),
}
HIGHEST = {"gpt-oss-120b": "high"}
EFFORT_FIELDS = ("reasoning_effort", "reasoning", "thinking", "chat_template_kwargs")
HOSTED = ("web_search_options",)
KEY = os.environ["MODEL_PROXY_KEY"]
SSL = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE"))


def error(status, message):
  return web.json_response({"error": {"message": message, "code": status}}, status=status)


async def chat(request):
  if request.headers.get("Authorization", "") != f"Bearer {KEY}":
    return error(401, "bad proxy key")
  try:
    body = await request.json()
  except ValueError:
    return error(400, "body is not JSON")
  name = str(body.get("model", ""))
  judge = name.endswith("-judge")
  served = name[: -len("-judge")] if judge else name
  if served not in ROUTES:
    return error(400, f"model {name!r} is not served here")
  if any(k in body for k in HOSTED) or any(
      t.get("type") not in (None, "function") for t in body.get("tools") or []
  ):
    return error(400, "provider-hosted tools are not allowed")
  base, upstream = ROUTES[served]
  body["model"] = upstream
  if not judge and served in HIGHEST and not any(k in body for k in EFFORT_FIELDS):
    body["reasoning_effort"] = HIGHEST[served]
  timeout = aiohttp.ClientTimeout(total=3600, sock_read=1800)
  async with aiohttp.ClientSession(trust_env=True, timeout=timeout) as s:
    try:
      async with s.post(
          f"{base}/chat/completions",
          json=body,
          headers={"Authorization": "Bearer proxy-injected"},
          ssl=SSL,
      ) as up:
        resp = web.StreamResponse(status=up.status)
        resp.content_type = up.content_type or "application/json"
        await resp.prepare(request)
        async for chunk in up.content.iter_any():
          if body.get("stream") and not judge:
            chunk = chunk.replace(upstream.encode(), served.encode())
          await resp.write(chunk)
        await resp.write_eof()
        return resp
    except aiohttp.ClientError as exc:
      return error(502, f"upstream: {exc}")


async def models(request):
  return web.json_response({"data": [{"id": m, "object": "model"} for m in ROUTES]})


app = web.Application(client_max_size=64 * 2**20)
app.add_routes([web.post("/v1/chat/completions", chat), web.get("/v1/models", models)])

if __name__ == "__main__":
  web.run_app(app, host="0.0.0.0", port=int(os.environ.get("MODEL_PROXY_PORT", "4000")))
