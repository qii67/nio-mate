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
  avg_kwh_per_100km: number | null;
  avg_outside_temp: number | null;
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

export interface VehicleLiveStatus {
  vehicle_name: string | null;
  vehicle_model: string | null;
  vehicle_platform: string | null;
  vehicle_image_url: string | null;
  ownership_days: number | null;
  odometer_km: number;
  soc_percent: number | null;
  remaining_range_km: number | null;
  remaining_actual_range_km: number | null;
  last_synced_at: string | null;
  vampire_drain_pct_per_day: number | null;
  inside_temp: number | null;
  outside_temp: number | null;
  ac_on: boolean | null;
  locked: boolean | null;
  all_doors_closed: boolean | null;
  all_windows_closed: boolean | null;
  connected: boolean | null;
  defender_mode: boolean | null;
  fota_version: string | null;
  tyre_fl: number | null;
  tyre_fr: number | null;
  tyre_rl: number | null;
  tyre_rr: number | null;
  cached_journey_months: number;
  cached_report_months: number;
  total_trips: number;
  total_orders: number;
}

export interface TopSwapStationItem {
  station_name: string;
  order_count: number;
  total_amount: number;
  avg_amount: number;
}

export interface HourlySwapBucket {
  hour: number;
  label: string;
  count: number;
  total_amount: number;
}

export interface SwapHabitsResponse {
  total_orders: number;
  avg_km_per_swap: number | null;
  top_stations: TopSwapStationItem[];
  hourly_distribution: HourlySwapBucket[];
}

export interface MonthlyNopPoint {
  month: string;
  total_mileage: number;
  nop_mileage: number;
  nop_freeway_mileage: number;
  nop_urban_mileage: number;
  nop_ratio_pct: number;
  zero_touch_trip_count: number;
  rapid_acceleration: number;
  rapid_deceleration: number;
  rapid_swerve: number;
  avg_kilo_energy: number | null;
  avg_outside_temp: number | null;
}

export interface NopDrivingResponse {
  total_mileage: number;
  total_nop_mileage: number;
  nop_ratio_pct: number;
  nop_freeway_mileage: number;
  nop_urban_mileage: number;
  zero_touch_trips: number;
  rapid_events_total: number;
  monthly: MonthlyNopPoint[];
}

export interface VisitedCityItem {
  city: string;
  trip_count: number;
  total_km: number;
  last_visited: string;
}

export interface JourneyTrip {
  id: number;
  trip_id: string;
  month: string;
  start_time: string;
  end_time: string;
  distance_km: number;
  duration_min: number;
  avg_speed: number;
  max_speed: number;
  start_city: string;
  start_address: string;
  end_city: string;
  end_address: string;
  rapid_acceleration: number;
  rapid_deceleration: number;
  rapid_swerve: number;
}

export interface TripsSummaryResponse {
  total_trips: number;
  total_cities: number;
  available_months: string[];
  cities: VisitedCityItem[];
  trips: JourneyTrip[];
}
