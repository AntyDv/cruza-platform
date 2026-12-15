"""Unify census and driver heads. Preserve existing operational data."""

from alembic import op

revision = "operations001"
down_revision = ("a99afcb7e850", "driver001")
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE municipal_users (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id uuid NOT NULL REFERENCES tenants,
      username varchar(80) NOT NULL UNIQUE,
      password_hash varchar(255) NOT NULL,
      role text NOT NULL CHECK (role IN ('ADMIN','SUPERVISOR')),
      active boolean NOT NULL DEFAULT true
    );
    CREATE INDEX municipal_scope ON municipal_users(tenant_id);
    CREATE TABLE municipal_sessions (
      digest text PRIMARY KEY, user_id uuid NOT NULL REFERENCES municipal_users,
      expires_at timestamptz NOT NULL, revoked_at timestamptz
    );
    CREATE INDEX municipal_sessions_user ON municipal_sessions(user_id);
    CREATE TABLE operation_audit (
      id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
      tenant_id uuid NOT NULL REFERENCES tenants,
      actor uuid NOT NULL, action text NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX audit_scope ON operation_audit(tenant_id, recorded_at DESC);
    ALTER TABLE source_registry ADD COLUMN tenant_id uuid REFERENCES tenants;
    ALTER TABLE vehicles ADD CONSTRAINT fleet_scope UNIQUE(tenant_id,id);
    ALTER TABLE collection_points ADD CONSTRAINT point_scope UNIQUE(tenant_id,id);
    ALTER TABLE drivers ADD CONSTRAINT driver_scope UNIQUE(tenant_id,id);
    ALTER TABLE driver_vehicle_assignments
      ADD FOREIGN KEY(tenant_id,driver_id) REFERENCES drivers(tenant_id,id) NOT VALID,
      ADD FOREIGN KEY(tenant_id,vehicle_id) REFERENCES vehicles(tenant_id,id) NOT VALID;
    ALTER TABLE driver_shifts
      ADD CONSTRAINT shift_scope UNIQUE(tenant_id,id),
      ADD FOREIGN KEY(tenant_id,driver_id) REFERENCES drivers(tenant_id,id) NOT VALID,
      ADD FOREIGN KEY(tenant_id,vehicle_id) REFERENCES vehicles(tenant_id,id) NOT VALID;
    ALTER TABLE driver_shift_events
      ADD FOREIGN KEY(tenant_id,shift_id) REFERENCES driver_shifts(tenant_id,id) NOT VALID,
      ADD COLUMN resolution text,
      ADD COLUMN resolved_at timestamptz;
    CREATE INDEX shift_event_lookup ON driver_shift_events(tenant_id,shift_id,event_type,recorded_at DESC);
    CREATE INDEX incident_lookup ON driver_shift_events(tenant_id,recorded_at DESC) WHERE event_type='INCIDENT';
    CREATE TABLE service_routes (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL REFERENCES tenants,
      name varchar(120) NOT NULL, UNIQUE(tenant_id,id), UNIQUE(tenant_id,name)
    );
    CREATE TABLE route_stops (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL,
      route_id uuid NOT NULL, point_id uuid NOT NULL, sequence integer NOT NULL CHECK(sequence > 0),
      FOREIGN KEY(tenant_id,route_id) REFERENCES service_routes(tenant_id,id),
      FOREIGN KEY(tenant_id,point_id) REFERENCES collection_points(tenant_id,id),
      UNIQUE(route_id,sequence), UNIQUE(route_id,point_id)
    );
    CREATE INDEX stop_point ON route_stops(point_id);
    CREATE TABLE service_calendar (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant_id uuid NOT NULL,
      vehicle_id uuid NOT NULL, route_id uuid NOT NULL,
      starts_at timestamptz NOT NULL, ends_at timestamptz NOT NULL,
      cancelled boolean NOT NULL DEFAULT false, CHECK(ends_at > starts_at),
      FOREIGN KEY(tenant_id,vehicle_id) REFERENCES vehicles(tenant_id,id),
      FOREIGN KEY(tenant_id,route_id) REFERENCES service_routes(tenant_id,id),
      UNIQUE(tenant_id,id)
    );
    CREATE INDEX calendar_lookup ON service_calendar(tenant_id,vehicle_id,starts_at) WHERE NOT cancelled;
    ALTER TABLE driver_shifts ADD COLUMN service_id uuid UNIQUE,
      ADD FOREIGN KEY(tenant_id,service_id) REFERENCES service_calendar(tenant_id,id);
    CREATE TABLE shift_pauses (
      shift_id uuid NOT NULL REFERENCES driver_shifts,
      paused_at timestamptz NOT NULL, resumed_at timestamptz,
      PRIMARY KEY(shift_id,paused_at), CHECK(resumed_at IS NULL OR resumed_at >= paused_at)
    );
    INSERT INTO shift_pauses(shift_id,paused_at)
      SELECT id,paused_at FROM driver_shifts WHERE status='PAUSED' AND paused_at IS NOT NULL;
    CREATE TABLE completed_stops (
      service_id uuid NOT NULL REFERENCES service_calendar, stop_id uuid NOT NULL REFERENCES route_stops,
      event_id uuid NOT NULL UNIQUE REFERENCES driver_shift_events, PRIMARY KEY(service_id,stop_id)
    );
    CREATE TABLE service_windows (
      service_id uuid NOT NULL REFERENCES service_calendar, sector_id uuid NOT NULL REFERENCES sectors,
      earliest timestamptz NOT NULL, latest timestamptz NOT NULL,
      CHECK(latest > earliest), PRIMARY KEY(service_id,sector_id)
    );
    CREATE TABLE public_notices (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(), sector_id uuid NOT NULL REFERENCES sectors,
      message varchar(360) NOT NULL, published_at timestamptz NOT NULL DEFAULT now(),
      expires_at timestamptz NOT NULL CHECK(expires_at > published_at)
    );
    CREATE INDEX notices_by_sector ON public_notices(sector_id,expires_at);
    """)


def downgrade():
    raise RuntimeError("Use a reviewed recovery procedure to preserve operations.")
