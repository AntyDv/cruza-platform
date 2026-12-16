"""Use a dedicated empty migrated test database. Operational databases are refused."""

import asyncio
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from app.core.config import settings
from app.core.database import engine
from app.main import app
from fastapi.testclient import TestClient
from scripts.provision_admin import bootstrap

pytestmark = pytest.mark.skipif(
    not os.getenv("CRUZA_TEST_DB"), reason="requires isolated PostGIS fixture"
)


def test_field_to_municipality_and_public(tmp_path, monkeypatch):
    assert settings.db_host == "127.0.0.1"
    assert settings.postgres_db.startswith("cruza_test_")
    assert (
        settings.postgres_db == os.environ["CRUZA_TEST_DB"]
        and settings.app_env == "test"
    )
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    password = secrets.token_urlsafe(20)
    import app.platform_dashboard as dashboard

    monkeypatch.setattr(dashboard, "WORKSPACE", tmp_path)
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)

    async def seed():
        for i in ("900001", "900002"):
            await bootstrap("QA " + i, i, "qa" + i, password)
        await engine.dispose()

    asyncio.run(seed())
    with TestClient(app) as client:

        def api(path, auth=None, data=None, code=200, method=None):
            r = client.request(
                method or ("POST" if data is not None else "GET"),
                "/api/v1" + path,
                headers={"Authorization": "Bearer " + auth} if auth else {},
                json=data,
            )
            assert r.status_code == code, (
                path,
                r.status_code,
                r.text[:180] if r.status_code >= 400 else "unexpected status",
            )
            if r.content:
                return r.json()

        def login(name):
            return api(
                "/auth/admin/login", data=dict(username=name, password=password)
            )["access_token"]

        assert api("/health/ready")["status"] == "ready"
        api("/vehicles", code=401)
        api("/platform/runs", code=401)
        api(
            "/auth/admin/login",
            data=dict(username="qa900001", password="wrong"),
            code=401,
        )
        a = login("qa900001")
        b = login("qa900002")
        t = api("/admin/me", a)["tenant_id"]
        assert len(api("/territories", b)) == 1
        api("/territories/900001", b, code=404)
        api("/territories", a, dict(name="Otra QA", ubigeo="900003"), 403)
        user = api(
            "/admin/users",
            a,
            dict(username="reviewer", password=password, role="SUPERVISOR"),
            201,
        )
        reader = login("reviewer")
        api("/admin/shifts", reader)
        api("/admin/users", reader, code=403)
        api(
            "/admin/notices/00000000-0000-0000-0000-000000000001/withdraw",
            reader,
            {},
            403,
        )
        api(
            "/admin/users",
            reader,
            dict(username="reviewer2", password=password, role="ADMIN"),
            403,
        )
        api(
            "/admin/users/" + user["id"],
            a,
            dict(active=False, role="SUPERVISOR"),
            method="PATCH",
        )
        api("/admin/me", reader, code=401)
        payload = dict(
            tenant_id=t,
            code="QA-TRUCK",
            vehicle_type="QA truck",
            status="ACTIVE",
            data_class="OBSERVED",
        )
        api("/vehicles", b, payload, 404)
        v = api("/vehicles", a, payload, 201)["id"]
        api("/vehicles/" + v, b, code=404)
        assert not api("/vehicles?tenant_id=" + t, b)
        d = api(
            "/admin/drivers",
            a,
            dict(
                username="test-driver", display_name="QA Conductor", password=password
            ),
            201,
        )["id"]
        api("/admin/drivers/" + d + "/assignment", b, dict(vehicle_id=v), 404, "PUT")
        api("/admin/drivers/" + d + "/assignment", a, dict(vehicle_id=v), method="PUT")
        path = "/territories/900001/sectors"
        polygon = dict(
            type="Polygon",
            coordinates=[[[-75, -14], [-74, -14], [-74, -13], [-75, -13], [-75, -14]]],
        )
        sector = api(path, a, dict(name="Sector QA", geometry=polygon), 201)["id"]
        api(path, b, code=404)
        points = path + "/" + sector + "/collection-points"
        p = dict(
            node_type="QA", location=dict(type="Point", coordinates=[-74.5, -13.5])
        )
        sim = api(points, a, p, 201)["id"]
        api("/admin/routes", a, dict(name="Excluded", point_ids=[sim]), 422)
        point = api(points, a, dict(**p, is_synthetic=False), 201)["id"]
        route = api("/admin/routes", a, dict(name="Ruta QA", point_ids=[point]), 201)[
            "id"
        ]
        now = datetime.now(timezone.utc)

        def stamp(minutes=0):
            return (now + timedelta(minutes=minutes)).isoformat()

        cal = dict(
            vehicle_id=v, route_id=route, starts_at=stamp(-10), ends_at=stamp(90)
        )
        service = api("/admin/calendar", a, cal, 201)["id"]
        api("/admin/calendar", a, cal, 409)
        api(
            "/admin/calendar/" + service + "/estimate",
            a,
            dict(sector_id=sector, earliest=stamp(5), latest=stamp(25)),
            method="PUT",
        )
        api(
            "/admin/notices",
            a,
            dict(sector_id=sector, message="Aviso QA", expires_at=stamp(30)),
            201,
        )
        assert (
            api("/public/locate", data=dict(latitude=-13.5, longitude=-74.5))[0]["id"]
            == sector
        )
        assert api("/public/locate", data=dict(latitude=1, longitude=1)) == []
        pub = "/public/sectors/" + sector + "/service"
        bulletin = api("/admin/notices", a)[0]
        assert api("/admin/calendar", a)[0]["windows"][0]["sector"] == "Sector QA"
        assert api(pub)["notices"][0]["id"] == bulletin["id"]
        assert not api("/admin/notices", b)
        withdraw = "/admin/notices/" + bulletin["id"] + "/withdraw"
        api(withdraw, b, {}, 404)
        result = api(withdraw, a, {})
        assert api(withdraw, a, {}) == result
        assert not api(pub)["notices"]
        assert not api("/admin/notices", a)
        assert api(pub)["services"][0]["estimate"]["data_class"] == "OFFICIAL_ESTIMATED"
        token = api(
            "/auth/driver/login", data=dict(username="test-driver", password=password)
        )["access_token"]
        api("/admin/shifts", token, code=401)
        assert api(path, token)[0]["id"] == sector
        api("/territories/900002/sectors", token, code=404)
        assert api("/drivers/me/vehicle", token)["id"] == v
        shift = api("/driver/shifts", token, {}, 201)["id"]
        api("/driver/shifts", token, {}, 409)
        assert api("/admin/shifts", a)[0]["id"] == shift
        assert not api("/admin/shifts", b)
        assert api(pub)["services"][0]["status"] == "IN_PROGRESS"
        base = "/driver/shifts/" + shift
        api(base + "/pause", token, {})
        denied = dict(
            event_type="POSITION",
            event_id=str(uuid4()),
            recorded_at=datetime.now(timezone.utc).isoformat(),
            latitude=-13.51,
            longitude=-74.5,
            accuracy_m=5,
        )
        api(base + "/events/sync", token, dict(events=[denied]), 409)
        api(base + "/resume", token, {})
        api(base + "/events/sync", token, dict(events=[denied]), 409)
        api("/admin/drivers/" + d, a, dict(active=False), 409, "PATCH")
        stop = api(base + "/stops", token)[0]["id"]

        def event(kind, **fields):
            return dict(
                event_type=kind,
                event_id=str(uuid4()),
                recorded_at=datetime.now(timezone.utc).isoformat(),
                **fields,
            )

        events = [
            event("POSITION", latitude=-13.5, longitude=-74.5, accuracy_m=5),
            event("INCIDENT", incident_type="OTHER", description="QA private"),
            event("SECTOR_CONFIRMED", sector_id=sector, stop_id=stop),
        ]
        ids = [e["event_id"] for e in events]
        sync = base + "/events/sync"
        invalid = dict(events[-1], stop_id=str(uuid4()))
        api(sync, token, dict(events=[*events[:2], invalid]), 409)
        assert not api("/admin/incidents", a)
        assert api(sync, token, dict(events=events))["accepted"] == ids
        assert api(sync, token, dict(events=events))["duplicate"] == ids
        api(sync, token, dict(events=[dict(events[0], latitude=0)]), 409)
        assert api("/admin/shifts", a)[0]["position"]["accuracy_m"] == 5
        assert api(base + "/stops", token)[0]["completed"]
        assert not api("/admin/incidents", b)
        assert len(api("/admin/incidents", a)) == 1
        api("/admin/incidents/" + ids[1] + "/resolve", a, dict(resolution="OK"))
        public = api(pub)
        assert public["services"][0]["status"] == "SERVED"
        assert not any(
            s in str(public)
            for s in (d, shift, v, "QA private", "latitude", "Conductor", "longitude")
        )
        finish = event("SHIFT_FINISHED")
        api(sync, token, dict(events=[finish]))
        assert api(sync, token, dict(events=[finish]))["duplicate"] == [
            finish["event_id"]
        ]
        assert api("/driver/shifts/history", token)[0]["status"] == "FINISHED"
        api(
            sync,
            token,
            dict(
                events=[
                    event("POSITION", latitude=-13.5, longitude=-74.5, accuracy_m=5)
                ]
            ),
            409,
        )
        assert api(sync, token, dict(events=events))["duplicate"] == ids
        assert api("/admin/audit", a)
        api("/auth/logout", token, {}, 204)
        api("/drivers/me", token, code=401)
        from tools.cruza_optimizer.tests.test_optimizer import fixture
        from tools.cruza_sim_core.tests.test_sim_core import (
            valid_config as demand_config,
        )
        from tools.cruza_sim_ops.tests.test_sim_ops import valid_config

        api(
            "/platform/execute/optimizer",
            a,
            dict(config=dict(fixture(), nested={"data_class": "OBSERVED"})),
            422,
        )
        for name, config in [
            ("sim-core", demand_config()),
            ("optimizer", fixture()),
            ("sim-ops", valid_config()),
        ]:
            result = api("/platform/execute/" + name, a, dict(config=config))
            assert result["data_class"] == "SIMULATED"
            api(
                "/platform/execute/" + name,
                a,
                dict(config=dict(config, data_class="OBSERVED")),
                422,
            )
        from tools.cruza_integration.tests.test_eval_adapter import fixtures

        opt, ops, *_ = fixtures(tmp_path)
        result = api(
            "/platform/execute/evaluation",
            a,
            dict(optimizer_config=opt, ops_config=ops),
        )
        assert result["data_class"] == "SIMULATED"
        runs = api("/platform/runs", a)
        assert runs["count"] >= 3
        path = "/platform/artifact?path=" + runs["items"][0]["artifact"]
        assert api(path, a)
        api(path, b, code=403)
        assert api("/platform/runs", b)["count"] == 0
        api("/admin/drivers/" + d, a, dict(active=False), method="PATCH")
        api("/vehicles/" + v, a, dict(status="INACTIVE"), method="PATCH")
        api(
            "/admin/municipality",
            a,
            dict(name="QA actualizado", contact="Atención QA"),
            method="PATCH",
        )
        assert api(pub)["contact"] == "Atención QA"
        api("/auth/admin/logout", a, {}, 204)
        api("/admin/me", a, code=401)
