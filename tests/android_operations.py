"""Native QA, only on the dedicated Android emulator CRUZA_QA36 and a fresh test DB."""

import os
import re
import secrets
import shutil
import subprocess as sp
import time
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

import browser_operations as fixture

APP = "pe.cruza.conductor"
SERIAL = os.environ.get("CRUZA_QA_SERIAL", "emulator-5576")
ADB = shutil.which("adb") or str(
    Path(os.environ["ANDROID_HOME"])
    / "platform-tools"
    / ("adb.exe" if os.name == "nt" else "adb")
)


def adb(*args, stdin=None):
    result = sp.run(
        [ADB, "-s", SERIAL, *map(str, args)],
        input=stdin,
        stdout=sp.PIPE,
        stderr=sp.PIPE,
        timeout=40,
    )
    if result.returncode:
        raise RuntimeError(
            "ADB " + str(result.returncode) + " en " + " ".join(map(str, args[:3]))
        )
    return result.stdout.decode("utf-8", errors="replace").strip()


def shell(*args):
    return adb("shell", *args)


def nodes():
    result = shell("uiautomator", "dump", "/sdcard/cruza-ui.xml")
    if "dumped" not in result.lower():
        return []
    return list(ET.fromstring(shell("cat", "/sdcard/cruza-ui.xml")).iter("node"))


def label(n):
    return n.get("text") or n.get("content-desc") or ""


def wait_for(name, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        candidates = nodes()
        for item in candidates:
            if name.casefold() == label(item).casefold():
                return item
        time.sleep(0.4)
    # Do not log user inputs, API messages or screen dumps.
    raise AssertionError("No apareció el control de QA: " + name)


def tap(node):
    x, y, r, b = map(int, re.findall(r"\d+", node.get("bounds")))
    shell("input", "tap", (x + r) // 2, (y + b) // 2)
    time.sleep(0.5)


def launch():
    shell("am", "start", "-W", "-n", APP + "/.MainActivity")


def position(lon, lat):
    assert "OK" in adb("emu", "geo", "fix", lon, lat)


def run():
    assert (
        SERIAL.startswith("emulator-")
        and adb("emu", "avd", "name").splitlines()[0] == "CRUZA_QA36"
    )
    assert shell("getprop", "sys.boot_completed") == "1"
    assert shell("pm", "path", APP).startswith("package:")
    fixture.password = secrets.token_hex(18)
    fixture.start()
    call, sector = fixture.prepare()
    shell("am", "force-stop", APP)
    launch()
    wait_for("Iniciar sesión")
    edits = [n for n in nodes() if n.get("class") == "android.widget.EditText"]
    assert len(edits) == 2
    for element, value in zip(edits, ["qa-driver", fixture.password]):
        tap(element)
        adb(
            "shell",
            "-T",
            'read -r value && input text "$value"',
            stdin=(value + "\n").encode(),
        )
    if "mInputShown=true" in shell("dumpsys", "input_method"):
        shell("input", "keyevent", "KEYCODE_BACK")
    tap(wait_for("Iniciar sesión"))
    start = wait_for("INICIAR JORNADA")
    print("PASS Android login", flush=True)
    for permission in ["ACCESS_COARSE_LOCATION", "ACCESS_FINE_LOCATION"]:
        shell("pm", "grant", APP, "android.permission." + permission)
    position(-74.50, -13.50)
    tap(start)
    wait_for("Pausar")
    shift = call("admin/shifts")[0]
    assert shift["status"] == "ACTIVE" and shift["code"] == "QA-01"
    for _ in range(9):
        position(-74.502, -13.503)
        time.sleep(2)
        if call("admin/shifts")[0]["position"]:
            break
    assert call("admin/shifts")[0]["position"]
    print("PASS Android GPS through Capacitor and PostGIS", flush=True)
    tap(wait_for("Pausar"))
    wait_for("Reanudar")
    assert call("admin/shifts")[0]["status"] == "PAUSED"
    tap(wait_for("Reanudar"))
    wait_for("Pausar")
    assert call("admin/shifts")[0]["status"] == "ACTIVE"
    print("PASS Android pause and resume", flush=True)
    shell("input", "keyevent", "KEYCODE_HOME")
    background_start = datetime.now(timezone.utc)
    assert "isForeground=true" in shell("dumpsys", "activity", "services", APP)
    for _ in range(6):
        time.sleep(4)
        position(-74.517, -13.518)
    background_end = datetime.now(timezone.utc)
    launch()
    wait_for("Pausar")

    def background_fix():
        return any(
            e["event_type"] == "POSITION"
            and abs(e["payload"]["longitude"] + 74.517) < 0.0001
            and background_start
            <= datetime.fromisoformat(e["recorded_at"])
            <= background_end
            for e in call("admin/shifts/" + shift["id"] + "/events")
        )

    for _ in range(25):
        if background_fix():
            break
        time.sleep(1)
    assert background_fix()
    print(
        "PASS Android fix sent while app was in background and recovered on resume",
        flush=True,
    )
    shell("am", "force-stop", APP)
    launch()
    wait_for("Pausar")
    print("PASS Android session survives process restart", flush=True)
    wait_for("Ruta QA 1 parada programada Ver recorrido")
    # Simulate a radio outage only on the test emulator. Return both radios to their initial state.
    assert adb("emu", "avd", "name").splitlines()[0] == "CRUZA_QA36"
    assert all(
        shell("settings", "get", "global", setting) == "1"
        for setting in ("wifi_on", "mobile_data")
    )
    try:
        shell("svc", "wifi", "disable")
        shell("svc", "data", "disable")
        wait_for("Sin red")
        tap(wait_for("Ruta"))
        tap(wait_for("Confirmar parada"))
        wait_for("Pendiente de envío")
        assert (
            call("public/sectors/" + sector + "/service")["services"][0]["status"]
            == "IN_PROGRESS"
        )
        shell("am", "force-stop", APP)
        launch()
        wait_for("Sin red")
        tap(wait_for("Ruta"))
        wait_for("Pendiente de envío")
    finally:
        shell("svc", "data", "enable")
        shell("svc", "wifi", "enable")
    wait_for("En línea")
    for _ in range(45):
        if (
            call("public/sectors/" + sector + "/service")["services"][0]["status"]
            == "SERVED"
        ):
            break
        time.sleep(0.5)
    assert (
        call("public/sectors/" + sector + "/service")["services"][0]["status"]
        == "SERVED"
    )
    events = call("admin/shifts/" + shift["id"] + "/events")
    assert sum(e["event_type"] == "SECTOR_CONFIRMED" for e in events) == 1
    print(
        "PASS Android offline queue survives restart and drains exactly once",
        flush=True,
    )
    tap(wait_for("Jornada"))
    tap(wait_for("Finalizar"))
    wait_for("INICIAR JORNADA")
    assert call("admin/shifts")[0]["status"] == "FINISHED"
    print("PASS Android ordered stop, public progress and confirmed finish", flush=True)
    tap(wait_for("Más"))
    tap(wait_for("Cerrar sesión"))
    wait_for("Iniciar sesión")
    print("PASS Android logout", flush=True)


if __name__ == "__main__":
    run()
