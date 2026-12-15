import React from 'react';
import { AlertTriangle, Navigation, MapPin, RefreshCw } from 'lucide-react';
import type { DriverProfile, GpsState, ShiftState, TabType, Vehicle, PendingIncident } from '../types';
import { ShiftCard } from '../components/ShiftCard';
import { GpsCard } from '../components/GpsCard';
import { EmptyState } from '../components/EmptyState';

interface JornadaScreenProps {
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

      {/* 4. Active Route & Assignment State */}
      <div style={{ marginTop: '4px' }}>
        <h3 style={{ fontSize: '15px', fontWeight: 700, color: '#ffffff', marginBottom: '8px' }}>
          Asignación de Ruta y Recolección
        </h3>
        <EmptyState
          title="Sin Ruta ni Paradas Asignadas"
          description="No existe una hoja de ruta ni secuencia de paradas asignadas por la central. El sistema mostrará la información tan pronto como se publique en el servidor."
          actionLabel="Verificar Diagnóstico API"
          onAction={() => onNavigateTab('mas')}
        />
      </div>
    </div>
  );
};
