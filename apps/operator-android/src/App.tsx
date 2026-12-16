import { useState, useEffect, useRef, useCallback } from 'react';
import { Header } from './components/Header';
import { BottomNav } from './components/BottomNav';
import { JornadaScreen } from './screens/JornadaScreen';
import { RutaScreen } from './screens/RutaScreen';
import { ParadasScreen } from './screens/ParadasScreen';
import { MasScreen } from './screens/MasScreen';
import { IncidenciasScreen } from './screens/IncidenciasScreen';
import { LoginScreen } from './screens/LoginScreen';
import { useGps } from './hooks/useGps';
import { useNetworkStatus } from './services/network';
import { storageService } from './services/storage';
import { apiClient, ApiError } from './api/client';
import { requestGpsPermissions } from './services/gps';
import type {
  DriverEvent,
  DriverProfile,
  DriverShift,
  PendingIncident,
  ShiftState,
  Stop,
  TabType,
  Vehicle,
} from './types';
import { backgroundTracking } from './services/background';
import { secureStore } from './services/secureStore';
import './App.css';

export function App() {
  const [activeTab, setActiveTab] = useState<TabType>('jornada');
  const [showIncidentsModal, setShowIncidentsModal] = useState<boolean>(false);
  const networkState = useNetworkStatus();
  const [shiftState, setShiftState] = useState<ShiftState>('OFF_DUTY');

  const [startTime, setStartTime] = useState<number | null>(null);
  const [driver, setDriver] = useState<DriverProfile>({
    isAuthenticated: false,
    id: null,
    name: null,
    licenseNumber: null,
    territoryUbigeo: '',
    assignedVehicle: null,
  });
  const [activeShift, setActiveShift] = useState<DriverShift | null>(null);
  const [pendingIncidents, setPendingIncidents] = useState<PendingIncident[]>([]);
  const [pendingEventCount, setPendingEventCount] = useState(0);
  const [authLoading, setAuthLoading] = useState(true);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [operationError, setOperationError] = useState<string | null>(null);
  const [loginRequired, setLoginRequired] = useState(false);
  const [closing, setClosing] = useState(false);
  const tracking =
    shiftState === 'ACTIVE' && !closing && !loginRequired && driver.isAuthenticated && !authLoading;
  const { gpsState, updateLocation, requestPermission } = useGps(tracking);
  const syncInProgress = useRef(false);
  const lastQueuedPositionAt = useRef(0);
  const selectedVehicle: Vehicle | null = driver.assignedVehicle;

  const refreshQueueState = useCallback(async (driverId?: string) => {
    const [incidents, events] = await Promise.all([
      storageService.getPendingIncidents(driverId),
      storageService.getPendingEvents(driverId),
    ]);
    setClosing(events.some((item) => item.event.event_type === 'SHIFT_FINISHED'));
    setPendingIncidents(incidents);
    setPendingEventCount(events.length);
  }, []);

  const refreshServerState = useCallback(async () => {
    if (loginRequired || !networkState.connected) return;
    try {
      const [profile, shift] = await Promise.all([
        apiClient.getDriverProfile(),
        apiClient.getActiveShift(),
      ]);
      await storageService.setDriverProfile(profile);
      await storageService.setShift(shift);
      setDriver(profile);
      setActiveShift(shift);
      setShiftState(shift?.status ?? 'OFF_DUTY');
      setStartTime(shift ? new Date(shift.started_at).getTime() : null);
      setLoginRequired(false);
      await refreshQueueState(profile.id ?? undefined);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await apiClient.clearToken();
        setDriver({
          isAuthenticated: false,
          id: null,
          name: null,
          licenseNumber: null,
          territoryUbigeo: '',
          assignedVehicle: null,
        });
        setLoginRequired(true);
      } else {
        setOperationError(error instanceof Error ? error.message : 'No se pudo actualizar la jornada.');
      }
    }
  }, [loginRequired, networkState.connected, refreshQueueState]);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const token = await apiClient.restoreToken();
        if (token) {
          const cachedDriver = await storageService.getDriverProfile();
          const cachedShift = await storageService.getShift();
          if (
            cachedDriver.isAuthenticated &&
            cachedDriver.id &&
            (!cachedShift || cachedShift.driver_id === cachedDriver.id) &&
            cachedDriver.id === (await secureStore.get<string>('token_driver'))
          ) {
            if (active) {
              setDriver(cachedDriver);
              setActiveShift(cachedShift);
              setShiftState(cachedShift?.status ?? 'OFF_DUTY');
              setStartTime(cachedShift ? new Date(cachedShift.started_at).getTime() : null);
              await refreshQueueState(cachedDriver.id);
            }
          } else {
            await apiClient.clearToken();
            if (active) setLoginRequired(true);
          }
        } else if (active) {
          setLoginRequired(true);
        }
      } catch (error) {
        if (active) {
          setOperationError(
            error instanceof Error ? error.message : 'No se pudieron leer los datos seguros.',
          );
        }
      } finally {
        if (active) setAuthLoading(false);
      }
    })();

    return () => {
      active = false;
    };
  }, [refreshQueueState]);

  useEffect(() => {
    if (!authLoading && driver.isAuthenticated && networkState.connected) {
      const timer = window.setTimeout(() => void refreshServerState(), 0);
      return () => window.clearTimeout(timer);
    }
  }, [authLoading, driver.isAuthenticated, networkState.connected, refreshServerState]);

  useEffect(() => {
    if (
      !tracking ||
      !activeShift ||
      !driver.id ||
      !gpsState.location ||
      !gpsState.lastUpdated ||
      !gpsState.isWatching
    )
      return;

    const recordedAt = gpsState.location.timestamp;
    const shiftStartedAt = new Date(activeShift.started_at).getTime();
    if (
      recordedAt < shiftStartedAt ||
      Date.now() - recordedAt > 60_000 ||
      recordedAt > Date.now() + 60_000
    )
      return;
    if (recordedAt <= lastQueuedPositionAt.current) return;
    if (Date.now() - lastQueuedPositionAt.current < 15_000) return;
    lastQueuedPositionAt.current = recordedAt;

    const event: DriverEvent = {
      event_id: crypto.randomUUID(),
      event_type: 'POSITION',
      recorded_at: new Date(recordedAt).toISOString(),
      latitude: gpsState.location.latitude,
      longitude: gpsState.location.longitude,
      accuracy_m: gpsState.location.accuracy,
    };
    void storageService
      .addPendingEvent({
        driverId: driver.id,
        shiftId: activeShift.id,
        event,
      })
      .then(() => refreshQueueState(driver.id ?? undefined))
      .catch((error: unknown) => {
        setOperationError(error instanceof Error ? error.message : 'No se pudo guardar la posición.');
      });
  }, [
    activeShift,
    driver.id,
    gpsState.isWatching,
    gpsState.lastUpdated,
    gpsState.location,
    refreshQueueState,
    tracking,
  ]);

  const [issuedRoute, setIssuedRoute] = useState<{ key: string; stops: Stop[] } | null>(null);
  const routeKey = driver.id && activeShift?.id ? 'stops:' + driver.id + ':' + activeShift.id : null;
  useEffect(() => {
    const id = activeShift?.id;
    if (!id || !routeKey || loginRequired) return;
    let live = true;
    async function loadIssuedRoute(shiftId: string, key: string) {
      const cached = await secureStore.get<Stop[]>(key);
      if (!live) return;
      if (cached) setIssuedRoute({ key, stops: cached });
      if (!networkState.connected) return;
      const stops = await apiClient.getStops(shiftId);
      if (!live) return;
      await secureStore.set(key, stops);
      if (live) setIssuedRoute({ key, stops });
    }
    void loadIssuedRoute(id, routeKey).catch(() => {
      if (live) setOperationError('No se pudo actualizar la ruta. Abre Ruta al recuperar la red.');
    });
    return () => {
      live = false;
    };
  }, [activeShift?.id, routeKey, loginRequired, networkState.connected]);

  const syncPendingEvents = useCallback(async () => {
    if (loginRequired || !networkState.connected || !driver.id || syncInProgress.current) return;
    syncInProgress.current = true;
    try {
      const queue = await storageService.getPendingEvents(driver.id);
      const groups = new Map<string, DriverEvent[]>();
      for (const item of queue) {
        const events = groups.get(item.shiftId) ?? [];
        events.push(item.event);
        groups.set(item.shiftId, events);
      }

      let conflicts = 0;
      let finished = false;
      async function send(shiftId: string, batch: DriverEvent[]): Promise<void> {
        let result;
        try {
          result = await apiClient.syncEvents(shiftId, batch);
        } catch (error) {
          if (!(error instanceof ApiError && [409, 422].includes(error.status))) throw error;
          // The server rolls back a rejected batch. Isolate only the conflicting records.
          if (batch.length === 1) {
            conflicts++;
            return;
          }
          const middle = Math.floor(batch.length / 2);
          await send(shiftId, batch.slice(0, middle));
          await send(shiftId, batch.slice(middle));
          return;
        }
        const ids = new Set([...result.accepted, ...result.duplicate]);
        const acknowledged = batch.filter((e) => ids.has(e.event_id));
        if (acknowledged.length) {
          await storageService.removePendingEvents(acknowledged.map((e) => e.event_id));
          await storageService.setLastSyncTimestamp(Date.now());
          if (acknowledged.some((e) => e.event_type === 'SHIFT_FINISHED')) finished = true;
        }
        if (acknowledged.length !== batch.length)
          throw new Error('Falta confirmación del servidor. Se volverá a intentar.');
      }
      for (const [shiftId, events] of groups) {
        events.sort((a, b) => Date.parse(a.recorded_at) - Date.parse(b.recorded_at));
        for (let i = 0; i < events.length; i += 100) await send(shiftId, events.slice(i, i + 100));
      }
      if (finished || conflicts) await refreshServerState();
      if (conflicts)
        setOperationError(
          'Operaciones en conflicto: ' +
            conflicts +
            '. Siguen guardadas. Verifica la ruta y el reloj con tu supervisor antes de reintentar.',
        );
      else if (queue.length) setOperationError(null);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        await apiClient.clearToken();
        setLoginRequired(true);
      } else {
        setOperationError(
          error instanceof Error ? error.message : 'No se pudieron sincronizar los eventos.',
        );
      }
    } finally {
      try {
        await refreshQueueState(driver.id);
      } catch {
        setOperationError('No se pudo leer la cola local.');
      } finally {
        syncInProgress.current = false;
      }
    }
  }, [driver.id, loginRequired, networkState.connected, refreshQueueState, refreshServerState]);

  useEffect(() => {
    if (!networkState.connected || !driver.id) return;
    const first = window.setTimeout(() => void syncPendingEvents(), 0);
    const timer = window.setInterval(() => void syncPendingEvents(), 20_000);
    return () => {
      window.clearTimeout(first);
      window.clearInterval(timer);
    };
  }, [driver.id, networkState.connected, pendingEventCount, syncPendingEvents]);

  useEffect(() => {
    if (!driver.id || loginRequired) return;
    const onResume = () => {
      if (!document.hidden) {
        void refreshServerState();
        void syncPendingEvents();
      }
    };
    document.addEventListener('visibilitychange', onResume);
    return () => document.removeEventListener('visibilitychange', onResume);
  }, [driver.id, loginRequired, refreshServerState, syncPendingEvents]);

  useEffect(() => {
    if (!driver.id || loginRequired) return;
    let cancelled = false;
    let timer: number | undefined;
    void secureStore.get<number>('expires_at').then((expiry) => {
      if (cancelled) return;
      timer = window.setTimeout(
        () => {
          setLoginRequired(true);
          setAuthError('Sesión vencida. Ingresa de nuevo para continuar con tus pendientes.');
          void apiClient.clearToken();
        },
        Math.max(0, (expiry ?? 0) - Date.now()),
      );
    });
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [driver.id, loginRequired]);

  useEffect(() => {
    if (!tracking || !driver.id || !activeShift?.id) return;
    const owner = driver.id;
    return backgroundTracking(
      owner,
      activeShift.id,
      () => void refreshQueueState(owner),
      setOperationError,
    );
  }, [tracking, activeShift?.id, driver.id, refreshQueueState]);

  const handleLogin = async (username: string, password: string) => {
    setAuthBusy(true);
    setAuthError(null);
    try {
      setShowIncidentsModal(false);
      setActiveTab('jornada');
      setOperationError(null);
      lastQueuedPositionAt.current = 0;
      await apiClient.login(username, password);
      const [profile, shift] = await Promise.all([
        apiClient.getDriverProfile(),
        apiClient.getActiveShift(),
      ]);
      await storageService.setDriverProfile(profile);
      await storageService.setShift(shift);
      setDriver(profile);
      setActiveShift(shift);
      setShiftState(shift?.status ?? 'OFF_DUTY');
      setStartTime(shift ? new Date(shift.started_at).getTime() : null);
      setLoginRequired(false);
      await refreshQueueState(profile.id ?? undefined);
    } catch (error) {
      await apiClient.clearToken();
      setAuthError(error instanceof Error ? error.message : 'No se pudo iniciar sesión.');
    } finally {
      setAuthBusy(false);
    }
  };

  const handleLogout = async () => {
    if (closing || shiftState === 'ACTIVE' || shiftState === 'PAUSED') {
      setOperationError('Finaliza la jornada antes de cerrar sesión.');
      return;
    }
    if (!networkState.connected) {
      setOperationError('Necesitas conexión para revocar la sesión de forma segura.');
      return;
    }
    try {
      await apiClient.logout();
      await storageService.clearDriverProfile();
      await storageService.setShift(null);
      setDriver({
        isAuthenticated: false,
        id: null,
        name: null,
        licenseNumber: null,
        territoryUbigeo: '',
        assignedVehicle: null,
      });
      setActiveShift(null);
      setShiftState('OFF_DUTY');
      setStartTime(null);
      setLoginRequired(true);
    } catch (error) {
      setOperationError(error instanceof Error ? error.message : 'No se pudo cerrar sesión.');
    }
  };

  const handleStartShift = async () => {
    if (!networkState.connected) {
      setOperationError('Conéctate para autorizar el inicio de una jornada.');
      return;
    }
    if (!driver.assignedVehicle) {
      setOperationError('No tienes un vehículo activo asignado. Contacta al administrador.');
      return;
    }
    try {
      const permissions = await requestGpsPermissions();
      if (permissions.location !== 'granted') {
        setOperationError(
          'Se requiere permiso de ubicación para iniciar el seguimiento de la jornada.',
        );
        return;
      }
      const shift = await apiClient.startShift();
      await storageService.setShift(shift);
      setActiveShift(shift);
      setShiftState(shift.status);
      setStartTime(new Date(shift.started_at).getTime());
      setOperationError(null);
    } catch (error) {
      setOperationError(error instanceof Error ? error.message : 'No se pudo iniciar la jornada.');
    }
  };

  const handlePauseShift = async () => {
    if (!activeShift) return;
    try {
      const shift = await apiClient.transitionShift(activeShift.id, 'pause');
      await storageService.setShift(shift);
      setActiveShift(shift);
      setShiftState(shift.status);
    } catch (error) {
      setOperationError(error instanceof Error ? error.message : 'No se pudo pausar la jornada.');
    }
  };

  const handleResumeShift = async () => {
    if (!activeShift) return;
    try {
      const shift = await apiClient.transitionShift(activeShift.id, 'resume');
      await storageService.setShift(shift);
      setActiveShift(shift);
      setShiftState(shift.status);
    } catch (error) {
      setOperationError(error instanceof Error ? error.message : 'No se pudo reanudar la jornada.');
    }
  };

  const handleFinishShift = async () => {
    if (!activeShift) return;
    try {
      if (!driver.id || closing) return;
      setClosing(true);
      await storageService.addPendingEvent({
        driverId: driver.id,
        shiftId: activeShift.id,
        event: {
          event_id: crypto.randomUUID(),
          event_type: 'SHIFT_FINISHED',
          recorded_at: new Date().toISOString(),
        },
      });
      await refreshQueueState(driver.id);
      setShiftState('FINISHED');
      setStartTime(null);
      setOperationError(null);
    } catch (error) {
      setClosing(false);
      setOperationError(error instanceof Error ? error.message : 'No se pudo finalizar la jornada.');
    }
  };

  const handleAddIncident = async (incident: PendingIncident) => {
    if (shiftState !== 'ACTIVE' || !activeShift || !driver.id) {
      throw new Error('Las incidencias solo se registran durante una jornada activa.');
    }
    const updated = await storageService.addPendingIncident(incident);
    setPendingIncidents(updated);
    await refreshQueueState(driver.id);
  };

  const handleConfirmSector = async (sectorId: string, stopId?: string) => {
    if (shiftState !== 'ACTIVE' || !activeShift || !driver.id) {
      throw new Error('Solo puedes confirmar un sector durante una jornada activa.');
    }

    const location = gpsState.location;
    const event: DriverEvent = {
      event_id: crypto.randomUUID(),
      event_type: 'SECTOR_CONFIRMED',
      sector_id: sectorId,
      stop_id: stopId,
      recorded_at: new Date().toISOString(),
      ...(location
        ? {
            latitude: location.latitude,
            longitude: location.longitude,
            accuracy_m: location.accuracy,
          }
        : {}),
    };

    await storageService.addPendingEvent({
      driverId: driver.id,
      shiftId: activeShift.id,
      event,
    });
    await refreshQueueState(driver.id);
    setOperationError(null);
  };

  return (
    <div className="app-container">
      <Header networkState={networkState} gpsState={gpsState} />

      <main className="main-content">
        {authLoading ? (
          <div
            className="glass-panel"
            role="status"
            style={{ maxWidth: 480, margin: '32px auto', padding: 18 }}
          >
            Verificando la sesión segura…
          </div>
        ) : !driver.isAuthenticated || loginRequired ? (
          <LoginScreen busy={authBusy} error={authError ?? operationError} onLogin={handleLogin} />
        ) : showIncidentsModal ? (
          <IncidenciasScreen
            gpsState={gpsState}
            pendingIncidents={pendingIncidents}
            onAddIncident={handleAddIncident}
            onClose={() => setShowIncidentsModal(false)}
          />
        ) : (
          <>
            {operationError && (
              <div className="login-error" role="alert" style={{ marginBottom: 14 }}>
                {operationError}
              </div>
            )}
            {pendingEventCount > 0 && (
              <button
                className="btn-secondary"
                onClick={() => void syncPendingEvents()}
                disabled={!networkState.connected}
              >
                {closing ? 'Cierre pendiente' : 'Sincronizar'} · {pendingEventCount} pendientes
              </button>
            )}
            {!closing && activeTab === 'jornada' && (
              <JornadaScreen
                stops={issuedRoute?.key === routeKey ? issuedRoute.stops : null}
                online={networkState.connected}
                shiftState={shiftState}
                startTime={startTime}
                driver={driver}
                vehicle={selectedVehicle}
                gpsState={gpsState}
                pendingIncidents={pendingIncidents}
                onStartShift={handleStartShift}
                onPauseShift={handlePauseShift}
                onResumeShift={handleResumeShift}
                onFinishShift={handleFinishShift}
                onRefreshGps={updateLocation}
                onRequestGpsPermission={requestPermission}
                onNavigateTab={setActiveTab}
                onReportIncident={() => setShowIncidentsModal(true)}
              />
            )}

            {activeTab === 'ruta' && (
              <RutaScreen
                shiftId={activeShift?.id}
                driverId={driver.id!}
                pending={pendingEventCount}
                online={networkState.connected}
                enabled={tracking}
                confirm={handleConfirmSector}
                vehicle={selectedVehicle}
                gpsState={gpsState}
              />
            )}

            {!closing && activeTab === 'paradas' && (
              <ParadasScreen
                ubigeo={driver.territoryUbigeo}
                shiftState={shiftState}
                networkConnected={networkState.connected}
                onRefresh={() => {
                  void refreshServerState();
                }}
                onConfirmSector={handleConfirmSector}
              />
            )}

            {activeTab === 'mas' && (
              <MasScreen
                networkState={networkState}
                driver={driver}
                pendingEventCount={pendingEventCount}
                onLogout={handleLogout}
              />
            )}
          </>
        )}
      </main>

      {driver.isAuthenticated && !loginRequired && !authLoading && (
        <BottomNav
          activeTab={activeTab}
          onTabChange={(tab) => {
            setShowIncidentsModal(false);
            setActiveTab(tab);
          }}
          pendingCount={pendingEventCount}
        />
      )}
    </div>
  );
}

export default App;
