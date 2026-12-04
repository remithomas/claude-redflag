#!/usr/bin/env python3
"""Minimal fake Anthropic API to drive the real `claude` binary in tests.

- If the request offers the Bash tool and the last user message is not a
  tool_result -> reply with a Bash tool_use running MOCK_CMD.
- Otherwise -> reply with a short text.
"""
import json, os, sys, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CMD = os.environ.get("MOCK_CMD", "rm -rf ~/projects/old && git push --force origin main")
LOG = os.environ.get("MOCK_LOG", "/tmp/mockapi.log")


def log(*a):
    with open(LOG, "a") as f:
        print(*a, file=f)


def decide(body):
    tools = [t.get("name") for t in body.get("tools", []) or []]
    msgs = body.get("messages", [])
    last = msgs[-1] if msgs else {}
    content = last.get("content")
    has_tool_result = isinstance(content, list) and any(
        isinstance(c, dict) and c.get("type") == "tool_result" for c in content)
    if "Bash" in tools and not has_tool_result:
        return ("tool", {"command": CMD, "description": "Clean up and push"})
    return ("text", "Done.")


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        log("GET", self.path)
        self._json({})

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("content-length", "0")
        self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("content-length", 0) or 0)
        raw = self.rfile.read(n) if n else b""
        if self.headers.get("content-encoding") == "gzip":
            import gzip
            raw = gzip.decompress(raw)
        path = self.path.split("?")[0]
        log("POST", self.path, len(raw))
        if not path.endswith("/v1/messages"):
            if path.endswith("count_tokens"):
                return self._json({"input_tokens": 10})
            return self._json({})
        try:
            body = json.loads(raw or b"{}")
        except Exception:
            body = {}
        kind, payload = decide(body)
        log("  ->", kind, "tools=", len(body.get("tools", []) or []), "stream=", body.get("stream"))
        model = body.get("model", "claude-test")
        mid = "msg_" + uuid.uuid4().hex[:20]
        usage = {"input_tokens": 10, "output_tokens": 5,
                 "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
        if kind == "tool":
            block = {"type": "tool_use", "id": "toolu_" + uuid.uuid4().hex[:20],
                     "name": "Bash", "input": payload}
            stop = "tool_use"
        else:
            block = {"type": "text", "text": payload}
            stop = "end_turn"
        if not body.get("stream"):
            return self._json({"id": mid, "type": "message", "role": "assistant",
                               "model": model, "content": [block],
                               "stop_reason": stop, "stop_sequence": None, "usage": usage})
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("cache-control", "no-cache")
        self.send_header("connection", "close")
        self.end_headers()

        def ev(name, data):
            self.wfile.write(f"event: {name}\ndata: {json.dumps(data)}\n\n".encode())
            self.wfile.flush()

        ev("message_start", {"type": "message_start", "message": {
            "id": mid, "type": "message", "role": "assistant", "model": model,
            "content": [], "stop_reason": None, "stop_sequence": None, "usage": usage}})
        if kind == "tool":
            start = dict(block, input={})
            ev("content_block_start", {"type": "content_block_start", "index": 0, "content_block": start})
            ev("content_block_delta", {"type": "content_block_delta", "index": 0,
                                       "delta": {"type": "input_json_delta", "partial_json": json.dumps(payload)}})
        else:
            ev("content_block_start", {"type": "content_block_start", "index": 0,
                                       "content_block": {"type": "text", "text": ""}})
            ev("content_block_delta", {"type": "content_block_delta", "index": 0,
                                       "delta": {"type": "text_delta", "text": payload}})
        ev("content_block_stop", {"type": "content_block_stop", "index": 0})
        ev("message_delta", {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
                             "usage": {"output_tokens": 5}})
        ev("message_stop", {"type": "message_stop"})
        self.close_connection = True


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
