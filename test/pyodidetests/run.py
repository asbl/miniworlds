"""Build and run the miniworlds Pyodide suite in headless Chromium."""

from __future__ import annotations

import argparse
import base64
import functools
import http.server
import json
import math
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import quote
from urllib.request import urlopen
import zipfile


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

# pymunk publishes PyPI wasm wheels (pyemscripten_2026_0) since 7.3.0, which
# the pinned Pyodide 314.x runtime (CPython 3.14) installs directly by name.
# Override with MINIWORLDS_PYMUNK_SPEC, e.g. for offline runs.
PYMUNK_SPEC = os.environ.get("MINIWORLDS_PYMUNK_SPEC", "pymunk==7.4.0")

# miniworlds-data is published on PyPI; installing it by name proves that the
# PyPI wheel loads and runs under Pyodide (the editor precaches the same pin).
# Override with MINIWORLDS_DATA_SPEC, e.g. for offline runs.
DATA_SPEC = os.environ.get("MINIWORLDS_DATA_SPEC", "miniworlds-data==0.1.0")


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        del format, args


def _bdist_wheel(source_dir: Path, target: Path, pattern: str) -> str:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "build",
            "--wheel",
            "--outdir",
            str(target),
        ],
        cwd=source_dir,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    wheels = list(target.glob(pattern))
    if len(wheels) != 1:
        raise RuntimeError(f"Expected one {pattern} wheel, found {len(wheels)}")
    return wheels[0].name


def build_wheel(target: Path) -> str:
    return _bdist_wheel(ROOT / "source", target, "miniworlds-[0-9]*.whl")


def physics_source_dir() -> Path:
    # Lokal liegt die Physik-Bibliothek unter libraries/physics/source; im
    # Docker-Container wird sie von tasks.py (_docker_mounts) als
    # /app/physics/source gemountet.
    local = ROOT / "libraries" / "physics" / "source"
    if local.is_dir():
        return local
    return ROOT / "physics" / "source"


def build_physics_wheel(target: Path) -> str:
    return _bdist_wheel(physics_source_dir(), target, "miniworlds_physics-*.whl")


