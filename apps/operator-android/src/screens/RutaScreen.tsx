import React, { useEffect, useState } from 'react';
import { Navigation, ShieldCheck } from 'lucide-react';
import { apiClient } from '../api/client';
import { secureStore } from '../services/secureStore';
import { storageService } from '../services/storage';
import type { DriverShift, Stop, GpsState, Vehicle } from '../types';
import { EmptyState } from '../components/EmptyState';

interface RutaScreenProps {
  shiftId?: string;
  driverId: string;
  pending: number;
  online: boolean;
  enabled: boolean;
  confirm: (sector: string, stop: string) => Promise<void>;
  vehicle: Vehicle | null;
  gpsState: GpsState;
}

export const RutaScreen: React.FC<RutaScreenProps> = ({
  vehicle,
  gpsState,
  shiftId,
  driverId,
  pending,
  online,
  enabled,
  confirm,
}) => {
  const [stops, setStops] = useState<Stop[]>([]);
  const [history, setHistory] = useState<DriverShift[]>([]);
  const [queued, setQueued] = useState<string[]>([]);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let live = true;
    const key = 'stops:' + driverId + ':' + shiftId;
    async function load() {
      const queue = await storageService.getPendingEvents(driverId);
      const cache = await secureStore.get<Stop[]>(key);
      if (!live) return;
      setQueued(
        queue
          .filter((item) => item.shiftId === shiftId)
          .flatMap(({ event }) =>
            event.event_type === 'SECTOR_CONFIRMED' && event.stop_id ? [event.stop_id] : [],
          ),
      );
      setStops(cache ?? []);
      if (!online) {
        setMessage(
          cache
            ? 'Sin conexión. Mostrando la última ruta guardada.'
            : 'Sin conexión y sin ruta guardada. Reconecta para descargarla.',
        );
        return;
      }
      const [recent, items] = await Promise.all([
        apiClient.getHistory(),
        shiftId ? apiClient.getStops(shiftId) : Promise.resolve([]),
      ]);
      if (!live) return;
      setStops(items);
      setHistory(recent);
      setMessage('');
      if (shiftId) await secureStore.set(key, items);
    }
    void load().catch((error: Error) => {
      if (live) setMessage(error.message);
    });
    return () => {
      live = false;
    };
  }, [driverId, shiftId, pending, online]);
  async function record(stop: Stop) {
    setBusy(true);
    try {
      await confirm(stop.sector_id, stop.id);
      setQueued((prev) => [...prev, stop.id]);
    } catch (error) {
      setMessage((error as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', paddingBottom: '24px' }}>
      {/* Route Header Card */}
      <div
        className="glass-panel"
        style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '12px' }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div
              style={{
                padding: '8px',
                borderRadius: '10px',
                background: 'var(--accent-cyan-glow)',
                color: 'var(--accent-cyan)',
                display: 'flex',
              }}
            >
              <Navigation size={20} />
            </div>
            <div>
              <h2 style={{ fontSize: '17px', fontWeight: 700, color: '#ffffff' }}>Ruta de Operación</h2>
              <p style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
                Paradas en orden de visita
              </p>
            </div>
          </div>
        </div>

        {/* Selected Vehicle Spec Banner */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '10px 14px',
            borderRadius: '10px',
            background: 'rgba(7, 12, 24, 0.6)',
            border: '1px solid var(--border-subtle)',
            fontSize: '12px',
          }}
        >
          <span style={{ color: 'var(--text-muted)' }}>Unidad Asignada:</span>
          <span
            style={{ fontWeight: 700, color: vehicle ? 'var(--accent-cyan)' : 'var(--status-warning)' }}
          >
            {vehicle ? `${vehicle.code} · ${vehicle.vehicle_type}` : 'Ningún vehículo asignado'}
          </span>
        </div>
      </div>

      {/* GPS Current Position Pin */}
      {gpsState.location && (
        <div
          className="glass-card"
          style={{ padding: '12px 14px', display: 'flex', alignItems: 'center', gap: '10px' }}
        >
          <ShieldCheck size={18} className="text-emerald-400" />
          <div style={{ fontSize: '12px', flex: 1 }}>
            <div style={{ fontWeight: 700, color: '#ffffff' }}>Posición Actual Confirmada</div>
            <div
              style={{
                color: 'var(--text-secondary)',
                fontFamily: 'var(--font-mono)',
                fontSize: '11px',
              }}
            >
              {gpsState.location.latitude.toFixed(6)}, {gpsState.location.longitude.toFixed(6)} (±
              {gpsState.location.accuracy}m)
            </div>
          </div>
        </div>
      )}

      {message && <p role="status">{message}</p>}
      {stops.length === 0 ? (
        <EmptyState
          title="Sin paradas asignadas"
          description="Inicia tu jornada durante el horario de la ruta programada."
        />
      ) : (
        <h3>{stops[0].route}</h3>
      )}
      {stops.map((stop) => (
        <article key={stop.id} className="glass-panel" style={{ padding: 16 }}>
          <strong>
            {stop.sequence}. {stop.sector} · {stop.node_type}
          </strong>
          <p>
            {stop.latitude.toFixed(5)}, {stop.longitude.toFixed(5)}
          </p>
          <button
            className="btn-primary"
            disabled={busy || !enabled || stop.completed || queued.includes(stop.id)}
            onClick={() => void record(stop)}
          >
            {stop.completed
              ? 'Atendida'
              : queued.includes(stop.id)
                ? 'Pendiente de envío'
                : 'Confirmar parada'}
          </button>
        </article>
      ))}
      <h3>Mis jornadas</h3>
      {history.map((row) => (
        <p key={row.id}>
          {new Date(row.started_at).toLocaleString('es-PE')} ·{' '}
          {{ ACTIVE: 'En curso', PAUSED: 'Pausada', FINISHED: 'Finalizada' }[row.status]}
        </p>
      ))}
    </div>
  );
};
