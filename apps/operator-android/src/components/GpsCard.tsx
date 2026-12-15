import React from 'react';
import { RefreshCw, AlertCircle, ShieldAlert, Navigation } from 'lucide-react';
import type { GpsState } from '../types';

interface GpsCardProps {
  gpsState: GpsState;
  enabled: boolean;
  onRefresh: () => void;
  onRequestPermission: () => void;
}

export const GpsCard: React.FC<GpsCardProps> = ({
  gpsState,
  enabled,
  onRefresh,
  onRequestPermission,
}) => {
  const formatTimestamp = (ts: number | null) => {
    if (!ts) return 'No registrado';
    const date = new Date(ts);
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  };

  const { status, location, errorMessage, lastUpdated } = gpsState;

  return (
    <div
      className="glass-panel"
      style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '14px' }}
    >
      {/* Title & Refresh Button */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <div
            style={{
              padding: '6px',
              borderRadius: '8px',
              background: 'var(--accent-cyan-glow)',
              color: 'var(--accent-cyan)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Navigation size={18} />
          </div>
          <div>
            <h3 style={{ fontSize: '15px', fontWeight: 700, color: '#ffffff' }}>Ubicación GPS</h3>
            <p style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
              Última lectura del dispositivo
            </p>
          </div>
        </div>

        <button
          onClick={onRefresh}
          disabled={!enabled || status === 'SEARCHING'}
          className="btn-secondary"
          style={{ width: 'auto', minHeight: '36px', padding: '6px 12px', fontSize: '12px' }}
        >
          <RefreshCw size={13} className={status === 'SEARCHING' ? 'spin' : ''} />
          <span>{enabled ? 'Actualizar' : 'GPS al iniciar'}</span>
        </button>
      </div>

      {!enabled && (
        <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: 12, lineHeight: 1.5 }}>
          El dispositivo no recopila ubicación fuera de una jornada activa.
        </p>
      )}

      {/* Permission Denied State */}
      {status === 'PERMISSION_DENIED' && (
        <div
          style={{
            padding: '12px',
            borderRadius: '12px',
            background: 'var(--status-error-bg)',
            border: '1px solid rgba(239, 68, 68, 0.3)',
            display: 'flex',
            flexDirection: 'column',
            gap: '10px',
          }}
        >
          <div
            style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--status-error)' }}
          >
            <ShieldAlert size={18} />
            <span style={{ fontWeight: 700, fontSize: '13px' }}>Permisos GPS requeridos</span>
          </div>
          <p style={{ fontSize: '12px', color: 'var(--text-secondary)', lineHeight: '1.4' }}>
            {errorMessage ||
              'Se requiere acceso a la ubicación de alta precisión para operar la unidad.'}
          </p>
          <button
            onClick={onRequestPermission}
            disabled={!enabled}
            className="btn-primary"
            style={{ minHeight: '42px', fontSize: '13px' }}
          >
            Solicitar Permiso de Ubicación
          </button>
        </div>
      )}

      {/* Error or Disabled State */}
      {(status === 'ERROR' || status === 'DISABLED') && (
        <div
          style={{
            padding: '12px',
            borderRadius: '12px',
            background: 'var(--status-warning-bg)',
            border: '1px solid rgba(245, 158, 11, 0.3)',
            display: 'flex',
            flexDirection: 'column',
            gap: '8px',
          }}
        >
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              color: 'var(--status-warning)',
            }}
          >
            <AlertCircle size={18} />
            <span style={{ fontWeight: 700, fontSize: '13px' }}>
              {status === 'DISABLED' ? 'Ubicación desactivada en dispositivo' : 'Error en lectura GPS'}
            </span>
          </div>
          <p style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
            {errorMessage ||
              'Asegúrese de activar la ubicación GPS de alta precisión en su dispositivo Android.'}
          </p>
        </div>
      )}

      {/* Location Data Grid */}
      {location && (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            gap: '10px',
          }}
        >
          <div className="glass-card" style={{ padding: '10px 12px' }}>
            <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginBottom: '2px' }}>
              Latitud
            </div>
            <div
              style={{
                fontSize: '15px',
                fontWeight: 700,
                fontFamily: 'var(--font-mono)',
                color: 'var(--accent-cyan)',
              }}
            >
              {location.latitude.toFixed(6)}°
            </div>
          </div>

          <div className="glass-card" style={{ padding: '10px 12px' }}>
            <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginBottom: '2px' }}>
              Longitud
            </div>
            <div
              style={{
                fontSize: '15px',
                fontWeight: 700,
                fontFamily: 'var(--font-mono)',
                color: 'var(--accent-cyan)',
              }}
            >
              {location.longitude.toFixed(6)}°
            </div>
          </div>

          <div className="glass-card" style={{ padding: '10px 12px' }}>
            <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginBottom: '2px' }}>
              Precisión
            </div>
            <div
              style={{
                fontSize: '14px',
                fontWeight: 700,
                color: location.accuracy <= 1000 ? 'var(--status-success)' : 'var(--status-warning)',
              }}
            >
              ± {location.accuracy} m
            </div>
          </div>

          <div className="glass-card" style={{ padding: '10px 12px' }}>
            <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginBottom: '2px' }}>
              Última Lectura
            </div>
            <div style={{ fontSize: '13px', fontWeight: 600, color: 'var(--text-primary)' }}>
              {formatTimestamp(lastUpdated || location.timestamp)}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
