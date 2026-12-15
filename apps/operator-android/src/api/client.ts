import { ENV } from '../config/env';
import { secureStore } from '../services/secureStore';
import type {
  Stop,
  DriverEvent,
  DriverProfile,
  DriverSession,
  DriverShift,
  HealthResponse,
  Sector,
  Vehicle,
} from '../types';

const TOKEN_KEY = 'access_token';

interface ApiErrorBody {
  detail?: string;
}

interface DriverApiResponse {
  id: string;
  display_name: string;
  license_number: string | null;
  territory_ubigeo: string;
  assigned_vehicle: Vehicle | null;
}

interface LoginApiResponse {
  access_token: string;
  token_type: 'bearer';
  expires_at: string;
  driver: DriverApiResponse;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function mapDriver(driver: DriverApiResponse): DriverProfile {
  return {
    isAuthenticated: true,
    id: driver.id,
    name: driver.display_name,
    licenseNumber: driver.license_number,
    territoryUbigeo: driver.territory_ubigeo,
    assignedVehicle: driver.assigned_vehicle,
  };
}

class ApiClient {
  private baseUrl = ENV.API_BASE_URL.replace(/\/+$/, '');
  private token: string | null = null;

  getBaseUrl(): string {
    return this.baseUrl;
  }

  setToken(token: string | null): void {
    this.token = token;
  }

  async restoreToken(): Promise<string | null> {
    this.token = await secureStore.get<string>(TOKEN_KEY);
    if (this.token) {
      const expiry = await secureStore.get<number>('expires_at');
      const origin = await secureStore.get<string>('token_origin');
      if (!expiry || expiry <= Date.now() || origin !== this.baseUrl) await this.clearToken();
    }
    return this.token;
  }

  async persistToken(token: string): Promise<void> {
    await secureStore.set(TOKEN_KEY, token);
    this.token = token;
  }

  async clearToken(): Promise<void> {
    await secureStore.remove(TOKEN_KEY);
    this.token = null;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {},
    authenticated = true,
  ): Promise<T> {
    const target = new URL(this.baseUrl, window.location.origin);
    if (
      target.protocol !== 'https:' &&
      !['localhost', '127.0.0.1', '10.0.2.2'].includes(target.hostname)
    )
      throw new Error('Se requiere HTTPS para el servidor municipal.');
    const url = `${this.baseUrl}${endpoint.startsWith('/') ? '' : '/'}${endpoint}`;
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 12_000);
    const headers = new Headers(options.headers);
    headers.set('Accept', 'application/json');
    if (options.body !== undefined) headers.set('Content-Type', 'application/json');
    if (authenticated && this.token) {
      headers.set('Authorization', `Bearer ${this.token}`);
    }

    try {
      const response = await fetch(url, {
        ...options,
        headers,
        signal: controller.signal,
      });

      if (!response.ok) {
        let detail = `La API respondió HTTP ${response.status}.`;
        try {
          const body = (await response.json()) as ApiErrorBody;
          if (typeof body.detail === 'string') detail = body.detail;
        } catch {
          // Mantiene el código HTTP cuando el servidor no devuelve JSON.
        }
        throw new ApiError(detail, response.status);
      }

      if (response.status === 204) return undefined as T;
      return (await response.json()) as T;
    } catch (error: unknown) {
      if (error instanceof ApiError) throw error;
      if (error instanceof Error && error.name === 'AbortError') {
        throw new Error('Tiempo de espera agotado al conectar con el servidor.');
      }
      if (error instanceof TypeError) {
        throw new Error('Sin conexión con el servidor. Los eventos quedarán pendientes.');
      }
      throw error;
    } finally {
      window.clearTimeout(timeoutId);
    }
  }

  async login(username: string, password: string): Promise<DriverSession> {
    const response = await this.request<LoginApiResponse>(
      '/auth/driver/login',
      {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      },
      false,
    );
    const session = {
      ...response,
      driver: mapDriver(response.driver),
    };
    await secureStore.set('expires_at', Date.parse(session.expires_at));
    await secureStore.set('token_origin', this.baseUrl);
    await secureStore.set('token_driver', response.driver.id);
    await this.persistToken(session.access_token);
    return session;
  }

  async logout(): Promise<void> {
    await this.request<void>('/auth/logout', { method: 'POST' });
    await this.clearToken();
  }

  async getDriverProfile(): Promise<DriverProfile> {
    const driver = await this.request<DriverApiResponse>('/drivers/me');
    return mapDriver(driver);
  }

  async getAssignedVehicle(): Promise<Vehicle> {
    return this.request<Vehicle>('/drivers/me/vehicle');
  }

  async checkReadiness(): Promise<HealthResponse> {
    return this.request<HealthResponse>('/health/ready', {}, false);
  }

  async getActiveShift(): Promise<DriverShift | null> {
    return this.request<DriverShift | null>('/driver/shifts/active');
  }

  async startShift(): Promise<DriverShift> {
    return this.request<DriverShift>('/driver/shifts', { method: 'POST' });
  }

  async transitionShift(shiftId: string, action: 'pause' | 'resume' | 'finish'): Promise<DriverShift> {
    return this.request<DriverShift>(`/driver/shifts/${shiftId}/${action}`, {
      method: 'POST',
    });
  }

  async syncEvents(
    shiftId: string,
    events: DriverEvent[],
  ): Promise<{ accepted: string[]; duplicate: string[] }> {
    return this.request(`/driver/shifts/${shiftId}/events/sync`, {
      method: 'POST',
      body: JSON.stringify({ events }),
    });
  }

  async getHistory(): Promise<DriverShift[]> {
    return this.request('/driver/shifts/history');
  }

  async getStops(id: string): Promise<Stop[]> {
    return this.request(`/driver/shifts/${id}/stops`);
  }

  async getSectors(ubigeo: string): Promise<Sector[]> {
    return this.request(`/territories/${encodeURIComponent(ubigeo)}/sectors`);
  }
}

export const apiClient = new ApiClient();
