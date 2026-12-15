export const ENV = {
  // Uses VITE_API_BASE_URL if set, defaults to local API or Android emulator host IP with v1 prefix
  API_BASE_URL: import.meta.env.VITE_API_BASE_URL || 'http://10.0.2.2:8000/api/v1',
  APP_NAME: 'CRUZA Conductor',
  APP_VERSION: '1.1.0',
  GPS_HIGH_ACCURACY: true,
  GPS_TIMEOUT: 15000,
  GPS_MAXIMUM_AGE: 0,
};
