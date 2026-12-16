"""Browser integration for a dedicated, freshly migrated, local PostGIS database."""

import asyncio
import json
import os
import secrets
import socket
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))
sys.path.insert(0, str(ROOT))
origins = ["http://127.0.0.1:58009", "http://127.0.0.1:58010", "https://localhost"]
os.environ["CORS_ORIGINS"] = json.dumps(origins)

from app.core.config import settings
from app.core.database import engine
from scripts.provision_admin import bootstrap
from scripts.serve import serve

API = "http://127.0.0.1:58008/api/v1"
password = secrets.token_urlsafe(24)


async def provision():
    await bootstrap("QA Municipalidad", "999998", "qa-admin", password)
    await engine.dispose()


def start():
    if not (
        settings.app_env == "test"
        and settings.postgres_db.startswith("cruza_test_")
        and settings.postgres_db == os.environ.get("CRUZA_TEST_DB")
        and settings.db_host == "127.0.0.1"
    ):
        raise RuntimeError("Refusing to run outside dedicated local test database")
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    for port in [58008, 58009, 58010]:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))
    asyncio.run(provision())
    threading.Thread(target=serve, args=(58008,), daemon=True).start()
    for i in range(40):
        try:
            if httpx.get(API + "/health/ready").status_code == 200:
                break
        except httpx.TransportError:
            pass
        time.sleep(0.25)
    else:
        raise RuntimeError("Test API unavailable")

    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    for idx, name in enumerate(["operator-android", "neighbor-pwa"]):
        httpd = ThreadingHTTPServer(
            ("127.0.0.1", 58009 + idx),
            partial(Quiet, directory=str(ROOT / "apps" / name / "dist")),
        )
        threading.Thread(target=httpd.serve_forever, daemon=True).start()


def prepare():
    client = httpx.Client(base_url=API + "/")

    def call(path, data=None, method=None):
        r = client.request(method or ("POST" if data else "GET"), path, json=data)
        r.raise_for_status()
        return r.json()

    key = call("auth/admin/login", dict(username="qa-admin", password=password))[
        "access_token"
    ]
    client.headers["Authorization"] = "Bearer " + key
    tenant = call("admin/me")["tenant_id"]
    v = call(
        "vehicles",
        dict(
            tenant_id=tenant,
            code="QA-01",
            vehicle_type="QA truck",
            status="ACTIVE",
            data_class="OBSERVED",
        ),
    )["id"]
    d = call(
        "admin/drivers",
        dict(username="qa-driver", display_name="Campo QA", password=password),
    )["id"]
    call("admin/drivers/" + d + "/assignment", dict(vehicle_id=v), "PUT")
    path = "territories/999998/sectors"
    s = call(
        path,
        dict(
            name="Sector prueba",
            geometry=dict(
                type="Polygon",
                coordinates=[
                    [[-75, -14], [-74, -14], [-74, -13], [-75, -13], [-75, -14]]
                ],
            ),
        ),
    )["id"]
    p = call(
        path + "/" + s + "/collection-points",
        dict(
            node_type="Punto QA",
            location=dict(type="Point", coordinates=[-74.5, -13.5]),
            is_synthetic=False,
        ),
    )["id"]
    route = call("admin/routes", dict(name="Ruta QA", point_ids=[p]))["id"]

    def when(n):
        return (datetime.now(timezone.utc) + timedelta(minutes=n)).isoformat()

    c = call(
        "admin/calendar",
        dict(vehicle_id=v, route_id=route, starts_at=when(-30), ends_at=when(90)),
    )["id"]
    call(
        "admin/calendar/" + c + "/estimate",
        dict(sector_id=s, earliest=when(2), latest=when(25)),
        "PUT",
    )
    samples = []
    for _ in range(30):
        before = time.perf_counter()
        assert call("public/sectors/" + s + "/service")["services"]
        samples.append((time.perf_counter() - before) * 1000)
    print(
        "PASS local public 30 reads p50=%.1f p95=%.1f ms"
        % (sorted(samples)[14], sorted(samples)[28]),
        flush=True,
    )
    return call, s


