from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest
from app.core.driver_auth import (
    TOKEN_AUDIENCE,
    TOKEN_ISSUER,
    TOKEN_TTL,
    create_access_token,
)
from app.main import app
from app.schemas.driver import DriverRead
from app.schemas.driver_shift import ShiftEventsSyncRequest
from pydantic import ValidationError


def test_driver_profile_uses_android_contract_keys():
    profile = DriverRead(
        id=uuid4(),
        display_name="Driver",
        license_number=None,
        territory_ubigeo="150101",
        assigned_vehicle=None,
    )

    assert set(profile.model_dump()) == {
        "id",
        "display_name",
        "license_number",
        "territory_ubigeo",
        "assigned_vehicle",
    }


def test_shift_finish_is_a_valid_sync_event():
    event_id = uuid4()
    request = ShiftEventsSyncRequest.model_validate(
        {
            "events": [
                {
                    "event_id": str(event_id),
                    "event_type": "SHIFT_FINISHED",
                    "recorded_at": "2026-12-15T12:00:00-05:00",
                }
            ]
        }
    )

    assert request.events[0].event_type == "SHIFT_FINISHED"
    assert request.events[0].recorded_at.utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "event",
    [
        {
            "event_type": "POSITION",
            "latitude": 91,
            "longitude": 0,
            "accuracy_m": 1,
        },
        {
            "event_type": "POSITION",
            "latitude": 0,
            "longitude": 181,
            "accuracy_m": 1,
        },
        {
            "event_type": "POSITION",
            "latitude": 0,
            "longitude": 0,
            "accuracy_m": 0,
        },
    ],
)
def test_position_events_reject_invalid_coordinates_and_accuracy(event):
    event.update(
        event_id=str(uuid4()),
        recorded_at="2026-12-15T12:00:00Z",
    )
    with pytest.raises(ValidationError):
        ShiftEventsSyncRequest.model_validate({"events": [event]})


def test_driver_token_is_signed_and_expires_in_short_window(monkeypatch):
    import secrets

    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("CRUZA_DRIVER_TOKEN_SECRET", secret)
    issued_at = datetime.now(timezone.utc)
    token = create_access_token(uuid4(), uuid4(), issued_at)

    claims = jwt.decode(
        token,
        secret,
        algorithms=["HS256"],
        audience=TOKEN_AUDIENCE,
        issuer=TOKEN_ISSUER,
    )
    assert claims["role"] == "DRIVER"
    assert claims["exp"] - claims["iat"] == TOKEN_TTL.total_seconds()


def test_conductor_routes_are_registered():
    paths = {path.removeprefix("/api/v1") for path in app.openapi()["paths"]}
    assert {
        "/auth/driver/login",
        "/auth/logout",
        "/drivers/me",
        "/drivers/me/vehicle",
        "/driver/shifts/active",
        "/driver/shifts",
        "/driver/shifts/{shift_id}/pause",
        "/driver/shifts/{shift_id}/resume",
        "/driver/shifts/{shift_id}/finish",
        "/driver/shifts/{shift_id}/events/sync",
    }.issubset(paths)
