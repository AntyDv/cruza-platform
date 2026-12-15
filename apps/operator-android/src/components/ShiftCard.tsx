import React, { useState, useEffect } from 'react';
import { Play, Pause, Square, UserX, Truck, Clock, Calendar, ShieldAlert } from 'lucide-react';
import type { DriverProfile, ShiftState, Vehicle } from '../types';

interface ShiftCardProps {
  shiftState: ShiftState;
  startTime: number | null;
  driver: DriverProfile;
  vehicle: Vehicle | null;
  onStartShift: () => void;
  onPauseShift: () => void;
  onResumeShift: () => void;
  onFinishShift: () => void;
}

export const ShiftCard: React.FC<ShiftCardProps> = ({
  shiftState,
  startTime,
  driver,
  vehicle,
  onStartShift,
  onPauseShift,
  onResumeShift,
  onFinishShift,
}) => {
  // Use state initializer function to avoid calling Date.now() synchronously during render
  const [elapsedSeconds, setElapsedSeconds] = useState<number>(() => {
    if (startTime && (shiftState === 'ACTIVE' || shiftState === 'PAUSED')) {
      return Math.max(0, Math.floor((Date.now() - startTime) / 1000));
    }
    return 0;
  });

  useEffect(() => {
    if ((shiftState !== 'ACTIVE' && shiftState !== 'PAUSED') || !startTime) {
      return;
    }

    if (shiftState === 'PAUSED') return;

    const interval = setInterval(() => {
      setElapsedSeconds(Math.max(0, Math.floor((Date.now() - startTime) / 1000)));
    }, 1000);

    return () => clearInterval(interval);
  }, [shiftState, startTime]);

  const formatElapsed = (totalSec: number) => {
    const hrs = Math.floor(totalSec / 3600);
    const mins = Math.floor((totalSec % 3600) / 60);
    const secs = totalSec % 60;
    return `${hrs.toString().padStart(2, '0')}:${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  const formatStartTime = (ts: number | null) => {
    if (!ts) return 'No iniciada';
    return new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: true });
  };

  const getShiftBadge = () => {
    switch (shiftState) {
      case 'ACTIVE':
        return {
          label: 'JORNADA ACTIVA',
          color: 'var(--status-success)',
          bg: 'var(--status-success-bg)',
        };
      case 'PAUSED':
        return { label: 'EN PAUSA', color: 'var(--status-warning)', bg: 'var(--status-warning-bg)' };
      case 'FINISHED':
        return {
          label: 'JORNADA FINALIZADA',
          color: 'var(--text-muted)',
          bg: 'rgba(255,255,255,0.08)',
        };
      default:
        return {
          label: 'FUERA DE SERVICIO',
          color: 'var(--text-secondary)',
          bg: 'rgba(255,255,255,0.06)',
        };
    }
  };

  const badge = getShiftBadge();

  return (
    <div
      className="glass-panel"
      style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '14px' }}
    >
      {/* Header & Status */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <div
            style={{
              padding: '8px',
              borderRadius: '10px',
              background: 'linear-gradient(135deg, rgba(0,240,255,0.2) 0%, rgba(59,130,246,0.2) 100%)',
              color: 'var(--accent-cyan)',
              display: 'flex',
            }}
          >
            <Clock size={20} />
          </div>
          <div>
            <h3 style={{ fontSize: '15px', fontWeight: 700, color: '#ffffff' }}>Estado de Jornada</h3>
            <span style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>
              Control de Turno de Operación
            </span>
          </div>
        </div>

        <div
          style={{
            padding: '4px 10px',
            borderRadius: '12px',
            background: badge.bg,
            color: badge.color,
            fontSize: '11px',
            fontWeight: 800,
            letterSpacing: '0.5px',
            border: `1px solid ${badge.color}40`,
          }}
        >
          {badge.label}
        </div>
      </div>

      {/* Driver Authentication Warning Notice */}
      {!driver.isAuthenticated && (
        <div
          style={{
            padding: '10px 12px',
            borderRadius: '10px',
            background: 'rgba(245, 158, 11, 0.12)',
            border: '1px solid rgba(245, 158, 11, 0.3)',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            fontSize: '12px',
            color: 'var(--status-warning)',
          }}
        >
          <UserX size={16} />
          <div>
            <span style={{ fontWeight: 700 }}>Conductor No Identificado: </span>
            <span style={{ opacity: 0.9 }}>
              Inicia sesión para consultar la jornada y la unidad asignada.
            </span>
          </div>
        </div>
      )}

      {/* Time Stats Banner when Shift Active or Paused */}
      {startTime && (shiftState === 'ACTIVE' || shiftState === 'PAUSED') && (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            gap: '8px',
            padding: '10px 12px',
            borderRadius: '12px',
            background: 'rgba(0, 240, 255, 0.06)',
            border: '1px solid rgba(0, 240, 255, 0.2)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <Calendar size={14} className="text-cyan-400" />
            <div>
              <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>Hora de Inicio</div>
              <div style={{ fontSize: '13px', fontWeight: 700, color: '#ffffff' }}>
                {formatStartTime(startTime)}
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            <Clock size={14} className="text-cyan-400" />
            <div>
              <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>Duración</div>
              <div
                style={{
                  fontSize: '13px',
                  fontWeight: 700,
                  fontFamily: 'var(--font-mono)',
                  color: 'var(--accent-cyan)',
                }}
              >
                {formatElapsed(elapsedSeconds)}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Driver & Vehicle Details */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: '10px',
          padding: '12px',
          borderRadius: '12px',
          background: 'rgba(7, 12, 24, 0.6)',
          border: '1px solid var(--border-subtle)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <ShieldAlert size={16} className="text-amber-400" />
          <div style={{ overflow: 'hidden' }}>
            <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>Conductor</div>
            <div
              style={{
                fontSize: '12px',
                fontWeight: 700,
                color: 'var(--text-secondary)',
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
              }}
            >
              {driver.name || 'Sin Identificar'}
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', overflow: 'hidden' }}>
          <Truck size={16} className="text-blue-400" />
          <div style={{ overflow: 'hidden' }}>
            <div style={{ fontSize: '10px', color: 'var(--text-muted)' }}>Vehículo Asignado</div>
            <div
              style={{
                fontSize: '12px',
                fontWeight: 700,
                color: vehicle ? 'var(--accent-cyan)' : 'var(--status-warning)',
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
              }}
            >
              {vehicle ? vehicle.code : 'Sin vehículo asignado'}
            </div>
          </div>
        </div>
      </div>

      {/* Server Disclaimer Notice */}
      <div
        style={{
          fontSize: '11px',
          color: 'var(--text-muted)',
          fontStyle: 'italic',
          textAlign: 'center',
        }}
      >
        La jornada se autoriza en el servidor. Con la jornada activa, Android también puede registrar
        ubicaciones en segundo plano. Ponla en pausa para detener el GPS.
      </div>

      {/* Shift Control Action Buttons */}
      <div style={{ display: 'flex', gap: '10px' }}>
        {shiftState === 'OFF_DUTY' || shiftState === 'FINISHED' ? (
          <button
            onClick={onStartShift}
            className="btn-primary"
            disabled={!driver.isAuthenticated || !vehicle}
          >
            <Play size={18} fill="#040914" />
            <span>INICIAR JORNADA</span>
          </button>
        ) : shiftState === 'ACTIVE' ? (
          <>
            <button onClick={onPauseShift} className="btn-secondary btn-warning" style={{ flex: 1 }}>
              <Pause size={16} />
              <span>Pausar</span>
            </button>
            <button onClick={onFinishShift} className="btn-secondary btn-danger" style={{ flex: 1 }}>
              <Square size={16} />
              <span>Finalizar</span>
            </button>
          </>
        ) : (
          <>
            <button onClick={onResumeShift} className="btn-primary" style={{ flex: 1 }}>
              <Play size={16} />
              <span>Reanudar</span>
            </button>
            <button onClick={onFinishShift} className="btn-secondary btn-danger" style={{ flex: 1 }}>
              <Square size={16} />
              <span>Finalizar</span>
            </button>
          </>
        )}
      </div>
    </div>
  );
};
