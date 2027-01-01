"""A scripted stand-in for the LLM, for testing the harness end to end for free.

It serves the OpenAI Chat Completions API (streaming and not) on port 4001.
Instead of thinking, it looks at the conversation the harness sent, which is
exactly what a real model would see, chooses the next scripted step, and
records checks on what it saw in checks.json beside this file:

  1. call bash with a command that prints 20,001 characters;
  2. the reply must start with "[full output saved: <path>"; check the file
     holds all 20,001 characters with `wc -c`;
  3. run cheap `echo` steps until a "[checkpoint: ...]" note appears;
  4. by then the first big result must be shortened and still name its file;
  5. answer "done" without a deliverable: the completion gate must send it
     back with the real path; it then builds a file, hands it over with
     submit_deliverable (which must copy it to the graded path), and answers
     "done" again, which the gate must now accept.

Local testing only: never use it to produce artifacts (eval/run.py --no-export).
Run: uv run --no-project --with aiohttp==3.12.15 python -I fake_model.py
"""
import json
import os
import re
import time

from aiohttp import web

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKS = os.path.join(HERE, "checks.json")
BIG = 20_000  # characters printed in step 1 (plus a newline)
checks: dict[str, str] = {}


def check(name: str, ok: bool, detail: str) -> None:
  checks[name] = ("PASS " if ok else "FAIL ") + detail
  with open(CHECKS, "w") as f:
    json.dump(checks, f, indent=1)


def next_step(messages: list[dict]) -> tuple[str | None, str]:
  """Returns (bash command or None to finish, text) for this conversation."""
  tools = [m for m in messages if m.get("role") == "tool"]
  gates = [m["content"] for m in messages
           if m.get("role") == "user" and "[completion check" in str(m.get("content"))]
  if gates:
    real = re.search(r"check by the harness: (\S+) does not exist", gates[-1])
    check("6 completion gate names the real deliverable path",
          bool(real) and real.group(1).startswith("/filesystem/"),
          real.group(1) if real else gates[-1][:100])
    check("7 gate stops once the deliverable is handed over",
          len(gates) == 1, f"{len(gates)} gate message(s)")
    after = messages[[m.get("content") for m in messages].index(gates[-1]) + 1:]
    done = [m for m in after if m.get("role") == "tool"]
    if not done:
      return "echo fake-deliverable > /tmp/work/sub.zip", ""
    if len(done) == 1:
      return ("submit_deliverable", {"path": "/tmp/work/sub.zip"}), ""
    check("8 submit_deliverable copies to the graded path",
          done[1]["content"].startswith("submitted: /filesystem/")
          and "/output/submission.zip" in done[1]["content"],
          done[1]["content"][:120])
    return None, "done: deliverable handed over"
  if not tools:
    return f"python3 -c \"print('L' * {BIG})\"", ""
  first, last = tools[0]["content"], tools[-1]["content"]
  saved = re.match(r"\[full output saved: (\S+)", first)
  if len(tools) == 1:
    check("1 long result names a saved file", bool(saved), first[:80])
    check("2 the cap is applied", len(first) < 8300, f"{len(first)} chars seen")
    return (f"wc -c {saved.group(1)}" if saved else "echo no-file"), ""
  if len(tools) == 2:
    # the file holds the tool's whole result, which bash formats as
    # "exit code N" + newline + output, so compare with the header's size
    size = re.search(r"\((\d+) chars\)", first)
    wc = re.search(r"^(\d+) ", last, re.M)
    ok = bool(size and wc) and wc.group(1) == size.group(1) and int(wc.group(1)) > BIG
    check("3 saved file holds the full output", ok,
          f"header {size and size.group(1)}, wc {wc and wc.group(1)}")
  if "[checkpoint:" in last:
    check("4 checkpoint note arrives", True, f"after {len(tools)} tool results")
    check(
        "5 old result is shortened but keeps its path",
        "removed to save context" in first and bool(saved),
        first[:120].replace("\n", " "),
    )
    return None, "done: fake run finished"
  if len(tools) > 60:
    check("4 checkpoint note arrives", False, "none after 60 tool results")
    return None, "done: gave up waiting for the checkpoint"
  return f"echo step {len(tools)}", ""


def chunk(delta: dict, finish: str | None = None, usage: dict | None = None):
  body = {
      "id": "fake", "object": "chat.completion.chunk", "created": int(time.time()),
      "model": "fake", "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
  }
  if usage is not None:
    body["choices"], body["usage"] = [], usage
  return f"data: {json.dumps(body)}\n\n".encode()


async def completions(request: web.Request) -> web.StreamResponse:
  req = await request.json()
  messages = req.get("messages", [])
  if not req.get("tools"):  # a summary/judge call: just answer
    command, text = None, "fake answer"
  else:
    command, text = next_step(messages)
  prompt_chars = sum(len(json.dumps(m)) for m in messages)
  usage = {"prompt_tokens": prompt_chars // 4, "completion_tokens": 10,
           "total_tokens": prompt_chars // 4 + 10}
  call = None
  if command:
    name, args = command if isinstance(command, tuple) else ("bash", {"command": command})
    call = {"index": 0, "id": f"call_{len(messages)}", "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}
  finish = "tool_calls" if call else "stop"
  if not req.get("stream"):
    msg = {"role": "assistant", "content": text or None}
    if call:
      msg["tool_calls"] = [{k: v for k, v in call.items() if k != "index"}]
    return web.json_response({
        "id": "fake", "object": "chat.completion", "created": int(time.time()),
        "model": req.get("model"), "usage": usage,
        "choices": [{"index": 0, "message": msg, "finish_reason": finish}]})
  resp = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
  await resp.prepare(request)
  await resp.write(chunk({"role": "assistant", "content": text}))
  if call:
    await resp.write(chunk({"tool_calls": [call]}))
  await resp.write(chunk({}, finish))
  await resp.write(chunk({}, usage=usage))
  await resp.write(b"data: [DONE]\n\n")
  return resp


async def models(_: web.Request) -> web.Response:
  return web.json_response({"object": "list", "data": [{"id": "gemma-4-26b", "object": "model"}]})


app = web.Application(client_max_size=64 * 1024 * 1024)
app.router.add_post("/v1/chat/completions", completions)
app.router.add_post("/chat/completions", completions)
app.router.add_get("/v1/models", models)

if __name__ == "__main__":
  if os.path.exists(CHECKS):
    os.remove(CHECKS)
  web.run_app(app, host="0.0.0.0", port=int(os.environ.get("FAKE_MODEL_PORT", "4001")))
