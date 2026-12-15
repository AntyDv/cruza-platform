import type { PlatformHealth } from './types';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1').replace(
  /\/+$/,
  '',
);

export class ApiResponseError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'ApiResponseError';
  }
}

function isPlatformHealth(value: unknown): value is PlatformHealth {
  if (typeof value !== 'object' || value === null) return false;

  return (
    'service' in value &&
    typeof value.service === 'string' &&
    'status' in value &&
    value.status === 'ok' &&
    'timestamp_utc' in value &&
    typeof value.timestamp_utc === 'string'
  );
}

export async function getPlatformHealth(signal?: AbortSignal): Promise<PlatformHealth> {
  const response = await fetch(`${API_BASE_URL}/platform/health`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!response.ok) {
    throw new ApiResponseError(`CRUZA API respondió HTTP ${response.status}`);
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new ApiResponseError('CRUZA API respondió con JSON inválido.');
  }

  if (!isPlatformHealth(payload)) {
    throw new ApiResponseError('CRUZA API respondió un contrato de salud inválido.');
  }

  return payload;
}

export { API_BASE_URL };
