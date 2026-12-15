import React, { useState } from 'react';
import { AlertTriangle, MapPin, Send, CheckCircle2, X } from 'lucide-react';
import type { GpsState, IncidentType, PendingIncident } from '../types';

interface IncidenciasScreenProps {
  gpsState: GpsState;
  pendingIncidents: PendingIncident[];
  onAddIncident: (incident: PendingIncident) => void;
  onClose?: () => void;
}

const INCIDENT_TYPES: { id: IncidentType; label: string; icon: string }[] = [
  { id: 'OBSTACLE', label: 'Obstáculo en Vía', icon: '🚧' },
  { id: 'VEHICLE_BREAKDOWN', label: 'Avería Mecánica', icon: '🔧' },
  { id: 'FULL_CONTAINER', label: 'Contenedor Desbordado', icon: '🗑️' },
  { id: 'BLOCKED_ROAD', label: 'Calle Cerrada / Bloqueada', icon: '⛔' },
  { id: 'WEATHER_ISSUE', label: 'Evento Climático / Inundación', icon: '🌧️' },
  { id: 'OTHER', label: 'Otro Incidente', icon: '⚠️' },
];

export const IncidenciasScreen: React.FC<IncidenciasScreenProps> = ({
  gpsState,
  pendingIncidents,
  onAddIncident,
  onClose,
}) => {
  const [selectedType, setSelectedType] = useState<IncidentType>('OBSTACLE');
  const [description, setDescription] = useState<string>('');
  const [isSaved, setIsSaved] = useState<boolean>(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(null);

    const newIncident: PendingIncident = {
      id: crypto.randomUUID(),
      type: selectedType,
      description:
        description.trim() || INCIDENT_TYPES.find((t) => t.id === selectedType)?.label || 'Incidencia',
      timestamp: Date.now(),
      location: gpsState.location,
      syncStatus: 'PENDING_SYNC',
      retryCount: 0,
    };

    try {
      await onAddIncident(newIncident);
      setDescription('');
      setIsSaved(true);

      setTimeout(() => setIsSaved(false), 3000);
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : 'No se pudo guardar la incidencia.');
    }
  };

  const formatTimestamp = (ts: number) => {
    const d = new Date(ts);
    return `${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} (${d.toLocaleDateString()})`;
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', paddingBottom: '24px' }}>
      {/* Header */}
      <div
        className="glass-panel"
        style={{
          padding: '16px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <div
            style={{
              padding: '8px',
              borderRadius: '10px',
              background: 'var(--status-warning-bg)',
              color: 'var(--status-warning)',
              display: 'flex',
            }}
          >
            <AlertTriangle size={20} />
          </div>
          <div>
            <h2 style={{ fontSize: '17px', fontWeight: 700, color: '#ffffff' }}>
              Reporte de Incidencias
            </h2>
            <p style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
              Registro de Eventos de Campo
            </p>
          </div>
        </div>

        {onClose && (
          <button
            onClick={onClose}
            className="btn-secondary"
            style={{ width: '36px', height: '36px', padding: 0 }}
          >
            <X size={18} />
          </button>
        )}
      </div>

      {/* Success Notification Banner */}
      {isSaved && (
        <div
          style={{
            padding: '12px 16px',
            borderRadius: '12px',
            background: 'var(--status-success-bg)',
            border: '1px solid rgba(16, 185, 129, 0.4)',
            color: 'var(--status-success)',
            display: 'flex',
            alignItems: 'center',
            gap: '10px',
            fontSize: '13px',
            fontWeight: 700,
          }}
        >
          <CheckCircle2 size={18} />
          <span>Incidencia guardada en cola offline exitosamente.</span>
        </div>
      )}
      {saveError && (
        <p className="login-error" role="alert">
          {saveError}
        </p>
      )}

      {/* New Incident Form */}
      <form
        onSubmit={handleSubmit}
        className="glass-panel"
        style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '14px' }}
      >
        <h3 style={{ fontSize: '14px', fontWeight: 700, color: 'var(--accent-cyan)' }}>
          Nuevo Evento / Novedad
        </h3>

        {/* Type Selection Grid */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          <label style={{ fontSize: '12px', color: 'var(--text-secondary)', fontWeight: 600 }}>
            Tipo de Incidencia
          </label>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px' }}>
            {INCIDENT_TYPES.map((type) => {
              const isSelected = selectedType === type.id;
              return (
                <button
                  type="button"
                  key={type.id}
                  onClick={() => setSelectedType(type.id)}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px',
                    padding: '10px 12px',
                    borderRadius: '10px',
                    background: isSelected ? 'var(--accent-cyan-glow)' : 'rgba(255, 255, 255, 0.04)',
                    border: `1px solid ${isSelected ? 'var(--accent-cyan)' : 'var(--border-subtle)'}`,
                    color: isSelected ? '#ffffff' : 'var(--text-secondary)',
                    fontWeight: isSelected ? 700 : 500,
                    fontSize: '12px',
                    textAlign: 'left',
                    cursor: 'pointer',
                  }}
                >
                  <span style={{ fontSize: '16px' }}>{type.icon}</span>
                  <span>{type.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* GPS Capture Indicator */}
        <div
          style={{
            padding: '10px 12px',
            borderRadius: '10px',
            background: 'rgba(7, 12, 24, 0.6)',
            border: '1px solid var(--border-subtle)',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            fontSize: '12px',
          }}
        >
          <MapPin size={16} className={gpsState.location ? 'text-emerald-400' : 'text-amber-400'} />
          <div style={{ overflow: 'hidden' }}>
            <span style={{ color: 'var(--text-muted)' }}>GPS de Captura: </span>
            <span
              style={{
                fontWeight: 700,
                fontFamily: 'var(--font-mono)',
                color: gpsState.location ? 'var(--text-primary)' : 'var(--status-warning)',
              }}
            >
              {gpsState.location
                ? `${gpsState.location.latitude.toFixed(5)}, ${gpsState.location.longitude.toFixed(5)} (±${gpsState.location.accuracy}m)`
                : 'Esperando señal GPS...'}
            </span>
          </div>
        </div>

        {/* Description Textarea */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          <label style={{ fontSize: '12px', color: 'var(--text-secondary)', fontWeight: 600 }}>
            Detalle / Observaciones
          </label>
          <textarea
            maxLength={2000}
            rows={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Escriba información relevante sobre la incidencia..."
            style={{
              padding: '10px 12px',
              borderRadius: '10px',
              background: 'rgba(7, 12, 24, 0.8)',
              border: '1px solid var(--border-subtle)',
              color: 'var(--text-primary)',
              fontFamily: 'var(--font-sans)',
              fontSize: '13px',
              resize: 'none',
              outline: 'none',
            }}
          />
        </div>

        <button type="submit" className="btn-primary" style={{ marginTop: '4px' }}>
          <Send size={16} />
          <span>REGISTRAR INCIDENCIA</span>
        </button>
      </form>

      {/* Pending Incidents Queue List */}
      <div
        className="glass-panel"
        style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '12px' }}
      >
        <h3 style={{ fontSize: '14px', fontWeight: 700, color: '#ffffff' }}>
          Cola Offline ({pendingIncidents.length})
        </h3>

        {pendingIncidents.length === 0 ? (
          <p style={{ fontSize: '12px', color: 'var(--text-muted)', fontStyle: 'italic' }}>
            No hay incidencias pendientes de sincronizar.
          </p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {pendingIncidents.map((inc) => (
              <div
                key={inc.id}
                className="glass-card"
                style={{
                  padding: '12px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '10px',
                }}
              >
                <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '2px' }}>
                  <div style={{ fontSize: '13px', fontWeight: 700, color: '#ffffff' }}>
                    {INCIDENT_TYPES.find((t) => t.id === inc.type)?.label || inc.type}
                  </div>
                  <div style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
                    {inc.description}
                  </div>
                  <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>
                    {formatTimestamp(inc.timestamp)}{' '}
                    {inc.location
                      ? `• GPS (${inc.location.latitude.toFixed(4)}, ${inc.location.longitude.toFixed(4)})`
                      : ''}
                  </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span
                    style={{
                      fontSize: '10px',
                      fontWeight: 700,
                      padding: '2px 6px',
                      borderRadius: '4px',
                      background: 'var(--status-warning-bg)',
                      color: 'var(--status-warning)',
                    }}
                  >
                    PENDIENTE
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
