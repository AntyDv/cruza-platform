export interface Coordinates {
  lat: number;
  lng: number;
}

export const APPROXIMATE_LOCATION_ACCURACY_METERS = 100;

export interface PlatformHealth {
  service: string;
  status: 'ok';
  timestamp_utc: string;
}

export type ApiStatus = 'loading' | 'connected' | 'disconnected' | 'error';
