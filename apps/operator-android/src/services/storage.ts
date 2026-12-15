import { Preferences } from '@capacitor/preferences';
import type {
  DriverEvent,
  DriverProfile,
  DriverShift,
  PendingIncident,
  Sector,
  ShiftState,
} from '../types';
import { secureStore } from './secureStore';

const KEYS = {
  SHIFT: 'shift',
  DRIVER_PROFILE: 'driver_profile',
  PENDING_EVENTS: 'pending_events',
  LAST_SYNC: 'last_sync_timestamp',
} as const;

export interface QueuedDriverEvent {
  driverId: string;
  shiftId: string;
  event: DriverEvent;
}

const emptyDriverProfile: DriverProfile = {
  isAuthenticated: false,
  id: null,
  name: null,
  licenseNumber: null,
  territoryUbigeo: '',
  assignedVehicle: null,
};

let queueMutation: Promise<void> = Promise.resolve();

async function getEventQueue(): Promise<QueuedDriverEvent[]> {
  const queue = await secureStore.get<QueuedDriverEvent[]>(KEYS.PENDING_EVENTS);
  return queue ?? [];
}

function serializeQueueMutation<T>(operation: () => Promise<T>): Promise<T> {
  const run = () =>
    navigator.locks ? navigator.locks.request('cruza-field-queue', operation) : operation();
  const result = queueMutation.then(run, run);
  queueMutation = result.then(
    () => undefined,
    () => undefined,
  );
  return result;
}

export const storageService = {
  async getShift(): Promise<DriverShift | null> {
    return secureStore.get<DriverShift>(KEYS.SHIFT);
  },

  async setShift(shift: DriverShift | null): Promise<void> {
    if (shift) {
      await secureStore.set(KEYS.SHIFT, shift);
    } else {
      await secureStore.remove(KEYS.SHIFT);
    }
  },

  async getShiftState(): Promise<{ state: ShiftState; startTime: number | null }> {
    const shift = await this.getShift();
    if (!shift) return { state: 'OFF_DUTY', startTime: null };
    return {
      state: shift.status,
      startTime: new Date(shift.started_at).getTime(),
    };
  },

  async getDriverProfile(): Promise<DriverProfile> {
    return (await secureStore.get<DriverProfile>(KEYS.DRIVER_PROFILE)) ?? emptyDriverProfile;
  },

  async setDriverProfile(profile: DriverProfile): Promise<void> {
    await secureStore.set(KEYS.DRIVER_PROFILE, profile);
  },

  async clearDriverProfile(): Promise<void> {
    await secureStore.remove(KEYS.DRIVER_PROFILE);
  },

  async getPendingEvents(driverId?: string): Promise<QueuedDriverEvent[]> {
    const queue = await getEventQueue();
    return driverId ? queue.filter((item) => item.driverId === driverId) : queue;
  },

  async addPendingEvent(item: QueuedDriverEvent): Promise<QueuedDriverEvent[]> {
    return serializeQueueMutation(async () => {
      const queue = await getEventQueue();
      if (
        queue.some(
          (entry) =>
            entry.event.event_id === item.event.event_id ||
            (entry.shiftId === item.shiftId &&
              entry.driverId === item.driverId &&
              ((entry.event.event_type === 'SHIFT_FINISHED' &&
                item.event.event_type === 'SHIFT_FINISHED') ||
                (entry.event.event_type === 'SECTOR_CONFIRMED' &&
                  item.event.event_type === 'SECTOR_CONFIRMED' &&
                  !!item.event.stop_id &&
                  entry.event.stop_id === item.event.stop_id))),
        )
      ) {
        return queue;
      }
      const updated = [...queue, item];
      await secureStore.set(KEYS.PENDING_EVENTS, updated);
      return updated;
    });
  },

  async removePendingEvents(eventIds: string[]): Promise<QueuedDriverEvent[]> {
    return serializeQueueMutation(async () => {
      const acknowledged = new Set(eventIds);
      const updated = (await getEventQueue()).filter((item) => !acknowledged.has(item.event.event_id));
      await secureStore.set(KEYS.PENDING_EVENTS, updated);
      return updated;
    });
  },

  async getPendingIncidents(driverId?: string): Promise<PendingIncident[]> {
    const queue = await this.getPendingEvents(driverId);
    return queue.flatMap(({ event }) =>
      event.event_type === 'INCIDENT'
        ? [
            {
              id: event.event_id,
              type: event.incident_type,
              description: event.description,
              timestamp: new Date(event.recorded_at).getTime(),
              location:
                event.latitude !== undefined && event.longitude !== undefined
                  ? {
                      latitude: event.latitude,
                      longitude: event.longitude,
                      accuracy: event.accuracy_m ?? 0,
                      altitude: null,
                      speed: null,
                      heading: null,
                      timestamp: new Date(event.recorded_at).getTime(),
                    }
                  : null,
              syncStatus: 'PENDING_SYNC' as const,
              retryCount: 0,
            },
          ]
        : [],
    );
  },

  async addPendingIncident(incident: PendingIncident): Promise<PendingIncident[]> {
    const profile = await this.getDriverProfile();
    const shift = await this.getShift();
    if (!profile.id || !shift) {
      throw new Error('No hay una jornada autenticada para guardar la incidencia.');
    }

    await this.addPendingEvent({
      driverId: profile.id,
      shiftId: shift.id,
      event: {
        event_id: incident.id,
        event_type: 'INCIDENT',
        incident_type: incident.type,
        description: incident.description,
        recorded_at: new Date(incident.timestamp).toISOString(),
        ...(incident.location
          ? {
              latitude: incident.location.latitude,
              longitude: incident.location.longitude,
              accuracy_m: incident.location.accuracy,
            }
          : {}),
      },
    });
    return this.getPendingIncidents(profile.id);
  },

  async getCachedSectors(ubigeo: string): Promise<Sector[]> {
    return (await secureStore.get<Sector[]>(`tenant_sectors:${ubigeo}`)) ?? [];
  },

  async setCachedSectors(ubigeo: string, sectors: Sector[]): Promise<void> {
    await secureStore.set(`tenant_sectors:${ubigeo}`, sectors);
  },

  async getLastSyncTimestamp(): Promise<number | null> {
    const { value } = await Preferences.get({ key: KEYS.LAST_SYNC });
    return value ? Number.parseInt(value, 10) : null;
  },

  async setLastSyncTimestamp(timestamp: number): Promise<void> {
    await Preferences.set({
      key: KEYS.LAST_SYNC,
      value: timestamp.toString(),
    });
  },
};
