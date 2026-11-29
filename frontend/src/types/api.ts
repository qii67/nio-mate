export interface Vehicle {
  id: number;
  nio_vehicle_id?: string | null;
  name: string;
  model: string;
  battery_capacity_kwh: number;
  current_odometer_km: number;
}

export interface MonthlyCostPoint {
  month: string;
  distance_km: number;
  order_count: number;
  energy_kwh: number;
  original_amount: number;
  actual_amount: number;
  saved_amount: number;
  original_cost_per_km: number | null;
  actual_cost_per_km: number | null;
}

export interface CostPerKmSummary {
  start_date: string | null;
  end_date: string | null;
  total_distance_km: number;
  start_odometer_km: number | null;
  end_odometer_km: number | null;
  order_count: number;
  total_energy_kwh: number;
  total_original_amount: number;
  total_actual_amount: number;
  total_saved_amount: number;
  original_cost_per_km: number | null;
  actual_cost_per_km: number | null;
  avg_kwh_per_100km: number | null;
  avg_original_price_per_kwh: number | null;
  avg_actual_price_per_kwh: number | null;
  monthly_trend: MonthlyCostPoint[];
}

export interface StationHistoryRankItem {
  station_id: number | null;
  station_name: string;
  city: string;
  generation: string;
  order_count: number;
  total_energy_kwh: number;
  total_original_amount: number;
  total_actual_amount: number;
  avg_original_price_per_kwh: number;
  avg_actual_price_per_kwh: number;
  min_original_price_per_kwh: number;
  min_actual_price_per_kwh: number;
  avg_order_original_amount: number;
  avg_order_actual_amount: number;
}

export interface StationHistoryComparisonResponse {
  start_date: string | null;
  end_date: string | null;
  start_hour: number;
  end_hour: number;
  basis: 'actual' | 'original';
  cheapest: StationHistoryRankItem | null;
  stations: StationHistoryRankItem[];
}

export interface StationTariffRankItem {
  station_id: number;
  station_name: string;
  city: string;
  district: string;
  generation: string;
  is_favorite: boolean;
  matched_period_name: string;
  matched_time_range: string;
  electricity_price: number;
  service_price: number;
  total_price: number;
  estimated_swap_cost: number;
  savings_vs_most_expensive: number;
}

export interface StationTariffComparisonResponse {
  target_start: string;
  target_end: string;
  estimated_kwh: number;
  cheapest: StationTariffRankItem | null;
  stations: StationTariffRankItem[];
}

export interface TariffRule {
  id: number;
  station_id: number;
  period_name: string;
  start_time: string;
  end_time: string;
  electricity_price: number;
  service_price: number;
  total_price: number;
  source: string;
  updated_at: string;
}

export interface SwapStation {
  id: number;
  external_station_id?: string | null;
  name: string;
  city: string;
  district: string;
  address: string;
  generation: string;
  is_favorite: boolean;
  tariff_rules: TariffRule[];
}

export interface SwapOrder {
  id: number;
  order_no: string;
  vehicle_id: number;
  station_id: number | null;
  station_name_snapshot: string;
  swapped_at: string;
  energy_type: string;
  energy_kwh: number;
  soc_before: number | null;
  soc_after: number | null;
  odometer_km: number | null;
  electricity_fee: number;
  service_fee: number;
  original_amount: number;
  discount_amount: number;
  actual_amount: number;
  unit_original_price: number;
  unit_actual_price: number;
  source: string;
  notes: string;
}

export interface SyncConfig {
  vehicle_api_url_masked: string;
  has_vehicle_token: boolean;
  order_api_url_masked: string;
  has_order_token: boolean;
  poll_day_minutes: number;
  poll_night_minutes: number;
  order_poll_hours: number;
  enabled: boolean;
  updated_at: string | null;
}

export interface SyncLog {
  id: number;
  sync_type: string;
  status: string;
  error_code: string | null;
  message: string;
  records_affected: number;
  created_at: string;
}

export interface HarExtractResult {
  found_vehicle_api: boolean;
  found_order_api: boolean;
  vehicle_api_url_masked: string;
  order_api_url_masked: string;
  message: string;
}

export interface CsvImportResult {
  imported: number;
  updated: number;
  skipped: number;
  errors: string[];
}
