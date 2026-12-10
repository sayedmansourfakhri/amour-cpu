"""
web.py - AMOUR web app: the same assembler and simulator, in the browser.

    python web.py            starts the server and opens http://127.0.0.1:8600
    python web.py --no-open  starts it without opening a browser

Only the Python standard library is used for the server. The browser page
(web/index.html) talks to these endpoints:

    GET  /api/config          group parameters and the opcode table
    GET  /api/programs        the six project programs and their source
    POST /api/assemble        {source}            -> listing, machine code or error
    POST /api/run             {source, m, name}   -> every step, final state, checks
    GET  /api/run_all?m=2     results of all programs + the M = 1..5 sweep
    GET  /api/chart/<n>.png   one of the seven matplotlib graphs
"""

import io
import json
import os
import sys
import threading
import webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import matplotlib
matplotlib.use("Agg")                 # draw graphs without a window

import config
import isa
import runner
import charts
from assembler import assemble, AssemblyError
from simulator import CPU, SimulationError

HERE = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(HERE, "web")
ASSET_DIR = os.path.join(HERE, "assets")
PORT = 8600
MAX_BODY = 200_000                    # largest request we accept (bytes)

TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "application/javascript",
         ".png": "image/png", ".ico": "image/x-icon", ".svg": "image/svg+xml"}


def signed(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def program_sources():
    out = []
    for name, (fname, expected, desc) in runner.PROGRAMS.items():
        with open(runner.path_of(name), encoding="utf-8") as f:
            out.append({"name": name, "file": fname, "description": desc,
                        "source": f.read(),
                        "expected": {str(a): v for a, v in expected.items()}})
    return out


def listing_rows(prog):
    rows = [{"addr": a, "code": f"{w:04X}", "bin": " ".join(f"{w:016b}"[k:k + 4] for k in range(0, 16, 4)),
             "src": src.strip(), "line": ln} for a, w, ln, src in prog.code]
    data = [{"addr": a, "code": f"{v:04X}", "value": signed(v)} for a, v in sorted(prog.data.items())]
    return rows, data


def api_assemble(body):
    try:
        prog = assemble(body.get("source", ""))
    except AssemblyError as e:
        return {"ok": False, "error": {"line": e.line_no, "message": e.message}}
    rows, data = listing_rows(prog)
    return {"ok": True, "listing": rows, "data": data, "hex": prog.hex_lines(),
            "labels": prog.labels, "size": prog.size}


def api_run(body):
    src = body.get("source", "")
    m = int(body.get("m", config.M))
    m = max(1, min(9, m))
    try:
        prog = assemble(src)
    except AssemblyError as e:
        return {"ok": False, "error": {"line": e.line_no, "message": e.message}}
    cpu = CPU(prog.memory, m=m, max_steps=20_000)
    error = None
    try:
        cpu.run()
    except SimulationError as e:
        error = str(e)
    steps = [{"step": r.step, "pc": r.pc, "ir": f"{r.ir:04X}", "text": r.text, "action": r.action,
              "regs": r.regs, "z": r.z, "n": r.n, "cycles": r.cycles, "cost": r.cost,
              "jump": r.jump_taken, "write": r.mem_write,
              "line": prog.addr_to_line.get(r.pc)} for r in cpu.trace]
    writes = {}                                  # memory value after each write, per step
    mem = list(prog.memory)
    for r in cpu.trace:
        if r.mem_write is not None:
            mem[r.mem_write] = r.regs[(r.ir >> 8) & 0xF]
            writes[r.step] = [r.mem_write, mem[r.mem_write]]
    checks = []
    name = body.get("name")
    if name in runner.PROGRAMS:
        with open(runner.path_of(name), encoding="utf-8") as f:
            unchanged = f.read().strip() == src.strip()
        if unchanged:
            for a, want in runner.PROGRAMS[name][1].items():
                got = cpu.memory[a]
                checks.append({"addr": a, "expected": signed(want), "got": signed(got),
                               "hex": f"{got:04X}", "ok": got == want})
    rows, data = listing_rows(prog)
    return {"ok": True, "error": error, "steps": steps, "writes": writes,
            "initial_memory": prog.memory, "final_memory": cpu.memory,
            "listing": rows, "data": data, "hex": prog.hex_lines(),
            "addr_to_line": prog.addr_to_line, "halted": cpu.halted,
            "metrics": cpu.metrics(), "checks": checks, "m": m}


def api_run_all(m):
    res = runner.run_all(m=m)
    table = []
    for name, (_p, cpu, checks) in res.items():
        table.append({"name": name, "instructions": cpu.instruction_count, "cycles": cpu.cycles,
                      "cpi": round(cpu.cpi, 3), "memory": cpu.memory_accesses,
                      "jumps": cpu.jumps_taken, "mix": cpu.mix,
                      "answers": [{"addr": a, "value": signed(g)} for a, _w, g, _ok in checks],
                      "ok": all(c[3] for c in checks)})
    ms, sweep = runner.memory_sweep()
    return {"m": m, "programs": table, "sweep": {"m": ms, "series": sweep}}


_chart_lock = threading.Lock()


def chart_png(idx, m):
    with _chart_lock:                     # matplotlib is not thread-safe
        r = runner.run_all(m=m)
        makers = [lambda: charts.cycles_bar(r), lambda: charts.optimized_bar(r),
                  lambda: charts.mix_pie(r["Program 1"][1], "Program 1"),
                  lambda: charts.mix_pie(r["Program 2"][1], "Program 2"),
                  lambda: charts.mix_pie(r["Program 3"][1], "Program 3"),
                  charts.memory_line, lambda: charts.cpi_bar(r)]
        fig = makers[idx]()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=130)
        return buf.getvalue()


