"""What the tool does when the server is short of room, refuses a picture, stumbles once, or is not there. No model needed.

  python tests/test_server.py
"""
import json, os, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from PIL import Image
from boltaparcha import readings
from boltaparcha.readings import Server

readings.time = type("Clock", (), {"sleep": staticmethod(lambda s: None), "time": staticmethod(time.time)})      # do not wait between the tries
seen = []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); ask = body["messages"][0]["content"][1]["text"]; seen.append(ask)
        if ask == "stumble" and seen.count("stumble") == 1:
            return self.reply(503, {"message": "busy"})
        if ask == "refuse":
            return self.reply(400, {"message": "cannot identify image"})
        if ask == "tight" and "max_tokens" in body:
            return self.reply(400, {"message": "This model's maximum context length is 4000 tokens. However, you requested 7297 tokens"})
        self.reply(200, {"choices": [{"message": {"content": "read"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 9, "completion_tokens": 1}})

    def reply(self, code, d):
        d = json.dumps(d).encode(); self.send_response(code); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start()
    img, url = Image.new("L", (20, 20)), f"http://127.0.0.1:{srv.server_port}/v1"
    one = lambda what: Server(url, "m").read([(img, what)])[0]
    good = [one("plain")["text"] == "read", one("stumble")["text"] == "read", one("tight")["text"] == "read", (one("refuse")["text"], one("refuse")["stop"]) == ("", "refused")]
    print("answers, stumbles once, short of room, refuses one picture:", *["right" if g else "WRONG" for g in good])
    try:
        Server(url, "m").read([(img, "refuse")] * 6); good.append(False)
    except RuntimeError as e:
        good.append("refuses every page" in str(e))
    srv.shutdown(); srv.server_close()
    try:
        one("plain"); good.append(False)
    except RuntimeError as e:
        good.append("Is the server running?" in str(e))
    print("refuses everything, is not there:", *["right" if g else "WRONG" for g in good[4:]])
    return all(good)


if __name__ == "__main__":
    sys.exit(not main())
