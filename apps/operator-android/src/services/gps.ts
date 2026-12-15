import { Capacitor } from '@capacitor/core';
import { Geolocation } from '@capacitor/geolocation';
import type { Position, PermissionStatus } from '@capacitor/geolocation';
import { ENV } from '../config/env';
import type { GpsLocation } from '../types';

export const parseCapacitorPosition = (pos: Position): GpsLocation => {
  return {
    latitude: pos.coords.latitude,
    longitude: pos.coords.longitude,
    accuracy: Math.round(pos.coords.accuracy * 10) / 10,
    altitude: pos.coords.altitude ?? null,
    speed: pos.coords.speed !== null ? Math.round(pos.coords.speed * 3.6 * 10) / 10 : null,
    heading: pos.coords.heading ?? null,
    timestamp: pos.timestamp,
  };
};

export const checkGpsPermissions = async (): Promise<PermissionStatus> => {
  return await Geolocation.checkPermissions();
};

export const requestGpsPermissions = async (): Promise<PermissionStatus> => {
  if (!Capacitor.isNativePlatform()) {
    await Geolocation.getCurrentPosition({ timeout: ENV.GPS_TIMEOUT });
    return { location: 'granted', coarseLocation: 'granted' };
  }
  return await Geolocation.requestPermissions({ permissions: ['location'] });
};

export const fetchCurrentGpsPosition = async (): Promise<GpsLocation> => {
  const perm = await checkGpsPermissions();
  if (perm.location !== 'granted') {
    const requested = await requestGpsPermissions();
    if (requested.location !== 'granted') {
      throw new Error('Permisos de ubicación denegados por el usuario o sistema.');
    }
  }

  const position = await Geolocation.getCurrentPosition({
    enableHighAccuracy: ENV.GPS_HIGH_ACCURACY,
    timeout: ENV.GPS_TIMEOUT,
    maximumAge: ENV.GPS_MAXIMUM_AGE,
  });

  return parseCapacitorPosition(position);
};

export const watchGpsPosition = async (
  onLocation: (location: GpsLocation) => void,
  onError: (error: Error) => void,
): Promise<string> => {
  const perm = await checkGpsPermissions();
  if (perm.location !== 'granted') {
    const requested = await requestGpsPermissions();
    if (requested.location !== 'granted') {
      throw new Error('Permisos de ubicación denegados para seguimiento continuo.');
    }
  }

  return await Geolocation.watchPosition(
    {
      enableHighAccuracy: ENV.GPS_HIGH_ACCURACY,
      timeout: ENV.GPS_TIMEOUT,
      maximumAge: ENV.GPS_MAXIMUM_AGE,
    },
    (position, err) => {
      if (err) {
        onError(new Error(err.message || 'Error al obtener la posición GPS'));
        return;
      }
      if (position) {
        onLocation(parseCapacitorPosition(position));
      }
    },
  );
};

export const clearGpsWatch = async (watchId: string): Promise<void> => {
  await Geolocation.clearWatch({ id: watchId });
};
