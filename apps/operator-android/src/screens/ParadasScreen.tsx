import React, { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, MapPin, RefreshCw } from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { apiClient } from '../api/client';
import { storageService } from '../services/storage';
import type { Sector, ShiftState } from '../types';

interface ParadasScreenProps {
  ubigeo: string;
  shiftState: ShiftState;
  networkConnected: boolean;
  onRefresh: () => void;
  onConfirmSector: (sectorId: string) => Promise<void>;
}

export const ParadasScreen: React.FC<ParadasScreenProps> = ({
  ubigeo,
  shiftState,
  networkConnected,
  onRefresh,
  onConfirmSector,
}) => {
  const [sectors, setSectors] = useState<Sector[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const loadSectors = useCallback(async () => {
    if (!ubigeo) {
      setError('El perfil no tiene un territorio asociado.');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const available = await apiClient.getSectors(ubigeo);
      setSectors(available);
      await storageService.setCachedSectors(ubigeo, available);
    } catch (requestError) {
      const cached = await storageService.getCachedSectors(ubigeo);
      if (cached.length > 0) {
        setSectors(cached);
        setError('Sin conexión: se muestran los sectores descargados anteriormente.');
      } else {
        setError(
          requestError instanceof Error ? requestError.message : 'No se pudieron cargar los sectores.',
        );
      }
    } finally {
      setLoading(false);
    }
  }, [ubigeo]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (networkConnected) {
        void loadSectors();
      } else {
        void storageService
          .getCachedSectors(ubigeo)
          .then((cached) => {
            setSectors(cached);
            setError(
              cached.length === 0 ? 'Sin conexión y sin sectores guardados en este dispositivo.' : null,
            );
          })
          .catch((readError: unknown) => {
            setError(
              readError instanceof Error
                ? readError.message
                : 'No se pudieron leer los sectores guardados.',
            );
          });
      }
    }, 0);

    return () => window.clearTimeout(timer);
  }, [loadSectors, networkConnected, ubigeo]);

  const confirmSector = async (sector: Sector) => {
    setConfirming(sector.id);
    setMessage(null);
    try {
      await onConfirmSector(sector.id);
      setMessage(`Confirmación de «${sector.name}» guardada para sincronización.`);
    } catch (confirmError) {
      setError(
        confirmError instanceof Error ? confirmError.message : 'No se pudo guardar la confirmación.',
      );
    } finally {
      setConfirming(null);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', paddingBottom: '24px' }}>
      {/* Header */}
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
                background: 'rgba(59, 130, 246, 0.2)',
                color: 'var(--accent-blue)',
                display: 'flex',
              }}
            >
              <MapPin size={20} />
            </div>
            <div>
              <h2 style={{ fontSize: '17px', fontWeight: 700, color: '#ffffff' }}>
                Sectores disponibles
              </h2>
              <p style={{ fontSize: '12px', color: 'var(--text-secondary)' }}>
                Territorio municipal · no implica ruta asignada
              </p>
            </div>
          </div>

          <button
            onClick={() => {
              onRefresh();
              void loadSectors();
            }}
            disabled={loading}
            className="btn-secondary"
            style={{ width: 'auto', minHeight: '36px', padding: '6px 12px', fontSize: '12px' }}
          >
            <RefreshCw size={13} className={loading ? 'spin' : ''} />
            <span>Actualizar</span>
          </button>
        </div>
      </div>

      {error && (
        <p className="login-error" role="status">
          {error}
        </p>
      )}
      {message && (
        <p
          className="glass-panel"
          role="status"
          style={{ padding: 12, margin: 0, color: 'var(--status-success)' }}
        >
          {message}
        </p>
      )}

      {sectors.length === 0 ? (
        <EmptyState
          title={loading ? 'Cargando sectores' : 'No hay sectores disponibles'}
          description="La API no tiene sectores para el territorio del conductor o aún no se han descargado."
          actionLabel="Actualizar"
          onAction={() => void loadSectors()}
        />
      ) : (
        sectors.map((sector) => (
          <div
            key={sector.id}
            className="glass-panel"
            style={{
              padding: 14,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 12,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
              <MapPin size={18} className="text-cyan-400" />
              <strong style={{ color: '#fff', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                {sector.name}
              </strong>
            </div>
            <button
              onClick={() => void confirmSector(sector)}
              disabled={shiftState !== 'ACTIVE' || confirming !== null}
              className="btn-primary"
              style={{ width: 'auto', minHeight: 40, padding: '0 12px', flexShrink: 0 }}
              title={
                shiftState !== 'ACTIVE'
                  ? 'Inicia una jornada antes de confirmar servicio'
                  : 'Registrar atención del sector'
              }
            >
              {confirming === sector.id ? (
                <RefreshCw size={14} className="spin" />
              ) : (
                <CheckCircle2 size={15} />
              )}
              <span>Atendido</span>
            </button>
          </div>
        ))
      )}
      {!networkConnected && sectors.length > 0 && (
        <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: 11 }}>
          Las confirmaciones se guardarán en este dispositivo y se enviarán al recuperar conexión.
        </p>
      )}
    </div>
  );
};
