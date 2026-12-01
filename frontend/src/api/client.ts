import type {
  CostPerKmSummary,
  CsvImportResult,
  HarExtractResult,
  NopDrivingResponse,
  StationHistoryComparisonResponse,
  StationTariffComparisonResponse,
  SwapHabitsResponse,
  SwapOrder,
  SwapStation,
  SyncConfig,
  SyncLog,
  TripsSummaryResponse,
  Vehicle,
  VehicleLiveStatus,
} from '../types/api';

const BASE = '/api/v1';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      sp.set(k, String(v));
    }
  });
  const str = sp.toString();
  return str ? `?${str}` : '';
}

export const api = {
  getVehicles: () => request<Vehicle[]>('/sync/vehicles'),

  getCostPerKm: (params: { start_date?: string; end_date?: string; energy_type?: string }) =>
    request<CostPerKmSummary>(`/analytics/cost-per-km${qs(params)}`),

  getVehicleStatus: () => request<VehicleLiveStatus>('/analytics/vehicle-status'),

  getSwapHabits: () => request<SwapHabitsResponse>('/analytics/swap-habits'),

  getNopAndDriving: (params: { start_month?: string; end_month?: string }) =>
    request<NopDrivingResponse>(`/analytics/nop-and-driving${qs(params)}`),

  getTrips: (params: { month?: string; city?: string; min_distance_km?: number; limit?: number }) =>
    request<TripsSummaryResponse>(`/analytics/trips${qs(params)}`),

  getCheapestStationsHistory: (params: {
    start_date?: string;
    end_date?: string;
    start_hour?: number;
    end_hour?: number;
    basis?: 'actual' | 'original';
  }) => request<StationHistoryComparisonResponse>(`/analytics/cheapest-stations/history${qs(params)}`),

  getCheapestStationsTariffs: (params: {
    target_start: string;
    target_end: string;
    estimated_kwh: number;
    favorite_only?: boolean;
  }) => request<StationTariffComparisonResponse>(`/analytics/cheapest-stations/tariffs${qs(params)}`),

  listStations: () => request<SwapStation[]>('/stations'),

  createStation: (body: {
    name: string;
    city: string;
    district: string;
    generation: string;
    is_favorite: boolean;
  }) => request<SwapStation>('/stations', { method: 'POST', body: JSON.stringify(body) }),

  toggleStationFavorite: (id: number, is_favorite: boolean) =>
    request<SwapStation>(`/stations/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ is_favorite }),
    }),

  addTariffRule: (
    stationId: number,
    body: {
      period_name: string;
      start_time: string;
      end_time: string;
      electricity_price: number;
      service_price: number;
    }
  ) => request(`/stations/${stationId}/tariffs`, { method: 'POST', body: JSON.stringify(body) }),

  listOrders: () => request<SwapOrder[]>('/orders'),

  createOrder: (body: {
    station_name: string;
    swapped_at: string;
    energy_kwh: number;
    odometer_km?: number;
    electricity_fee: number;
    service_fee: number;
    discount_amount: number;
    notes?: string;
  }) => request<SwapOrder>('/orders', { method: 'POST', body: JSON.stringify(body) }),

  deleteOrder: (id: number) => request<void>(`/orders/${id}`, { method: 'DELETE' }),

  importCsv: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return request<CsvImportResult>('/orders/import-csv', { method: 'POST', body: fd });
  },

  getSyncConfig: () => request<SyncConfig>('/sync/config'),

  updateSyncConfig: (body: Record<string, unknown>) =>
    request<SyncConfig>('/sync/config', { method: 'PUT', body: JSON.stringify(body) }),

  importHar: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return request<HarExtractResult>('/sync/import-har', { method: 'POST', body: fd });
  },

  triggerVehicleSync: () => request<SyncLog>('/sync/trigger/vehicle', { method: 'POST' }),
  triggerOrdersSync: () => request<SyncLog>('/sync/trigger/orders', { method: 'POST' }),
  listSyncLogs: () => request<SyncLog[]>('/sync/logs'),
  seedDemo: () => request<{ status: string }>('/sync/demo/seed', { method: 'POST' }),
  clearDemo: () => request<{ status: string }>('/sync/demo/clear', { method: 'POST' }),
};
