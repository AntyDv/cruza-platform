import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'pe.cruza.conductor',
  appName: 'CRUZA Conductor',
  webDir: 'dist',
  android: { allowMixedContent: process.env.CRUZA_EMULATOR === '1' },
};

export default config;
