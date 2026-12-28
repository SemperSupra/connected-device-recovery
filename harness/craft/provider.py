"""Stdio MCP provider for a single owned, synthetic boot sector. No arbitrary targets."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SENSOR = ROOT / "harness" / "sensor"
QEMU = ROOT / "qemu-10.0.13" / "build" / "qemu-system-x86_64"
TOOL = {"name": "observe", "description": "Boot only the synthetic CDR sensor and read the debug trace.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}}


def scenarios():
    # Visit every (level, connectivity, opcode) combination from known states.
    operations = "R+-DCX"
    sweep = "".join("C--" + "+" * level + connection + op
                    for level in range(3) for connection in ("C", "D") for op in operations)
    return {"baseline": (SENSOR / "commands.txt").read_text(encoding="ascii").strip(),
            "transitions": sweep, "restart": "R-D++RC"}


def boot(folder, accel):
    trace = folder / (accel + ".trace")
    args = [str(QEMU), "-accel", accel, "-m", "32", "-display", "none", "-monitor",
            "none", "-serial", "none", "-nic", "none", "-no-reboot",
            "-device", "isa-debug-exit,iobase=0xf4,iosize=0x04",
            "-debugcon", "file:" + trace.name, "-drive",
            "file=sensor.img,format=raw,if=ide,snapshot=on"]
    result = subprocess.run(args, cwd=folder, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=10)
    if result.returncode != 33:
        raise RuntimeError(f"{accel} guest did not signal completion")
    return trace.read_text(encoding="ascii")


def observe():
    version = subprocess.check_output([str(QEMU), "--version"], text=True, timeout=5)
    if version.split()[3] != "10.0.13":
        raise RuntimeError("unexpected QEMU version")
    records = {}
    for case, commands in scenarios().items():
        if not 0 < len(commands) <= 300 or set(commands) - set("R+-DCX"):
            raise ValueError("invalid input sequence")
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / "commands.bin").write_bytes(commands.encode("ascii"))
            subprocess.run(["nasm", "-f", "bin", str(SENSOR / "sensor.asm"), "-o", "sensor.img"],
                           cwd=folder, check=True, timeout=5, stdin=subprocess.DEVNULL)
            image = (folder / "sensor.img").read_bytes()
            records[case] = {"image_sha256": hashlib.sha256(image).hexdigest(),
                             "commands": commands,
                             "traces": {mode: boot(folder, mode) for mode in ("kvm", "tcg")}}
    return {"sensor": "synthetic.level.v1", "qemu": "10.0.13", "observations": records}


def respond(msg):
    if "id" not in msg:
        return None
    response = {"jsonrpc": "2.0", "id": msg["id"]}
    method, params = msg.get("method"), msg.get("params", {})
    if method == "initialize":
        result = {"protocolVersion": params.get("protocolVersion", "2025-03-26"),
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "cdr_sensor", "version": "1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call" and params.get("name") == "observe" and params.get("arguments", {}) == {}:
        try:
            data = observe()
            result = {"content": [{"type": "text", "text": json.dumps(data)}],
                      "structuredContent": data, "isError": False}
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
            result = {"content": [{"type": "text", "text": "Guest unavailable: " + type(exc).__name__}],
                      "isError": True}
    else:
        return dict(response, error={"code": -32602, "message": "unsupported request"})
    return dict(response, result=result)


if __name__ == "__main__":
    for line in sys.stdin:
        reply = respond(json.loads(line))
        if reply is not None:
            print(json.dumps(reply), flush=True)
