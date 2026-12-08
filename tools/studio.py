"""Studio client: talks JSON-RPC to StudioMCP.exe and picks the Studio window by place name.

Usage from Python:
    from studio import Studio
    s = Studio(place="InThisTown")      # direct (owns the StudioMCP process)
    s.luau("return 1+1")                # -> "2"
    jpg_bytes = s.capture()             # viewport JPEG

Most scripts should use bridge.py's client instead (one shared connection):
    from studio import connect
    s = connect()   # uses the bridge on 127.0.0.1:8765 if it runs, else a direct connection
"""
import base64, glob, json, os, subprocess, threading, time, urllib.request

CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def load_config():
    with open(CONFIG, encoding="utf-8") as f:
        return json.load(f)


def find_mcp():
    vers = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Roblox\Versions\*\StudioMCP.exe"))
    if not vers:
        raise RuntimeError("StudioMCP.exe not found under %LOCALAPPDATA%\\Roblox\\Versions")
    return max(vers, key=os.path.getmtime)


class LuauError(RuntimeError):
    pass


class Studio:
    def __init__(self, place=None, timeout=60):
        self.place = place or load_config().get("place", "InThisTown")
        self.timeout = timeout
        self.p = subprocess.Popen([find_mcp()], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, bufsize=1 << 20)
        self._id = 0
        self._lock = threading.Lock()
        self._rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                 "clientInfo": {"name": "inthistown", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.sid = None
        self.select()

    # --- JSON-RPC -------------------------------------------------------
    def _send(self, obj):
        self.p.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
        self.p.stdin.flush()

    def _readline(self, deadline):
        box = {}
        t = threading.Thread(target=lambda: box.setdefault("l", self.p.stdout.readline()), daemon=True)
        t.start(); t.join(max(0.1, deadline - time.time()))
        if "l" not in box:
            raise TimeoutError("StudioMCP did not answer (is Studio visible and not covered?)")
        if not box["l"]:
            raise RuntimeError("StudioMCP closed its pipe")
        return box["l"]

    def _rpc(self, method, params, timeout=None):
        with self._lock:
            self._id += 1
            rid = self._id
            self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
            deadline = time.time() + (timeout or self.timeout)
            while True:
                msg = json.loads(self._readline(deadline))
                if msg.get("id") == rid:
                    if "error" in msg:
                        raise RuntimeError(f"{method}: {msg['error']}")
                    return msg["result"]

    def call(self, name, args, timeout=None):
        if self.sid and name != "list_roblox_studios":
            args = dict(args, studio_id=self.sid)
        return self._rpc("tools/call", {"name": name, "arguments": args}, timeout)

    # --- Studio selection --------------------------------------------------
    def studios(self):
        res = self.call("list_roblox_studios", {})
        text = "".join(c.get("text", "") for c in res.get("content", []))
        try:
            data = json.loads(text)
        except ValueError:
            data = text
        return data, text

    def select(self):
        # right after start StudioMCP often lists no studio yet, or one with "name": null: retry ~15 s
        want = self.place.lower()
        for attempt in range(15):
            data, text = self.studios()
            items = data if isinstance(data, list) else (data.get("studios") if isinstance(data, dict) else None)
            match = [s for s in (items or []) if want in json.dumps(s).lower()]
            if match:
                break
            time.sleep(1)
        if not items:
            raise RuntimeError(f"No Studio found by StudioMCP: {text[:300]}")
        if len(match) != 1:
            raise RuntimeError(f"Need exactly one Studio whose place name contains '{self.place}', got {len(match)}: {text[:500]}")
        s = match[0]
        self.sid = s.get("studio_id") or s.get("id") or s.get("studioId")
        self.info = s
        return s

    # --- tools -------------------------------------------------------------
    def luau(self, code, timeout=None):
        res = self.call("execute_luau", {"code": code, "datamodel_type": "Edit"}, timeout)
        text = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            raise LuauError(text)
        return text

    def capture(self, cam=None, timeout=None):
        """cam = (cx,cy,cz,lx,ly,lz) or None. Returns JPEG bytes."""
        self._cap = getattr(self, "_cap", 0) + 1
        args = {"capture_id": f"ScreenCapture_{self._cap}"}
        if cam:
            args["camera_position"] = [float(v) for v in cam[0:3]]
            args["look_at_position"] = [float(v) for v in cam[3:6]]
        res = self.call("screen_capture", args, timeout)
        for c in res.get("content", []):
            if c.get("type") == "image":
                return base64.b64decode(c["data"])
        raise RuntimeError("screen_capture returned no image: " + json.dumps(res)[:300])

    def close(self):
        try:
            self.p.kill()
        except Exception:
            pass


class BridgeClient:
    """Same API as Studio, through bridge.py."""

    def __init__(self, url="http://127.0.0.1:8765"):
        self.url = url
        self.info = self._post("info", {})

    def _post(self, path, body, timeout=180):
        req = urllib.request.Request(f"{self.url}/{path}", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read())
        if out.get("error"):
            if out.get("luau_error"):
                raise LuauError(out["error"])
            raise RuntimeError(out["error"])
        return out

    def luau(self, code, timeout=None):
        return self._post("luau", {"code": code, "timeout": timeout})["text"]

    def capture(self, cam=None, timeout=None):
        return base64.b64decode(self._post("capture", {"cam": cam, "timeout": timeout})["jpg"])

    def close(self):
        pass


def connect():
    try:
        return BridgeClient()
    except Exception:
        return Studio()


if __name__ == "__main__":
    import sys
    s = connect()
    print("studio:", json.dumps(getattr(s, "info", {}))[:300])
    code = sys.argv[1] if len(sys.argv) > 1 else "return 1+1"
    if os.path.isfile(code):
        code = open(code, encoding="utf-8").read()
    print(s.luau(code))
