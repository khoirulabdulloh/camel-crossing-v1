"""
USB bridge: ESP32 (USE_WIFI 0) <-> dashboard, over the USB cable only. No WiFi needed.

The firmware prints one line per second:   @T {telemetry json}
This script POSTs it to the dashboard's /api/telemetry (same as the WiFi firmware does) and sends the
dashboard's answer back:                   @cmd {command json}
so alerts, config, output tests, reboot ... from the dashboard still reach the board.
All other Serial lines (the normal log) are printed here.

    python tools/usb_bridge.py [--port COM7] [--server http://127.0.0.1:5100]

The COM port defaults to the one saved for this PC in camel_guard.ini. Close the Arduino Serial Monitor
first (one program per COM port); stop this bridge before uploading firmware. The ESP32 itself never
depends on this bridge: unplug it and the road logic keeps running.
Needs pyserial (pip install pyserial).
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import project_settings  # noqa: E402

try:
    import serial
except ImportError:
    sys.exit("pyserial is missing:  pip install pyserial")

NONE = '{"cmd":"none"}'


def post(server, body):
    req = urllib.request.Request(server.rstrip("/") + "/api/telemetry", body.encode("utf-8"),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3) as r:
        return r.read().decode("utf-8")


def run(port, server):
    ser = serial.Serial()
    ser.port, ser.baudrate, ser.timeout = port, 115200, 1
    ser.dtr = ser.rts = False          # do not pulse EN/IO0: opening the port must not reset the board
    ser.open()
    print(f"[bridge] {port} <-> {server}")
    ok = None
    with ser:
        while True:
            raw = ser.readline()
            if not raw:
                continue
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("@T "):
                if line:
                    print(line)
                continue
            try:
                resp = post(server, line[3:])
                if ok is not True:
                    print("[bridge] dashboard connected")
                ok = True
            except (urllib.error.URLError, OSError, ValueError) as e:
                if ok is not False:
                    print(f"[bridge] dashboard not reachable ({e}) - the board keeps working on its own")
                ok = False
                resp = NONE                 # the board still gets an answer: it only means "host alive"
            try:
                json.loads(resp)
            except ValueError:
                resp = NONE
            ser.write(("@cmd " + resp.replace("\r", "").replace("\n", "") + "\n").encode("utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", default=project_settings.load()["com"])
    ap.add_argument("--server", default=f"http://127.0.0.1:{project_settings.load()['dashboard']}")
    a = ap.parse_args()
    if not a.port:
        sys.exit("No COM port: use --port COM7 or save it in camel_guard.ini ([com] section)")
    while True:
        try:
            run(a.port.upper(), a.server)
        except serial.SerialException as e:
            print(f"[bridge] {a.port}: {e} - retrying in 3 s")
        except KeyboardInterrupt:
            return
        time.sleep(3)


if __name__ == "__main__":
    main()
