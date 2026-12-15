import React, { useState, useEffect, useCallback } from 'react';
import {
  Server,
  Database,
  RefreshCw,
  CheckCircle2,
  XCircle,
  WifiOff,
  LogOut,
  ShieldAlert,
} from 'lucide-react';
import { apiClient } from '../api/client';
import { ENV } from '../config/env';
import type { DriverProfile, HealthResponse, NetworkStatusState } from '../types';

interface MasScreenProps {
  networkState: NetworkStatusState;
  driver: DriverProfile;
  pendingEventCount: number;
  onLogout: () => void;
}

export const MasScreen: React.FC<MasScreenProps> = ({
  networkState,
  driver,
  pendingEventCount,
  onLogout,
}) => {
  // Health check state
  const [healthLoading, setHealthLoading] = useState<boolean>(false);
  const [healthResult, setHealthResult] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  const testServerConnectivity = useCallback(async () => {
    setHealthLoading(true);
    setHealthError(null);
    setHealthResult(null);

    try {
      const res = await apiClient.checkReadiness();
      setHealthResult(res);
    } catch (err: unknown) {
      setHealthError(err instanceof Error ? err.message : 'No se pudo contactar el servidor.');
    } finally {
      setHealthLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!networkState.connected) return;

    // Use asynchronous timer wrapper to avoid sync setState in effect warning
    const timer = setTimeout(() => {
      testServerConnectivity();
    }, 0);

    return () => clearTimeout(timer);
  }, [networkState.connected, testServerConnectivity]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', paddingBottom: '32px' }}>
      {/* Authenticated driver and assigned vehicle */}
      <div
        className="glass-panel"
        style={{ padding: '16px', display: 'flex', alignItems: 'center', gap: '12px' }}
      >
        <div
          style={{
            width: '44px',
            height: '44px',
            borderRadius: '50%',
            background: driver.isAuthenticated
              ? 'linear-gradient(135deg, #00f0ff 0%, #3b82f6 100%)'
              : 'rgba(255, 255, 255, 0.1)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: driver.isAuthenticated ? '#040914' : 'var(--text-muted)',
            fontWeight: 800,
            fontSize: '18px',
          }}
        >
          {driver.name ? driver.name.charAt(0) : '?'}
        </div>
        <div>
          <h2 style={{ fontSize: '16px', fontWeight: 700, color: '#ffffff' }}>
            {driver.name || 'Conductor no identificado'}
          </h2>
          <div
            style={{
              fontSize: '12px',
              color: 'var(--text-secondary)',
              display: 'flex',
              alignItems: 'center',
              gap: '4px',
            }}
          >
            <ShieldAlert size={13} className="text-amber-400" />
            <span>{driver.isAuthenticated ? 'Sesión autenticada' : 'Sin sesión'}</span>
          </div>
        </div>
      </div>

      <div
        className="glass-panel"
        style={{
          padding: '16px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
        }}
      >
        <div>
          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
            Vehículo asignado por la central
          </div>
          <strong
            style={{
              display: 'block',
              marginTop: 5,
              color: driver.assignedVehicle ? 'var(--accent-cyan)' : 'var(--status-warning)',
            }}
          >
            {driver.assignedVehicle
              ? `${driver.assignedVehicle.code} · ${driver.assignedVehicle.vehicle_type}`
              : 'Sin asignación activa'}
          </strong>
        </div>
        <button
          onClick={onLogout}
          className="btn-secondary"
          style={{ width: 'auto', minHeight: 40, padding: '0 12px' }}
          disabled={!networkState.connected}
          title={!networkState.connected ? 'Conéctate para revocar la sesión' : 'Cerrar sesión'}
        >
          <LogOut size={15} />
          <span>Cerrar sesión</span>
        </button>
      </div>

      {/* Backend API Connectivity */}
      <div
        className="glass-panel"
        style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '12px' }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Server size={18} className="text-cyan-400" />
            <h3 style={{ fontSize: '15px', fontWeight: 700, color: '#ffffff' }}>
              Diagnóstico de Servidor
            </h3>
          </div>
          <button
            onClick={testServerConnectivity}
            disabled={healthLoading || !networkState.connected}
            className="btn-secondary"
            style={{ width: 'auto', minHeight: '34px', padding: '4px 10px', fontSize: '12px' }}
          >
            <RefreshCw size={13} className={healthLoading ? 'spin' : ''} />
            <span>{networkState.connected ? 'Probar' : 'Sin red'}</span>
          </button>
        </div>

        <p style={{ overflowWrap: 'anywhere' }}>{apiClient.getBaseUrl()}</p>
        {/* Health result */}
        {healthLoading && (
          <div
            style={{
              fontSize: '12px',
              color: 'var(--text-secondary)',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
            }}
          >
            <RefreshCw size={14} className="spin text-cyan-400" />
            <span>Verificando GET /api/v1/health/ready...</span>
          </div>
        )}

        {networkState.connected && healthResult && (
          <div
            style={{
              padding: '10px 12px',
              borderRadius: '10px',
              background: 'var(--status-success-bg)',
              border: '1px solid rgba(16, 185, 129, 0.3)',
              color: 'var(--status-success)',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              fontSize: '12px',
            }}
          >
            <CheckCircle2 size={16} />
            <div>
              <div style={{ fontWeight: 700 }}>Servidor En Línea ({healthResult.status})</div>
              {healthResult.postgis_version && (
                <div style={{ fontSize: '10px', opacity: 0.9 }}>
                  PostGIS: {healthResult.postgis_version}
                </div>
              )}
            </div>
          </div>
        )}

        {!healthLoading && !networkState.connected && (
          <div
            role="status"
            style={{
              padding: '10px 12px',
              borderRadius: '10px',
              background: 'var(--status-warning-bg)',
              border: '1px solid rgba(245, 158, 11, 0.3)',
              color: 'var(--status-warning)',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              fontSize: '12px',
            }}
          >
            <WifiOff size={16} />
            <div>
              <div style={{ fontWeight: 700 }}>Dispositivo sin conexión</div>
              <div style={{ fontSize: '11px', opacity: 0.9 }}>
                Los eventos permanecen cifrados hasta recuperar la red.
              </div>
            </div>
          </div>
        )}

        {networkState.connected && healthError && (
          <div
            style={{
              padding: '10px 12px',
              borderRadius: '10px',
              background: 'var(--status-error-bg)',
              border: '1px solid rgba(239, 68, 68, 0.3)',
              color: 'var(--status-error)',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              fontSize: '12px',
            }}
          >
            <XCircle size={16} />
            <div>
              <div style={{ fontWeight: 700 }}>Error al consultar FastAPI</div>
              <div style={{ fontSize: '11px', opacity: 0.9 }}>{healthError}</div>
            </div>
          </div>
        )}
      </div>

      {/* Offline Storage & Queue Management */}
      <div
        className="glass-panel"
        style={{ padding: '16px', display: 'flex', flexDirection: 'column', gap: '12px' }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Database size={18} className="text-amber-400" />
            <h3 style={{ fontSize: '15px', fontWeight: 700, color: '#ffffff' }}>
              Almacenamiento Offline
            </h3>
          </div>
        </div>

        <div style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>
          Eventos cifrados pendientes: <strong style={{ color: '#fff' }}>{pendingEventCount}</strong>
          <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 5 }}>
            Incluye posiciones, confirmaciones e incidencias; se sincronizan al recuperar conexión. No
            se descartan al cerrar sesión.
          </div>
        </div>
      </div>

      {/* System Information */}
      <div
        className="glass-panel"
        style={{
          padding: '16px',
          display: 'flex',
          flexDirection: 'column',
          gap: '8px',
          fontSize: '12px',
        }}
      >
        <div
          style={{
            color: 'var(--text-muted)',
            fontWeight: 700,
            textTransform: 'uppercase',
            letterSpacing: '0.5px',
          }}
        >
          Información del Sistema
        </div>
        <div
          style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-secondary)' }}
        >
          <span>Aplicación:</span>
          <span style={{ color: '#fff', fontWeight: 600 }}>{ENV.APP_NAME}</span>
        </div>
        <div
          style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-secondary)' }}
        >
          <span>Versión:</span>
          <span style={{ color: '#fff', fontWeight: 600 }}>{ENV.APP_VERSION}</span>
        </div>
        <div
          style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-secondary)' }}
        >
          <span>Framework Nativo:</span>
          <span style={{ color: '#fff', fontWeight: 600 }}>Capacitor 8.7.1</span>
        </div>
      </div>
    </div>
  );
};
