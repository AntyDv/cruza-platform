export type TabType = 'jornada' | 'ruta' | 'paradas' | 'mas';

export type ShiftState = 'OFF_DUTY' | 'ACTIVE' | 'PAUSED' | 'FINISHED';

export interface GpsLocation {
  latitude: number;
  longitude: number;
  accuracy: number; // in meters
  altitude: number | null;
  speed: number | null;
  heading: number | null;
  timestamp: number;
}

export type GpsStatus =
  'UNINITIALIZED' | 'SEARCHING' | 'ACTIVE' | 'PERMISSION_DENIED' | 'DISABLED' | 'ERROR';

export interface GpsState {
  status: GpsStatus;
  location: GpsLocation | null;
  errorMessage: string | null;
  isWatching: boolean;
  lastUpdated: number | null;
}

export interface NetworkStatusState {
  connected: boolean;
  connectionType: string;
}

export interface Vehicle {
  id: string;
  code: string;
  vehicle_type: string;
  status: 'ACTIVE' | 'MAINTENANCE' | 'INACTIVE';
}

export interface DriverProfile {
  isAuthenticated: boolean;
  id: string | null;
  name: string | null;
  licenseNumber: string | null;
  territoryUbigeo: string;
  assignedVehicle: Vehicle | null;
}

export interface DriverSession {
  access_token: string;
  token_type: 'bearer';
  expires_at: string;
  driver: DriverProfile;
}

export interface DriverShift {
  driver_id: string;
  vehicle_id: string;
  id: string;
  status: 'ACTIVE' | 'PAUSED' | 'FINISHED';
  started_at: string;
  finished_at: string | null;
}

interface BaseDriverEvent {
  event_id: string;
  recorded_at: string;
}

export interface PositionEvent extends BaseDriverEvent {
  event_type: 'POSITION';
  latitude: number;
  longitude: number;
  accuracy_m: number;
}

export interface SectorConfirmationEvent extends BaseDriverEvent {
  event_type: 'SECTOR_CONFIRMED';
  sector_id: string;
  stop_id?: string;
  latitude?: number;
  longitude?: number;
  accuracy_m?: number;
}

export interface IncidentEvent extends BaseDriverEvent {
  event_type: 'INCIDENT';
  incident_type: IncidentType;
  description: string;
  latitude?: number;
  longitude?: number;
  accuracy_m?: number;
}

export type DriverEvent =
  | PositionEvent
  | SectorConfirmationEvent
  | IncidentEvent
  | (BaseDriverEvent & { event_type: 'SHIFT_FINISHED' });

export interface Stop {
  id: string;
  route: string;
  sequence: number;
  node_type: string;
  latitude: number;
  longitude: number;
  sector_id: string;
  sector: string;
  completed: boolean;
}

export type IncidentType =
  'OBSTACLE' | 'VEHICLE_BREAKDOWN' | 'FULL_CONTAINER' | 'BLOCKED_ROAD' | 'WEATHER_ISSUE' | 'OTHER';

export interface PendingIncident {
  id: string;
  type: IncidentType;
  description: string;
  timestamp: number;
  location: GpsLocation | null;
  syncStatus: 'PENDING_SYNC' | 'SYNCED' | 'FAILED';
  retryCount: number;
}

export interface Sector {
  id: string;
  name: string;
}

export interface SyncStatus {
  lastSyncTimestamp: number | null;
  pendingCount: number;
  isSyncing: boolean;
  statusText: string;
}

export interface HealthResponse {
  status: string;
  database?: string;
  postgis_version?: string;
}
