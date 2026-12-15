import { useState, useEffect, useCallback, useRef } from 'react';
import type { GpsState } from '../types';
import {
  checkGpsPermissions,
  requestGpsPermissions,
  fetchCurrentGpsPosition,
  watchGpsPosition,
  clearGpsWatch,
} from '../services/gps';

export const useGps = (autoStartWatch = true) => {
  const [gpsState, setGpsState] = useState<GpsState>({
    status: 'UNINITIALIZED',
    location: null,
    errorMessage: null,
    isWatching: false,
    lastUpdated: null,
  });

  const watchIdRef = useRef<string | null>(null);
  const sessionActiveRef = useRef(autoStartWatch);

  const updateLocation = useCallback(async () => {
    if (!sessionActiveRef.current) {
      throw new Error('La ubicación solo se consulta durante una jornada activa.');
    }

    setGpsState((prev) => ({
      ...prev,
      status: prev.location ? prev.status : 'SEARCHING',
      errorMessage: null,
    }));

    try {
      const location = await fetchCurrentGpsPosition();
      setGpsState({
        status: 'ACTIVE',
        location,
        errorMessage: null,
        isWatching: !!watchIdRef.current,
        lastUpdated: Date.now(),
      });
      return location;
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Error al obtener ubicación GPS';
      let status: GpsState['status'] = 'ERROR';
      if (message.toLowerCase().includes('denegado') || message.toLowerCase().includes('denied')) {
        status = 'PERMISSION_DENIED';
      } else if (
        message.toLowerCase().includes('disabled') ||
        message.toLowerCase().includes('desactivado')
      ) {
        status = 'DISABLED';
      }

      setGpsState((prev) => ({
        ...prev,
        status,
        errorMessage: message,
      }));
      throw err;
    }
  }, []);

  const requestPermission = useCallback(async () => {
    try {
      setGpsState((prev) => ({ ...prev, status: 'SEARCHING', errorMessage: null }));
      const perm = await requestGpsPermissions();
      if (perm.location === 'granted') {
        await updateLocation();
      } else {
        setGpsState((prev) => ({
          ...prev,
          status: 'PERMISSION_DENIED',
          errorMessage: 'Permiso de ubicación denegado por el usuario.',
        }));
      }
    } catch (err: unknown) {
      setGpsState((prev) => ({
        ...prev,
        status: 'ERROR',
        errorMessage: err instanceof Error ? err.message : 'No se pudo solicitar permisos de GPS.',
      }));
    }
  }, [updateLocation]);

  const startWatch = useCallback(async () => {
    if (!sessionActiveRef.current) return;
    if (watchIdRef.current) return;

    try {
      setGpsState((prev) => ({ ...prev, status: prev.location ? prev.status : 'SEARCHING' }));

      const id = await watchGpsPosition(
        (loc) => {
          setGpsState({
            status: 'ACTIVE',
            location: loc,
            errorMessage: null,
            isWatching: true,
            lastUpdated: Date.now(),
          });
        },
        (err) => {
          setGpsState((prev) => ({
            ...prev,
            status: 'ERROR',
            errorMessage: err.message,
            isWatching: false,
          }));
        },
      );

      if (!sessionActiveRef.current) {
        await clearGpsWatch(id);
        return;
      }
      watchIdRef.current = id;
      setGpsState((prev) => ({ ...prev, isWatching: true }));
    } catch (err: unknown) {
      const message =
        err instanceof Error ? err.message : 'No se pudo iniciar el rastreo GPS continuo.';
      let status: GpsState['status'] = 'ERROR';
      if (message.toLowerCase().includes('denegado') || message.toLowerCase().includes('denied')) {
        status = 'PERMISSION_DENIED';
      }

      setGpsState((prev) => ({
        ...prev,
        status,
        errorMessage: message,
        isWatching: false,
      }));
    }
  }, []);

  const stopWatch = useCallback(async () => {
    if (watchIdRef.current) {
      const currentWatchId = watchIdRef.current;
      watchIdRef.current = null;
      await clearGpsWatch(currentWatchId);
      setGpsState((prev) => ({ ...prev, isWatching: false }));
    }
  }, []);

  useEffect(() => {
    let isMounted = true;
    sessionActiveRef.current = autoStartWatch;

    const initGps = async () => {
      if (!autoStartWatch) {
        await stopWatch();
        if (isMounted) {
          setGpsState((prev) => ({
            ...prev,
            status: 'UNINITIALIZED',
            isWatching: false,
          }));
        }
        return;
      }

      try {
        const perm = await checkGpsPermissions();
        if (!isMounted) return;

        if (perm.location === 'granted') {
          await startWatch();
        } else {
          setGpsState((prev) => ({
            ...prev,
            status: 'PERMISSION_DENIED',
            errorMessage: 'Permisos de GPS requeridos para la operación del vehículo.',
          }));
        }
      } catch (e) {
        if (!isMounted) return;
        setGpsState((prev) => ({
          ...prev,
          status: 'UNINITIALIZED',
          errorMessage: e instanceof Error ? e.message : 'Inicializando sensor GPS...',
        }));
      }
    };

    initGps();

    return () => {
      isMounted = false;
      sessionActiveRef.current = false;
      if (watchIdRef.current) {
        const currentWatchId = watchIdRef.current;
        watchIdRef.current = null;
        clearGpsWatch(currentWatchId).catch((error: unknown) => {
          console.error('Unable to stop GPS tracking after shift state change.', error);
        });
      }
    };
  }, [autoStartWatch, startWatch, stopWatch]);

  return {
    gpsState,
    updateLocation,
    requestPermission,
    startWatch,
    stopWatch,
  };
};
