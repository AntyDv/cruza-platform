import { Capacitor, registerPlugin, type PluginListenerHandle } from '@capacitor/core';
import { secureStore } from './secureStore';
import { storageService } from './storage';

type Fix = {
  driver: string;
  shift: string;
  timestamp: number;
  latitude: number;
  longitude: number;
  accuracy: number;
  event_id: string;
};
const plugin = registerPlugin<{
  start(args: { driver: string; shift: string; until: number }): Promise<void>;
  stop(): Promise<void>;
  addListener(name: 'position', handler: (position: Fix) => void): Promise<PluginListenerHandle>;
}>('FieldTracking');

export function backgroundTracking(
  driver: string,
  shift: string,
  changed: () => void,
  error: (reason: string) => void,
) {
  if (Capacitor.getPlatform() !== 'android') return;
  let stopped = false;
  const handle = plugin.addListener('position', (fix) => {
    if (stopped || fix.driver !== driver || fix.shift !== shift) return;
    void storageService
      .addPendingEvent({
        driverId: driver,
        shiftId: shift,
        event: {
          event_id: fix.event_id,
          event_type: 'POSITION',
          recorded_at: new Date(fix.timestamp).toISOString(),
          latitude: fix.latitude,
          longitude: fix.longitude,
          accuracy_m: fix.accuracy,
        },
      })
      .then(changed)
      .catch(() => error('No se pudo guardar una posición GPS.'));
  });
  void secureStore
    .get<number>('expires_at')
    .then(async (until) => {
      await handle;
      if (!stopped && until && until > Date.now()) await plugin.start({ driver, shift, until });
    })
    .catch(() => error('No se pudo activar el GPS en segundo plano.'));
  return () => {
    stopped = true;
    void handle.then((h) => h.remove()).catch(() => error('No se pudo cerrar el sensor.'));
    void plugin.stop().catch(() => error('No se pudo detener el servicio GPS.'));
  };
}
