import React from 'react';
import { Wifi, WifiOff, Radio, ShieldCheck, ShieldAlert } from 'lucide-react';
import type { GpsState, NetworkStatusState } from '../types';

interface HeaderProps {
  networkState: NetworkStatusState;
  gpsState: GpsState;
}

export const Header: React.FC<HeaderProps> = ({ networkState, gpsState }) => {
  const isOnline = networkState.connected;

  const getGpsBadge = () => {
    switch (gpsState.status) {
      case 'ACTIVE':
        return {
          label: gpsState.location?.accuracy
            ? `GPS ±${Math.ceil(gpsState.location.accuracy)}m`
            : 'GPS Activo',
          color: 'var(--status-success)',
          bgColor: 'var(--status-success-bg)',
          icon: <ShieldCheck size={14} className="text-emerald-400" />,
        };
      case 'SEARCHING':
        return {
          label: 'Buscando GPS...',
          color: 'var(--status-warning)',
          bgColor: 'var(--status-warning-bg)',
          icon: <Radio size={14} className="spin text-amber-400" />,
        };
      case 'PERMISSION_DENIED':
        return {
          label: 'GPS Sin Permiso',
          color: 'var(--status-error)',
          bgColor: 'var(--status-error-bg)',
          icon: <ShieldAlert size={14} className="text-red-400" />,
        };
      default:
        return {
          label: 'GPS Inactivo',
          color: 'var(--text-muted)',
          bgColor: 'rgba(255,255,255,0.05)',
          icon: <Radio size={14} />,
        };
    }
  };

  const gpsBadge = getGpsBadge();

  return (
    <header
      style={{
        paddingTop: 'calc(var(--sat) + 12px)',
        paddingBottom: '12px',
        paddingLeft: '16px',
        paddingRight: '16px',
        background: 'linear-gradient(180deg, rgba(7, 12, 24, 0.98) 0%, rgba(15, 24, 46, 0.90) 100%)',
        borderBottom: '1px solid var(--border-subtle)',
        position: 'sticky',
        top: 0,
        zIndex: 50,
        backdropFilter: 'blur(12px)',
        WebkitBackdropFilter: 'blur(12px)',
      }}
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 8,
        }}
      >
        {/* Brand */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <img src="/cruza-logo.svg" width="36" height="36" alt="" />
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span
                style={{ fontWeight: 800, fontSize: '17px', letterSpacing: '0.5px', color: '#ffffff' }}
              >
                CRUZA
              </span>
              <span
                style={{
                  fontSize: '10px',
                  fontWeight: 700,
                  padding: '2px 6px',
                  borderRadius: '4px',
                  background: 'var(--accent-cyan-glow)',
                  color: 'var(--accent-cyan)',
                  border: '1px solid rgba(0, 240, 255, 0.3)',
                  textTransform: 'uppercase',
                }}
              >
                CONDUCTOR
              </span>
            </div>
            <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>Operación de campo</div>
          </div>
        </div>

        {/* Status Badges */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {/* Network Status */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '5px',
              padding: '6px 10px',
              borderRadius: '20px',
              background: isOnline ? 'var(--status-success-bg)' : 'var(--status-error-bg)',
              color: isOnline ? 'var(--status-success)' : 'var(--status-error)',
              fontSize: '11px',
              fontWeight: 700,
              border: `1px solid ${isOnline ? 'rgba(16, 185, 129, 0.3)' : 'rgba(239, 68, 68, 0.3)'}`,
            }}
          >
            {isOnline ? <Wifi size={13} /> : <WifiOff size={13} />}
            <span>{isOnline ? 'En línea' : 'Sin red'}</span>
          </div>

          {/* GPS Status */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '5px',
              padding: '6px 10px',
              borderRadius: '20px',
              background: gpsBadge.bgColor,
              color: gpsBadge.color,
              fontSize: '11px',
              fontWeight: 700,
              border: `1px solid ${gpsBadge.color}40`,
            }}
          >
            {gpsBadge.icon}
            <span>{gpsBadge.label}</span>
          </div>
        </div>
      </div>
    </header>
  );
};