def build_student_project(target: Path) -> None:
    project = target / "project"
    shutil.copytree(HERE / "project", project)
    shutil.copy2(ROOT / "test/visualtests/images/player.png", project / "images/player.png")
    shutil.copy2(ROOT / "test/visualtests/images/ball.png", project / "images/ball.png")
    with zipfile.ZipFile(target / "project.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in project.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                archive.write(path, path.relative_to(project))


def find_chromium(explicit: str | None) -> str:
    candidates = [explicit, "chromium", "chromium-browser", "google-chrome"]
    for candidate in candidates:
        if candidate and shutil.which(candidate):
            return shutil.which(candidate) or candidate
    raise RuntimeError("Chromium not found. Set --chromium or MINIWORLDS_CHROMIUM.")


class DevToolsClient:
    def __init__(self, websocket_url: str):
        host_port, path = websocket_url.removeprefix("ws://").split("/", 1)
        host, port = host_port.split(":")
        self.socket = socket.create_connection((host, int(port)), timeout=60)
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        request = (
            f"GET /{path} HTTP/1.1\r\n"
            f"Host: {host_port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.socket.sendall(request.encode())
        response = self.socket.recv(4096)
        if b" 101 " not in response:
            raise RuntimeError("Could not connect to Chromium DevTools")
        self.next_id = 1

    def _send(self, payload: dict) -> None:
        data = json.dumps(payload).encode()
        mask = secrets.token_bytes(4)
        length = len(data)
        if length < 126:
            header = bytes([0x81, 0x80 | length])
        elif length < 65536:
            header = bytes([0x81, 0x80 | 126]) + length.to_bytes(2, "big")
        else:
            header = bytes([0x81, 0x80 | 127]) + length.to_bytes(8, "big")
        masked = bytes(value ^ mask[index % 4] for index, value in enumerate(data))
        self.socket.sendall(header + mask + masked)

    def _receive(self) -> dict:
        header = self.socket.recv(2)
        if len(header) != 2:
            raise RuntimeError("Chromium DevTools connection closed")
        length = header[1] & 0x7F
        if length == 126:
            length = int.from_bytes(self.socket.recv(2), "big")
        elif length == 127:
            length = int.from_bytes(self.socket.recv(8), "big")
        chunks = []
        remaining = length
        while remaining:
            chunk = self.socket.recv(remaining)
            if not chunk:
                raise RuntimeError("Chromium DevTools connection closed")
            chunks.append(chunk)
            remaining -= len(chunk)
        return json.loads(b"".join(chunks))

    def call(self, method: str, params: dict | None = None) -> dict:
        message_id = self.next_id
        self.next_id += 1
        self._send({"id": message_id, "method": method, "params": params or {}})
        while True:
            response = self._receive()
            if response.get("id") == message_id:
                return response

    def close(self) -> None:
        self.socket.close()


def wait_for_devtools_page(port: int, runner_url: str, timeout: int) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with urlopen(f"http://127.0.0.1:{port}/json", timeout=5) as response:
            targets = json.load(response)
        for target in targets:
            if target.get("url", "").startswith(runner_url):
                return target["webSocketDebuggerUrl"]
        time.sleep(0.1)
    raise TimeoutError("Chromium did not open the Pyodide runner page")


def wait_for_result(client: DevToolsClient, timeout: int) -> dict:
    deadline = time.monotonic() + timeout
    last_progress = "page loading"
    while time.monotonic() < deadline:
        response = client.call(
            "Runtime.evaluate",
            {
                "expression": """({
                    result: window.pyodideTestResult || null,
                    progress: window.pyodideTestProgress || "page loading"
                })""",
                "returnByValue": True,
            },
        )
        value = response.get("result", {}).get("result", {}).get("value")
        if value:
            last_progress = value["progress"]
            if value["result"]:
                return value["result"]
        time.sleep(0.1)
    raise TimeoutError(
        f"Pyodide tests did not finish before the timeout; last stage: {last_progress}"
    )


BUDGET_FILE = HERE / "performance_budget.json"
CALIBRATION = "pyodide calibration"


def _ratios(measurements: list[dict]) -> dict[str, float]:
    """Cost of each measurement relative to the calibration workload."""
    by_name = {item["name"]: item for item in measurements}
    if len(by_name) != len(measurements):
        raise RuntimeError("The performance suite reported duplicate measurements")
    calibration = by_name.get(CALIBRATION)
    if calibration is None:
        raise RuntimeError("The performance suite did not report a calibration run")
    base = calibration["elapsed_ms"]
    if not math.isfinite(base) or base <= 0:
        raise RuntimeError("The performance calibration must be finite and positive")
    for name, item in by_name.items():
        value = item.get("avg_ms", item["elapsed_ms"])
        if not math.isfinite(value) or value < 0:
            raise RuntimeError(f"Invalid performance measurement: {name}")
    return {
        name: item.get("avg_ms", item["elapsed_ms"]) / base
        for name, item in by_name.items()
        if name != CALIBRATION
    }


def write_budget(measurements: list[dict]) -> None:
    budget = json.loads(BUDGET_FILE.read_text(encoding="utf-8"))
    headroom = budget.get("headroom", 6.0)
    budget["budgets"] = {
        name: round(ratio * headroom, 3) for name, ratio in sorted(_ratios(measurements).items())
    }
    BUDGET_FILE.write_text(json.dumps(budget, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(budget['budgets'])} budgets to {BUDGET_FILE}")


def check_budget(measurements: list[dict]) -> int:
    budget = json.loads(BUDGET_FILE.read_text(encoding="utf-8"))["budgets"]
    ratios = _ratios(measurements)
    failures = 0
    for name in ratios.keys() - budget.keys():
        print(f"BUDGET {name}: no recorded budget")
        failures += 1
    for name, limit in budget.items():
        if not math.isfinite(limit) or limit <= 0:
            print(f"BUDGET {name}: limit must be finite and positive")
            failures += 1
        elif name not in ratios:
            print(f"BUDGET {name}: missing from this run")
            failures += 1
        elif ratios[name] > limit:
            print(f"BUDGET {name}: {ratios[name]:.3f} > {limit} (relative to calibration)")
            failures += 1
    if failures:
        print(f"{failures} performance budget(s) exceeded")
        return 1
    print(f"All {len(budget)} performance budgets hold")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chromium")
    parser.add_argument("--pyodide-base")
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--performance", action="store_true")
    budget_action = parser.add_mutually_exclusive_group()
    budget_action.add_argument(
        "--check",
        action="store_true",
        help="run performance tests and fail when a measurement exceeds performance_budget.json",
    )
    budget_action.add_argument(
        "--write-budget",
        action="store_true",
        help="run performance tests and record the current run as the new budget",
    )
    args = parser.parse_args()
    if args.check or args.write_budget:
        args.performance = True

    chromium = find_chromium(args.chromium or os.environ.get("MINIWORLDS_CHROMIUM"))
    pyodide_base = args.pyodide_base or os.environ.get("MINIWORLDS_PYODIDE_BASE")
    with tempfile.TemporaryDirectory(prefix="miniworlds-pyodide-") as temp_name:
        temp = Path(temp_name)
        suite_name = "performance_suite.py" if args.performance else "suite.py"
        shutil.copy2(HERE / suite_name, temp / "suite.py")
        wheel_name = build_wheel(temp)
        build_student_project(temp)
        # The performance suite measures core miniworlds only, so it runs
        # without the physics and data stacks; the regular suite covers
        # PhysicsWorld and miniworlds-data from PyPI.
        extra_wheels = []
        pymunk_spec = ""
        data_spec = ""
        if not args.performance:
            extra_wheels = [build_physics_wheel(temp)]
            pymunk_spec = PYMUNK_SPEC
            data_spec = DATA_SPEC
        runner_html = (HERE / "runner.html").read_text(encoding="utf-8")
        (temp / "runner.html").write_text(
            runner_html.replace("__MINIWORLDS_WHEEL__", wheel_name)
            .replace("__EXTRA_WHEELS__", json.dumps(extra_wheels))
            .replace("__PYMUNK_SPEC__", pymunk_spec)
            .replace("__DATA_SPEC__", data_spec),
            encoding="utf-8",
        )

        handler = functools.partial(QuietHandler, directory=temp)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/runner.html"
            if pyodide_base:
                url += f"?pyodide-base={quote(pyodide_base, safe=':/')}"
            browser = subprocess.Popen(
                [
                    chromium,
                    "--headless",
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--remote-debugging-port=0",
                    f"--user-data-dir={temp / 'chromium-profile'}",
                    url,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
            )
            assert browser.stderr is not None
            deadline = time.monotonic() + 20
            devtools_port = None
            while time.monotonic() < deadline:
                line = browser.stderr.readline()
                if "DevTools listening on ws://127.0.0.1:" in line:
                    devtools_port = int(line.split("ws://127.0.0.1:", 1)[1].split("/", 1)[0])
                    break
            if devtools_port is None:
                raise RuntimeError("Chromium did not start its DevTools endpoint")
            websocket_url = wait_for_devtools_page(devtools_port, url, 20)
            client = DevToolsClient(websocket_url)
            try:
                result = wait_for_result(client, args.timeout)
            finally:
                client.close()
                browser.terminate()
                browser.wait(timeout=10)
        finally:
            server.shutdown()
            thread.join()

    for test in result.get("results", []):
        print(f"{test['status'].upper():6} {test['name']}")
        if test["status"] == "failed":
            print(test["traceback"])
    for measurement in result.get("measurements", []):
        details = " ".join(
            f"{key}={value}" for key, value in measurement.items() if key != "name"
        )
        print(f"MEASURE {measurement['name']}: {details}")
    if result.get("error"):
        print(result["error"])
    print(f"{result.get('passed', 0)} passed, {result.get('failed', 0)} failed")
    exit_code = 0 if result["status"] == "passed" else 1
    if exit_code == 0 and args.write_budget:
        write_budget(result.get("measurements", []))
    if exit_code == 0 and args.check:
        exit_code = check_budget(result.get("measurements", []))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
