import React from 'react';
import { AlertTriangle, Navigation, MapPin, RefreshCw } from 'lucide-react';
import type {
  Stop,
  DriverProfile,
  GpsState,
  ShiftState,
  TabType,
  Vehicle,
  PendingIncident,
} from '../types';
import { ShiftCard } from '../components/ShiftCard';
import { GpsCard } from '../components/GpsCard';
import { EmptyState } from '../components/EmptyState';

interface JornadaScreenProps {
  stops: Stop[] | null;
  online: boolean;
  shiftState: ShiftState;
  startTime: number | null;
  driver: DriverProfile;
  vehicle: Vehicle | null;
  gpsState: GpsState;
  pendingIncidents: PendingIncident[];
  onStartShift: () => void;
  onPauseShift: () => void;
  onResumeShift: () => void;
  onFinishShift: () => void;
  onRefreshGps: () => void;
  onRequestGpsPermission: () => void;
  onNavigateTab: (tab: TabType) => void;
  onReportIncident: () => void;
}

export const JornadaScreen: React.FC<JornadaScreenProps> = ({
  shiftState,
  stops,
  online,
  startTime,
  driver,
  vehicle,
  gpsState,
  pendingIncidents,
  onStartShift,
  onPauseShift,
  onResumeShift,
  onFinishShift,
  onRefreshGps,
  onRequestGpsPermission,
  onNavigateTab,
  onReportIncident,
}) => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', paddingBottom: '24px' }}>
      {/* 1. Shift Controller */}
      <ShiftCard
        shiftState={shiftState}
        startTime={startTime}
        driver={driver}
        vehicle={vehicle}
        onStartShift={onStartShift}
        onPauseShift={onPauseShift}
        onResumeShift={onResumeShift}
        onFinishShift={onFinishShift}
      />

      {/* 2. Real GPS Sensor Card */}
      <GpsCard
        gpsState={gpsState}
        enabled={shiftState === 'ACTIVE'}
        onRefresh={onRefreshGps}
        onRequestPermission={onRequestGpsPermission}
      />

      {/* 3. Quick Navigation Actions */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: '10px',
        }}
      >
        <button
          onClick={() => onNavigateTab('ruta')}
          className="glass-card"
          style={{
            padding: '12px',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
            textAlign: 'left',
            cursor: 'pointer',
            border: '1px solid var(--border-subtle)',
          }}
        >
          <div
            style={{
              padding: '6px',
              borderRadius: '8px',
              background: 'var(--accent-cyan-glow)',
              color: 'var(--accent-cyan)',
              width: 'fit-content',
            }}
          >
            <Navigation size={18} />
          </div>
          <div>
            <div style={{ fontSize: '13px', fontWeight: 700, color: '#ffffff' }}>Ruta</div>
            <div style={{ fontSize: '10px', color: 'var(--text-secondary)' }}>Recorrido</div>
          </div>
        </button>

        <button
          onClick={() => onNavigateTab('paradas')}
          className="glass-card"
          style={{
            padding: '12px',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
            textAlign: 'left',
            cursor: 'pointer',
            border: '1px solid var(--border-subtle)',
          }}
        >
          <div
            style={{
              padding: '6px',
              borderRadius: '8px',
              background: 'rgba(59, 130, 246, 0.15)',
              color: 'var(--accent-blue)',
              width: 'fit-content',
            }}
          >
            <MapPin size={18} />
          </div>
          <div>
            <div style={{ fontSize: '13px', fontWeight: 700, color: '#ffffff' }}>Paradas</div>
            <div style={{ fontSize: '10px', color: 'var(--text-secondary)' }}>Puntos acopio</div>
          </div>
        </button>

        <button
          onClick={() => onNavigateTab('mas')}
          className="glass-card"
          style={{
            padding: '12px',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
            textAlign: 'left',
            cursor: 'pointer',
            border: '1px solid var(--border-subtle)',
          }}
        >
          <div
            style={{
              padding: '6px',
              borderRadius: '8px',
              background: 'rgba(16, 185, 129, 0.15)',
              color: 'var(--status-success)',
              width: 'fit-content',
            }}
          >
            <RefreshCw size={18} />
          </div>
          <div>
            <div style={{ fontSize: '13px', fontWeight: 700, color: '#ffffff' }}>Estado API</div>
            <div style={{ fontSize: '10px', color: 'var(--text-secondary)' }}>
              {pendingIncidents.length === 0 ? 'Conexión' : `${pendingIncidents.length} pendientes`}
            </div>
          </div>
        </button>
        <button
          onClick={onReportIncident}
          disabled={shiftState !== 'ACTIVE'}
          className="glass-card"
          style={{
            padding: '12px',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
            textAlign: 'left',
            cursor: shiftState === 'ACTIVE' ? 'pointer' : 'not-allowed',
            border: '1px solid var(--border-subtle)',
            opacity: shiftState === 'ACTIVE' ? 1 : 0.55,
          }}
        >
          <div
            style={{
              padding: '6px',
              borderRadius: '8px',
              background: 'var(--status-warning-bg)',
              color: 'var(--status-warning)',
              width: 'fit-content',
            }}
          >
            <AlertTriangle size={18} />
          </div>
          <div>
            <div style={{ fontSize: '13px', fontWeight: 700, color: '#ffffff' }}>Incidencia</div>
            <div style={{ fontSize: '10px', color: 'var(--text-secondary)' }}>Registrar evento</div>
          </div>
        </button>
      </div>

      {(shiftState === 'ACTIVE' || shiftState === 'PAUSED') && (
        <section aria-label="Ruta de la jornada">
          {stops && stops.length > 0 ? (
            <button
              type="button"
              className="glass-card"
              onClick={() => onNavigateTab('ruta')}
              style={{ width: '100%', padding: 16, color: 'white', textAlign: 'left' }}
            >
              <strong>{stops[0].route}</strong>
              <p>
                {stops.length === 1 ? '1 parada programada' : stops.length + ' paradas programadas'}
              </p>
              <span style={{ color: 'var(--accent-cyan)' }}>Ver recorrido</span>
            </button>
          ) : stops ? (
            <EmptyState
              title="Jornada sin ruta programada"
              description="No hay paradas asociadas a esta jornada. Consulta la programación con la central."
            />
          ) : (
            <p role="status">
              {online
                ? 'Consultando paradas de la jornada…'
                : 'Sin conexión y sin ruta disponible en este equipo.'}
            </p>
          )}
        </section>
      )}
    </div>
  );
};
