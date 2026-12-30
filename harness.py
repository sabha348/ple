"""Entry point alias: the agent lives in serve.py (WebSocket server + agent loop)."""
from serve import solve  # noqa: F401

if __name__ == "__main__":
  import taskbridge
  taskbridge.run(solve)
