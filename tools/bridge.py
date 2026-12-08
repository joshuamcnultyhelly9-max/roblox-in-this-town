"""Local HTTP bridge: owns the single StudioMCP connection so several scripts can share it.

Start (leave running):   py -3.11 bridge.py            -> http://127.0.0.1:8765
Clients:                 from studio import connect; s = connect()
Endpoints (POST JSON):   /info  /luau {code, timeout}  /capture {cam, timeout}  /reselect
"""
import base64, json, sys, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from studio import Studio, LuauError

PORT = 8765
lock = threading.Lock()
studio = None


def get_studio(fresh=False):
    global studio
    if studio is None or fresh or studio.p.poll() is not None:
        if studio:
            studio.close()
        studio = Studio()
        print("connected:", studio.info.get("file"), studio.sid, flush=True)
    return studio


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _reply(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        path = self.path.strip("/")
        try:
            with lock:
                for attempt in range(2):           # one reconnect if StudioMCP died
                    try:
                        s = get_studio(fresh=(path == "reselect" and attempt == 0))
                        if path in ("info", "reselect"):
                            out = {"info": s.info, "sid": s.sid}
                        elif path == "luau":
                            out = {"text": s.luau(body["code"], body.get("timeout"))}
                        elif path == "tools":
                            out = s._rpc("tools/list", {})
                        elif path == "call":
                            out = s.call(body["name"], body.get("args", {}), body.get("timeout"))
                        elif path == "capture":
                            out = {"jpg": base64.b64encode(s.capture(body.get("cam"), body.get("timeout"))).decode()}
                        else:
                            return self._reply({"error": "unknown path " + path}, 404)
                        break
                    except LuauError as e:
                        # Studio reopened / place saved under a new name: pick the studio again by name, retry once
                        if attempt == 1 or "is not connected" not in str(e):
                            raise
                        get_studio(fresh=True)
                    except TimeoutError:
                        raise
                    except RuntimeError as e:
                        if attempt == 1 or "closed its pipe" not in str(e):
                            raise
                        get_studio(fresh=True)
            self._reply(out)
        except LuauError as e:
            self._reply({"error": str(e), "luau_error": True})
        except Exception as e:
            traceback.print_exc()
            self._reply({"error": f"{type(e).__name__}: {e}"})


class Server(ThreadingHTTPServer):
    allow_reuse_address = False      # on Windows SO_REUSEADDR lets a second bridge bind the same port silently


if __name__ == "__main__":
    import socket
    with socket.socket() as so:
        if so.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit(f"a bridge already runs on port {PORT}")
    get_studio()
    srv = Server(("127.0.0.1", PORT), H)
    print(f"bridge on http://127.0.0.1:{PORT}", flush=True)
    srv.serve_forever()