def api_config():
    return {"project": config.PROJECT_NAME, "tagline": config.PROJECT_TAGLINE,
            "course": config.COURSE, "university": config.UNIVERSITY,
            "instructor": config.INSTRUCTOR, "group": config.GROUP_NUMBER,
            "members": [{"name": n, "enrollment": e} for n, e in config.MEMBERS],
            "a": config.a, "b": config.b, "S": config.S, "T": config.T, "K": config.K,
            "extra": config.EXTRA_INSTRUCTION, "self": config.SELF_DESIGNED,
            "N": config.N, "M": config.M, "program2": config.PROGRAM2_TEXT,
            "program3": config.PROGRAM3_TEXT, "array": config.ARRAY,
            "opcodes": [{"name": r[0], "code": r[1], "bin": f"{int(r[1], 16):04b}", "format": r[2],
                         "meaning": r[3], "flags": r[4]} for r in isa.opcode_table_rows()]}


class Handler(BaseHTTPRequestHandler):
    server_version = "AMOUR/1.0"

    def log_message(self, fmt, *args):          # quieter console
        if "/api/" in (args[0] if args else ""):
            sys.stdout.write("  " + (fmt % args) + "\n")

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _file(self, path):
        ext = os.path.splitext(path)[1].lower()
        if not os.path.isfile(path):
            return self._send(404, {"error": "not found"})
        with open(path, "rb") as f:
            self._send(200, f.read(), TYPES.get(ext, "application/octet-stream"))

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            m = max(1, min(9, int(q.get("m", [config.M])[0])))
        except ValueError:
            m = config.M
        p = u.path
        if p in ("/", "/index.html"):
            return self._file(os.path.join(WEB_DIR, "index.html"))
        if p.startswith("/assets/"):
            name = os.path.basename(p)                  # no folders: blocks ../ tricks
            return self._file(os.path.join(ASSET_DIR, name))
        if p == "/favicon.ico":
            return self._file(os.path.join(ASSET_DIR, "amour_logo.png"))
        if p == "/api/config":
            return self._send(200, api_config())
        if p == "/api/programs":
            return self._send(200, program_sources())
        if p == "/api/run_all":
            return self._send(200, api_run_all(m))
        if p.startswith("/api/chart/"):
            try:
                idx = int(os.path.splitext(os.path.basename(p))[0])
                if not 0 <= idx <= 6:
                    raise ValueError
            except ValueError:
                return self._send(404, {"error": "no such chart"})
            return self._send(200, chart_png(idx, m), "image/png")
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self._send(413, {"error": "program too large"})
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"error": "bad JSON"})
        p = urlparse(self.path).path
        if p == "/api/assemble":
            return self._send(200, api_assemble(body))
        if p == "/api/run":
            return self._send(200, api_run(body))
        return self._send(404, {"error": "not found"})


def main():
    print(config.banner())
    url = f"http://127.0.0.1:{PORT}"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"Port {PORT} is busy: AMOUR may already be running. Opening {url}")
        webbrowser.open(url)
        return
    print(f"\n  AMOUR web app is running at {url}")
    print("  Keep this window open. Press Ctrl+C to stop.\n")
    if "--no-open" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAMOUR stopped.")


if __name__ == "__main__":
    main()
