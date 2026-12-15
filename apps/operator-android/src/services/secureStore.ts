import { loadWebQueue, saveWebQueue } from './webQueue';
import { Capacitor } from '@capacitor/core';
import { SecureStorage } from '@aparajita/capacitor-secure-storage';

const PREFIX = 'cruza_conductor_v1';
const browserStore = new Map<string, unknown>();
let initialized: Promise<void> | null = null;

async function initializeNativeStore(): Promise<void> {
  if (!Capacitor.isNativePlatform()) return;
  initialized ??= SecureStorage.setKeyPrefix(PREFIX);
  await initialized;
}

export const secureStore = {
  async get<T>(key: string): Promise<T | null> {
    let value: unknown;
    if (!Capacitor.isNativePlatform()) {
      value = key === 'pending_events' ? await loadWebQueue(PREFIX + key) : browserStore.get(key);
    } else {
      await initializeNativeStore();
      value = await SecureStorage.get(key);
    }

    if (value === undefined || value === null) return null;
    if (typeof value !== 'string') {
      throw new Error(`El dato seguro «${key}» no tiene un formato válido.`);
    }

    try {
      return JSON.parse(value) as T;
    } catch {
      throw new Error(`El dato seguro «${key}» está dañado y no se pudo leer.`);
    }
  },

  async set<T>(key: string, value: T): Promise<void> {
    const serialized = JSON.stringify(value);
    if (serialized === undefined) {
      throw new Error(`El dato «${key}» no se puede serializar para almacenamiento seguro.`);
    }

    if (!Capacitor.isNativePlatform()) {
      if (key === 'pending_events') await saveWebQueue(PREFIX + key, serialized);
      else browserStore.set(key, serialized);
      return;
    }

    await initializeNativeStore();
    await SecureStorage.set(key, serialized);
  },

  async remove(key: string): Promise<void> {
    if (!Capacitor.isNativePlatform()) {
      if (key === 'pending_events')
        throw new Error('La cola solo se actualiza con confirmación del servidor.');
      browserStore.delete(key);
      return;
    }

    await initializeNativeStore();
    await SecureStorage.remove(key);
  },
};