def exercise(browser):
    call, sector = prepare()
    errors = []

    def page():
        ctx = browser.new_context(
            permissions=["geolocation"],
            geolocation={"longitude": -74.5, "latitude": -13.5, "accuracy": 5},
            viewport={"width": 390, "height": 844},
        )
        p = ctx.new_page()
        p.set_default_timeout(12000)
        p.on("pageerror", lambda error: errors.append(error.name))
        return p

    def capture(p, name):
        if os.getenv("CRUZA_QA_SCREENSHOTS"):
            p.screenshot(
                path=Path(os.environ["CRUZA_QA_SCREENSHOTS"]) / (name + ".png")
            )
        assert p.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        ), name

    def login(p, user):
        p.locator("input[autocomplete=username]").fill(user)
        p.locator("input[type=password]").fill(password)
        p.get_by_role("button", name="Iniciar sesión").click()

    admin = page()
    admin.goto(API + "/dashboard")
    login(admin, "qa-admin")
    for label, title in [
        ("Flota", "Conductores"),
        ("Territorio", "Sectores"),
        ("Actividad", "Actividad reciente"),
        ("Municipio", "Personal municipal"),
    ]:
        admin.get_by_role("button", name=label, exact=True).click()
        admin.get_by_role("heading", name=title, exact=True).wait_for()
    admin.get_by_role("button", name="Calendario").click()
    admin.locator("#notice select").select_option(sector)
    admin.locator("#notice input[name=message]").fill("Aviso integral QA")
    admin.locator("#notice input[name=expires_at]").fill(
        (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
    )
    admin.get_by_text("Publicar aviso").click()
    admin.get_by_text("Operación confirmada.").wait_for()
    print("PASS municipal login and public notice", flush=True)
    from tools.cruza_sim_core.tests.test_sim_core import valid_config

    admin.get_by_role("button", name="Laboratorio").click()
    admin.get_by_role("button", name="Simular demanda").first.click()
    admin.locator("#simcoreFile").set_input_files(
        {
            "name": "qa.json",
            "mimeType": "application/json",
            "buffer": json.dumps(valid_config()).encode(),
        }
    )
    admin.locator("#runSimcore").click()
    expect(admin.locator("#executionResult")).to_contain_text("SIMULATED")
    admin.locator("#runRows a").first.wait_for()
    print("PASS SIM CORE execution and tenant history via dashboard", flush=True)
    neighbor = page()
    neighbor.route("https://server.arcgisonline.com/**", lambda route: route.abort())
    neighbor.goto(origins[1])
    neighbor.locator(".service select").nth(0).select_option("999998")
    neighbor.locator(".service select").nth(1).select_option(sector)
    neighbor.get_by_text("Aviso integral QA").wait_for()
    neighbor.get_by_text("Llegada estimada", exact=False).wait_for()
    neighbor.locator(".service select").nth(0).select_option("")
    neighbor.locator(".locate-button").click()
    neighbor.get_by_text("Aviso integral QA").wait_for(timeout=20000)
    capture(neighbor, "vecino")
    print("PASS public schedule, notification, GPS and manual sector", flush=True)
    driver = page()
    driver.on(
        "response",
        lambda r: (
            print("sync", r.status, flush=True) if r.url.endswith("/sync") else None
        ),
    )
    driver.goto(origins[0])
    login(driver, "qa-driver")
    with driver.expect_response(lambda r: r.url.endswith("/stops")) as cached:
        driver.get_by_text("INICIAR JORNADA", exact=True).click()
    assert cached.value.status == 200
    driver.get_by_text("1 parada programada", exact=True).wait_for()
    driver.get_by_text("Pausar", exact=True).wait_for()
    admin.get_by_role("button", name="Jornadas", exact=True).click()
    admin.get_by_text("Campo QA").wait_for()
    capture(admin, "admin")
    capture(driver, "driver")
    driver.context.set_offline(True)
    driver.get_by_text("Sin red", exact=True).wait_for()
    driver.locator("nav").get_by_text("Ruta", exact=True).click()
    driver.get_by_text("Confirmar parada").wait_for()
    driver.context.set_geolocation(
        {"longitude": -74.501, "latitude": -13.501, "accuracy": 5}
    )
    driver.wait_for_timeout(700)
    driver.get_by_text("Confirmar parada").click()
    driver.get_by_text("Pendiente de envío").wait_for()
    driver.locator("nav").get_by_text("Jornada", exact=True).click()
    driver.get_by_text("Incidencia", exact=True).click()
    driver.locator("textarea").fill("Incidencia QA privada")
    driver.locator("button[type=submit]").click()
    driver.get_by_text("Incidencia QA privada").wait_for()
    assert not call("admin/incidents")
    driver.locator("nav").get_by_text("Jornada", exact=True).click()
    assert driver.evaluate(
        "Object.values(localStorage).every(v=>!v.includes('Incidencia QA privada'))"
    )
    # Drop a single response after the real transaction has been committed.
    lost = []

    def lose_response(route):
        response = route.fetch()
        assert response.status == 200
        lost.extend(response.json()["accepted"])
        route.abort()

    driver.route("**/events/sync", lose_response, times=1)
    driver.context.set_offline(False)
    expect(driver.get_by_role("alert")).to_contain_text("Sin conexión", timeout=12000)
    assert lost
    assert len(call("admin/incidents")) == 1
    with driver.expect_response(lambda r: r.url.endswith("/events/sync")) as ack:
        driver.get_by_role("button", name="Sincronizar", exact=False).click()
    assert set(lost) <= set(ack.value.json()["duplicate"])
    print("PASS replay after lost acknowledgement", flush=True)
    for _ in range(35):
        if call("admin/incidents") and call("admin/shifts")[0]["position"]:
            break
        driver.wait_for_timeout(400)
    print(
        "reconnection",
        len(call("admin/incidents")),
        bool(call("admin/shifts")[0]["position"]),
        driver.locator("[role=alert]").all_inner_texts(),
        flush=True,
    )
    assert len(call("admin/incidents")) == 1 and call("admin/shifts")[0]["position"]
    admin.get_by_role("button", name="Incidencias").click()
    admin.get_by_role("cell", name="Incidencia QA privada").wait_for()
    neighbor.get_by_text("Actualizar", exact=True).click()
    neighbor.get_by_text("Sector atendido", exact=True).wait_for()
    assert "Campo QA" not in neighbor.locator("body").inner_text()
    assert "Incidencia QA privada" not in neighbor.locator("body").inner_text()
    driver.locator("nav").get_by_text("Jornada", exact=True).click()
    driver.context.set_offline(True)
    driver.get_by_text("Finalizar", exact=True).click()
    driver.get_by_text("Cierre pendiente", exact=False).wait_for()
    assert call("admin/shifts")[0]["status"] == "ACTIVE"
    driver.context.set_offline(False)
    for _ in range(30):
        if call("admin/shifts")[0]["status"] == "FINISHED":
            break
        driver.wait_for_timeout(250)
    assert call("admin/shifts")[0]["status"] == "FINISHED"
    admin.get_by_role("button", name="Calendario").click()
    admin.get_by_role("cell", name="Aviso integral QA").wait_for()
    admin.locator("#withdraw select").select_option(index=1)
    admin.get_by_role("button", name="Retirar publicación").click()
    admin.get_by_text("Operación confirmada.").wait_for()
    neighbor.get_by_text("Actualizar", exact=True).click()
    expect(neighbor.get_by_text("Aviso integral QA")).to_have_count(0)
    neighbor.get_by_text("Sector atendido", exact=True).wait_for()
    print("PASS municipal withdrawal propagated to the public view", flush=True)
    admin.get_by_role("button", name="Cerrar sesión").click()
    admin.locator("#login").wait_for()
    expect(admin.locator("#work")).to_be_empty()
    expect(admin.locator("#executionResult")).to_be_empty()
    neighbor.context.set_geolocation({"longitude": 1, "latitude": 1, "accuracy": 5})
    neighbor.locator(".locate-button").click()
    neighbor.get_by_text("Ubicación fuera de cobertura.", exact=False).wait_for(
        timeout=20000
    )
    print("PASS logout and outside service area", flush=True)
    # A page reload loses the browser token but keeps unacknowledged encrypted events.
    driver.get_by_text("INICIAR JORNADA", exact=True).click()
    driver.get_by_text("Pausar", exact=True).wait_for()
    driver.context.set_offline(True)
    driver.get_by_text("Incidencia", exact=True).click()
    driver.locator("textarea").fill("Incidencia tras recarga QA")
    driver.locator("button[type=submit]").click()
    driver.get_by_text("Incidencia tras recarga QA").wait_for()
    driver.goto("about:blank")
    driver.context.set_offline(False)
    driver.goto(origins[0])
    login(driver, "qa-driver")
    for _ in range(30):
        if len(call("admin/incidents")) == 2:
            break
        driver.wait_for_timeout(250)
    assert len(call("admin/incidents")) == 2
    driver.get_by_text("Finalizar", exact=True).click()
    driver.get_by_text("INICIAR JORNADA", exact=True).wait_for()
    print("PASS durable queue and login after browser restart", flush=True)
    assert not errors, errors
    print(
        "PASS real browser login, shift, GPS, offline stop, incident, reconnection, public status, end",
        flush=True,
    )


if __name__ == "__main__":
    import tempfile

    import app.platform_dashboard as dashboard

    # Exercise the real API with an isolated output directory and no existing runs.
    dashboard.ROOT = Path(tempfile.mkdtemp(prefix="cruza-browser-"))
    dashboard.WORKSPACE = dashboard.ROOT / "qa-results"
    start()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True, executable_path=os.environ.get("CRUZA_CHROME")
        )
        try:
            exercise(browser)
        finally:
            browser.close()
