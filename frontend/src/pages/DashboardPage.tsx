import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  LabelList,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  BatteryCharging,
  Coins,
  Gauge,
  Lock,
  RefreshCw,
  Shield,
  Thermometer,
  TrendingDown,
  Unlock,
} from 'lucide-react';
import { api } from '../api/client';
import type { CostPerKmSummary, VehicleLiveStatus } from '../types/api';
import {
  DARK_BAR_CURSOR,
  DARK_COMBO_CURSOR,
  DARK_GRID_PROPS,
  DARK_TOOLTIP_CONTENT_STYLE,
  DARK_X_AXIS_PROPS,
  DARK_Y_AXIS_PROPS,
  formatCostPerKmLabel,
  formatEnergyLabel,
  formatKmLabel,
  formatYuanLabel,
  getMonthlyBarChartLayout,
} from '../utils/chartLayout';

type RangePreset = '1m' | '3m' | '6m' | 'all' | 'custom';
type ChartMetric = 'cost_per_km' | 'total_amount' | 'distance_km' | 'energy_per_100km';

const METRIC_META: Record<
  ChartMetric,
  {
    title: string;
    subtitle: string;
    dataKey: 'original_cost_per_km' | 'original_amount' | 'distance_km' | 'avg_kwh_per_100km';
    unit: string;
    color: string;
    label: string;
    formatValue: (val: number) => string;
    formatBarLabel: (val: number) => string;
  }
> = {
  cost_per_km: {
    title: '月度单位公里成本趋势（元/km）',
    subtitle: '按月追踪每公里换电/加电成本变化',
    dataKey: 'original_cost_per_km',
    unit: '元',
    color: '#06b6d4',
    label: '单位公里成本',
    formatValue: (v) => `¥${v.toFixed(3)} / km`,
    formatBarLabel: formatCostPerKmLabel,
  },
  total_amount: {
    title: '月度换电 / 加电总费用趋势（元）',
    subtitle: '按月追踪累计换电与加电支出变化',
    dataKey: 'original_amount',
    unit: '元',
    color: '#f59e0b',
    label: '总费用',
    formatValue: (v) => `¥${v.toFixed(2)}`,
    formatBarLabel: formatYuanLabel,
  },
  distance_km: {
    title: '月度行驶里程趋势（km）',
    subtitle: '按月追踪实际行驶里程变化',
    dataKey: 'distance_km',
    unit: 'km',
    color: '#6366f1',
    label: '行驶里程',
    formatValue: (v) => `${v.toFixed(1)} km`,
    formatBarLabel: formatKmLabel,
  },
  energy_per_100km: {
    title: '月度百公里电耗趋势（kWh/100km）',
    subtitle: '来自蔚来月度用车报告（已完结月份，悬停可看当月总耗电与平均气温）',
    dataKey: 'avg_kwh_per_100km',
    unit: '度',
    color: '#10b981',
    label: '百公里电耗',
    formatValue: (v) => `${v.toFixed(1)} kWh/100km`,
    formatBarLabel: formatEnergyLabel,
  },
};

function toYearMonth(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
}

function shiftMonths(ym: string, delta: number): string {
  const [y, m] = ym.split('-').map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return toYearMonth(d);
}

function monthRangeToIso(startYm: string, endYm: string): { start_date: string; end_date: string } {
  const [ey, em] = endYm.split('-').map(Number);
  const lastDay = new Date(ey, em, 0).getDate();
  const pad = (n: number) => String(n).padStart(2, '0');
  return {
    start_date: `${startYm}-01T00:00:00`,
    end_date: `${endYm}-${pad(lastDay)}T23:59:59`,
  };
}

export function DashboardPage() {
  const currentYm = toYearMonth(new Date());
  const [preset, setPreset] = useState<RangePreset>('3m');
  const [activeMetric, setActiveMetric] = useState<ChartMetric>('cost_per_km');
  const [availableMonths, setAvailableMonths] = useState<string[] | null>(null);
  const [startMonth, setStartMonth] = useState<string>(() => shiftMonths(currentYm, -2));
  const [endMonth, setEndMonth] = useState<string>(currentYm);
  const [summary, setSummary] = useState<CostPerKmSummary | null>(null);
  const [liveStatus, setLiveStatus] = useState<VehicleLiveStatus | null>(null);
  const [refreshingStatus, setRefreshingStatus] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function handleRefreshVehicle() {
    setRefreshingStatus(true);
    try {
      await api.triggerVehicleSync();
      const st = await api.getVehicleStatus();
      setLiveStatus(st);
    } catch {
      // ignore transient error
    } finally {
      setRefreshingStatus(false);
    }
  }

  // Load available months and live vehicle status once
  useEffect(() => {
    let active = true;
    api
      .getVehicleStatus()
      .then((st) => {
        if (active) setLiveStatus(st);
      })
      .catch(() => {});
    api
      .getCostPerKm({})
      .then((allData) => {
        if (!active) return;
        const dataMonths = Array.from(new Set(allData.monthly_trend.map((m) => m.month))).sort();
        const months = dataMonths.length > 0 ? dataMonths : [currentYm];
        setAvailableMonths(months);
        const latest = months[months.length - 1];
        const defaultStart = months[Math.max(0, months.length - 3)];
        setStartMonth(defaultStart);
        setEndMonth(latest);
      })
      .catch(() => {
        if (!active) return;
        setAvailableMonths([currentYm]);
        setStartMonth(currentYm);
        setEndMonth(currentYm);
      });
    return () => {
      active = false;
    };
  }, [currentYm]);

  useEffect(() => {
    if (!availableMonths) return;
    let active = true;
    const latestYm = availableMonths[availableMonths.length - 1] || currentYm;
    async function load() {
      setLoading(true);
      setError('');
      try {
        let start_date: string | undefined;
        let end_date: string | undefined;
        if (preset === '1m') {
          ({ start_date, end_date } = monthRangeToIso(latestYm, latestYm));
        } else if (preset === '3m') {
          ({ start_date, end_date } = monthRangeToIso(shiftMonths(latestYm, -2), latestYm));
        } else if (preset === '6m') {
          ({ start_date, end_date } = monthRangeToIso(shiftMonths(latestYm, -5), latestYm));
        } else if (preset === 'custom') {
          if (startMonth && endMonth) {
            ({ start_date, end_date } = monthRangeToIso(startMonth, endMonth));
          }
        }
        const data = await api.getCostPerKm({ start_date, end_date });
        if (active) setSummary(data);
      } catch (e) {
        if (active) setError(String(e));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [preset, startMonth, endMonth, availableMonths, currentYm]);

  const avgOrderAmount =
    summary && summary.order_count > 0
      ? summary.total_original_amount / summary.order_count
      : null;

  const meta = METRIC_META[activeMetric];
  const monthlyTrend = summary?.monthly_trend ?? [];
  const energyTrend = monthlyTrend.filter((m) => m.avg_kwh_per_100km !== null);
  const missingReportMonths = monthlyTrend
    .filter((m) => m.avg_kwh_per_100km === null)
    .map((m) => m.month);
  const energyLayout = getMonthlyBarChartLayout(energyTrend.length, true);
  const metricLayout = getMonthlyBarChartLayout(monthlyTrend.length);

  return (
    <div className="space-y-6">
      {/* 1. Hero Live Vehicle Status Card (Global snapshot, independent of time range) */}
      {liveStatus && liveStatus.odometer_km > 0 && (
        <div className="space-y-3.5 rounded-2xl border border-slate-800/90 bg-gradient-to-br from-slate-900/95 via-slate-900/80 to-slate-950 p-5 shadow-sm">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-4">
              {liveStatus.vehicle_image_url && (
                <img
                  src={liveStatus.vehicle_image_url}
                  alt={liveStatus.vehicle_model || 'NIO'}
                  className="h-16 w-auto shrink-0 object-contain drop-shadow sm:h-20"
                />
              )}

              <div className="space-y-2">
                {/* Row 1: Identity */}
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 text-lg font-semibold tracking-tight text-white">
                    <span
                      className={`h-2 w-2 rounded-full ${
                        liveStatus.connected === false ? 'bg-slate-500' : 'bg-emerald-400'
                      }`}
                    />
                    {liveStatus.vehicle_name || '我的蔚来'}
                  </span>
                  {liveStatus.vehicle_model && (
                    <span className="rounded-md bg-cyan-500/15 px-2 py-0.5 text-xs font-medium text-cyan-300">
                      {liveStatus.vehicle_model}
                      {liveStatus.vehicle_platform ? ` · ${liveStatus.vehicle_platform}` : ''}
                    </span>
                  )}
                  {liveStatus.fota_version && (
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[11px] text-slate-400">
                      v{liveStatus.fota_version}
                    </span>
                  )}
                  {liveStatus.ownership_days !== null && (
                    <span className="text-xs text-slate-400">相伴 {liveStatus.ownership_days} 天</span>
                  )}
                </div>

                {/* Row 2: SOC + Range + Odometer */}
                <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-xs text-slate-300">
                  {liveStatus.soc_percent !== null && (
                    <div className="flex items-center gap-2">
                      <span className="text-slate-400">电量</span>
                      <div className="h-2.5 w-20 overflow-hidden rounded-full bg-slate-800">
                        <div
                          className={`h-full rounded-full ${
                            liveStatus.soc_percent <= 20 ? 'bg-rose-400' : 'bg-emerald-400'
                          }`}
                          style={{ width: `${Math.min(100, Math.max(0, liveStatus.soc_percent))}%` }}
                        />
                      </div>
                      <strong className="text-sm text-emerald-300">{liveStatus.soc_percent}%</strong>
                    </div>
                  )}

                  {liveStatus.remaining_range_km !== null && (
                    <span>
                      续航 <strong className="text-sm text-white">{liveStatus.remaining_range_km} km</strong>
                      {liveStatus.remaining_actual_range_km !== null && (
                        <span className="text-slate-400">（动态 {liveStatus.remaining_actual_range_km} km）</span>
                      )}
                    </span>
                  )}

                  <span>
                    总里程 <strong className="text-sm text-white">{liveStatus.odometer_km.toLocaleString()} km</strong>
                  </span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-3 self-end text-xs sm:self-start">
              {liveStatus.last_synced_at && (
                <span className="text-slate-500">
                  更新于 {liveStatus.last_synced_at.replace('T', ' ').slice(0, 16)}
                </span>
              )}
              <button
                type="button"
                disabled={refreshingStatus}
                onClick={handleRefreshVehicle}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-300 transition hover:bg-slate-800 hover:text-white disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${refreshingStatus ? 'animate-spin' : ''}`} />
                刷新车况
              </button>
            </div>
          </div>

          {/* Bottom Row: Lock/Door/Window, Cabin Temp/AC, 4-Wheel Tyre Pressure, Defender & Drain */}
          <div className="flex flex-wrap items-center gap-2 border-t border-slate-800/80 pt-3 text-xs">
            {liveStatus.locked !== null && (
              <span
                className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 ${
                  liveStatus.locked && liveStatus.all_doors_closed !== false && liveStatus.all_windows_closed !== false
                    ? 'bg-slate-950/70 text-slate-300'
                    : 'bg-amber-950/60 text-amber-300 ring-1 ring-amber-500/40'
                }`}
              >
                {liveStatus.locked ? <Lock className="h-3 w-3 text-emerald-400" /> : <Unlock className="h-3 w-3 text-amber-400" />}
                {liveStatus.locked ? '已锁车' : '未锁车'}
                {liveStatus.all_doors_closed === false
                  ? ' · 车门未关'
                  : liveStatus.all_windows_closed === false
                    ? ' · 车窗未关'
                    : ' · 门窗全关'}
              </span>
            )}

            {(liveStatus.inside_temp !== null || liveStatus.outside_temp !== null) && (
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-950/70 px-2.5 py-1 text-slate-300">
                <Thermometer className="h-3 w-3 text-orange-400" />
                {liveStatus.inside_temp !== null && `车内 ${liveStatus.inside_temp}℃`}
                {liveStatus.inside_temp !== null && liveStatus.outside_temp !== null && ' / '}
                {liveStatus.outside_temp !== null && `车外 ${liveStatus.outside_temp}℃`}
                {liveStatus.ac_on !== null && (
                  <span className={liveStatus.ac_on ? 'text-cyan-300' : 'text-slate-500'}>
                    · 空调{liveStatus.ac_on ? '开启' : '关闭'}
                  </span>
                )}
              </span>
            )}

            {liveStatus.tyre_fl !== null && (
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-950/70 px-2.5 py-1 text-slate-300">
                <Gauge className="h-3 w-3 text-indigo-400" />
                胎压
                {[
                  ['左前', liveStatus.tyre_fl],
                  ['右前', liveStatus.tyre_fr],
                  ['左后', liveStatus.tyre_rl],
                  ['右后', liveStatus.tyre_rr],
                ].map(([label, val]) => {
                  const num = val as number | null;
                  const low = num !== null && num < 2.3;
                  return (
                    <span key={label as string} className={low ? 'font-semibold text-amber-300' : 'text-slate-200'}>
                      {label} {num !== null ? num.toFixed(1) : '-'}
                    </span>
                  );
                })}
                <span className="text-slate-500">bar</span>
              </span>
            )}

            {liveStatus.defender_mode !== null && (
              <span className="inline-flex items-center gap-1 rounded-lg bg-slate-950/70 px-2.5 py-1 text-slate-300">
                <Shield className={`h-3 w-3 ${liveStatus.defender_mode ? 'text-cyan-400' : 'text-slate-500'}`} />
                守卫{liveStatus.defender_mode ? '开启' : '关闭'}
              </span>
            )}

            {liveStatus.vampire_drain_pct_per_day !== null && (
              <span className="inline-flex items-center gap-1 rounded-lg bg-slate-950/70 px-2.5 py-1 text-slate-300">
                静置掉电 <strong className="text-slate-100">{liveStatus.vampire_drain_pct_per_day}%/天</strong>
              </span>
            )}
          </div>
        </div>
      )}

      {/* 2. Section Header & Month Range Selector (Directly above the stats it controls) */}
      <div className="space-y-3">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg font-semibold tracking-tight text-white">用车成本与能耗统计</h2>
            <p className="text-xs text-slate-400">
              按自然月核算每公里成本、加电费用、行驶里程与百公里电耗
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {(
              [
                ['1m', '本月'],
                ['3m', '近 3 个月'],
                ['6m', '近 6 个月'],
                ['all', '全部'],
                ['custom', '指定月份'],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                onClick={() => setPreset(key)}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                  preset === key
                    ? 'bg-cyan-500 text-slate-950 shadow-sm'
                    : 'bg-slate-900 text-slate-300 ring-1 ring-slate-800 hover:bg-slate-800'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        {preset === 'custom' && (
          <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-3 text-sm">
            <span className="text-slate-400">选择月份区间：</span>
            <select
              value={startMonth}
              onChange={(e) => {
                const val = e.target.value;
                setStartMonth(val);
                if (val > endMonth) setEndMonth(val);
              }}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-slate-200"
            >
              {(availableMonths ?? [currentYm]).map((ym) => (
                <option key={ym} value={ym}>
                  {ym}
                </option>
              ))}
            </select>
            <span className="text-slate-500">至</span>
            <select
              value={endMonth}
              onChange={(e) => {
                const val = e.target.value;
                setEndMonth(val);
                if (val < startMonth) setStartMonth(val);
              }}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-slate-200"
            >
              {(availableMonths ?? [currentYm]).map((ym) => (
                <option key={ym} value={ym}>
                  {ym}
                </option>
              ))}
            </select>
            <span className="text-xs text-slate-500">（起止选同一个月即可查看单月数据）</span>
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 p-4 text-sm text-rose-200">
          加载失败：{error}
        </div>
      )}

      {loading && !summary ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-32 animate-pulse rounded-2xl bg-slate-900/70" />
          ))}
        </div>
      ) : summary ? (
        <>
          {/* KPI Cards (Click to switch chart below) */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <button
              type="button"
              onClick={() => setActiveMetric('cost_per_km')}
              className={`rounded-2xl border p-5 text-left transition ${
                activeMetric === 'cost_per_km'
                  ? 'border-cyan-400/70 bg-gradient-to-br from-cyan-950/60 to-slate-900 ring-1 ring-cyan-400/40'
                  : 'border-slate-800 bg-slate-900/80 hover:border-slate-700 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center justify-between text-cyan-300">
                <span className="text-sm font-medium">单位公里成本</span>
                <TrendingDown className="h-5 w-5" />
              </div>
              <div className="mt-3 flex items-baseline gap-1.5">
                <span className="text-3xl font-bold text-white">
                  {summary.original_cost_per_km !== null ? `¥${summary.original_cost_per_km.toFixed(3)}` : '--'}
                </span>
                <span className="text-xs text-slate-400">/ km</span>
              </div>
              <p className="mt-2 flex items-center justify-between text-xs text-slate-400">
                <span>按区间费用与行驶里程核算</span>
                {activeMetric === 'cost_per_km' && <span className="text-cyan-300">查看趋势中</span>}
              </p>
            </button>

            <button
              type="button"
              onClick={() => setActiveMetric('total_amount')}
              className={`rounded-2xl border p-5 text-left transition ${
                activeMetric === 'total_amount'
                  ? 'border-amber-400/70 bg-gradient-to-br from-amber-950/50 to-slate-900 ring-1 ring-amber-400/40'
                  : 'border-slate-800 bg-slate-900/80 hover:border-slate-700 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center justify-between text-amber-300">
                <span className="text-sm font-medium">换电 / 加电总费用</span>
                <Coins className="h-5 w-5" />
              </div>
              <div className="mt-3 flex items-baseline gap-1.5">
                <span className="text-3xl font-bold text-white">
                  ¥{summary.total_original_amount.toFixed(2)}
                </span>
              </div>
              <p className="mt-2 flex items-center justify-between text-xs text-slate-400">
                <span>
                  共 <span className="text-amber-300">{summary.order_count}</span> 次
                  {avgOrderAmount !== null ? ` · 均次 ¥${avgOrderAmount.toFixed(2)}` : ''}
                </span>
                {activeMetric === 'total_amount' && <span className="text-amber-300">查看趋势中</span>}
              </p>
            </button>

            <button
              type="button"
              onClick={() => setActiveMetric('distance_km')}
              className={`rounded-2xl border p-5 text-left transition ${
                activeMetric === 'distance_km'
                  ? 'border-indigo-400/70 bg-gradient-to-br from-indigo-950/60 to-slate-900 ring-1 ring-indigo-400/40'
                  : 'border-slate-800 bg-slate-900/80 hover:border-slate-700 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center justify-between text-indigo-300">
                <span className="text-sm font-medium">区间行驶里程</span>
                <Gauge className="h-5 w-5" />
              </div>
              <div className="mt-3 flex items-baseline gap-1.5">
                <span className="text-3xl font-bold text-white">
                  {summary.total_distance_km.toLocaleString()}
                </span>
                <span className="text-xs text-slate-400">km</span>
              </div>
              <p className="mt-2 flex items-center justify-between text-xs text-slate-400">
                <span>
                  {summary.start_odometer_km !== null && summary.end_odometer_km !== null
                    ? `${summary.start_odometer_km.toLocaleString()} → ${summary.end_odometer_km.toLocaleString()} km`
                    : '暂无里程记录'}
                </span>
                {activeMetric === 'distance_km' && <span className="text-indigo-300">查看趋势中</span>}
              </p>
            </button>

            <button
              type="button"
              onClick={() => setActiveMetric('energy_per_100km')}
              className={`rounded-2xl border p-5 text-left transition ${
                activeMetric === 'energy_per_100km'
                  ? 'border-emerald-400/70 bg-gradient-to-br from-emerald-950/60 to-slate-900 ring-1 ring-emerald-400/40'
                  : 'border-slate-800 bg-slate-900/80 hover:border-slate-700 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center justify-between text-emerald-300">
                <span className="text-sm font-medium">百公里电耗</span>
                <BatteryCharging className="h-5 w-5" />
              </div>
              <div className="mt-3 flex items-baseline gap-1.5">
                <span className="text-3xl font-bold text-white">
                  {summary.avg_kwh_per_100km !== null ? summary.avg_kwh_per_100km.toFixed(1) : '--'}
                </span>
                <span className="text-xs text-slate-400">kWh/100km</span>
              </div>
              <p className="mt-2 flex items-center justify-between text-xs text-slate-400">
                <span>
                  {summary.total_energy_kwh > 0 ? `累计耗电 ${summary.total_energy_kwh} kWh` : '当月月报待生成'}
                </span>
                {activeMetric === 'energy_per_100km' && <span className="text-emerald-300">查看趋势中</span>}
              </p>
            </button>
          </div>

          {/* Linked Monthly Trend Chart */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <h2 className="text-base font-semibold text-white">{meta.title}</h2>
                <p className="text-xs text-slate-400">{meta.subtitle}（点击上方任意指标卡片切换）</p>
              </div>
              {activeMetric === 'energy_per_100km' &&
                energyTrend.length > 0 &&
                missingReportMonths.length > 0 && (
                  <span className="inline-flex shrink-0 items-center rounded-lg border border-slate-700/80 bg-slate-950/70 px-2.5 py-1 text-xs text-slate-400">
                    {missingReportMonths.join('、')} 月报尚未生成，已自动跳过
                  </span>
                )}
            </div>

            {monthlyTrend.length === 0 ? (
              <div className="flex h-72 items-center justify-center text-sm text-slate-500">
                当前时间范围内暂无换电与里程数据
              </div>
            ) : activeMetric === 'energy_per_100km' && energyTrend.length === 0 ? (
              <div className="flex h-72 flex-col items-center justify-center gap-3 text-center">
                <p className="text-sm font-medium text-slate-200">
                  {missingReportMonths.join('、')} 月度电耗报告尚未生成
                </p>
                <p className="max-w-md text-xs text-slate-400">
                  蔚来月度用车报告仅在自然月完结后生成，可切换至更宽时间区间查看近期电耗与气温趋势
                </p>
                <div className="mt-1 flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setPreset('3m')}
                    className="rounded-lg bg-cyan-500/20 px-3 py-1.5 text-xs font-medium text-cyan-300 ring-1 ring-cyan-500/40 transition hover:bg-cyan-500/30"
                  >
                    查看近 3 个月
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreset('all')}
                    className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:bg-slate-700 hover:text-white"
                  >
                    查看全部月份
                  </button>
                </div>
              </div>
            ) : activeMetric === 'energy_per_100km' ? (
              <div className={`h-72 ${energyLayout.containerClassName}`}>
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={energyTrend} margin={energyLayout.margin}>
                    <CartesianGrid {...DARK_GRID_PROPS} />
                    <XAxis dataKey="month" {...DARK_X_AXIS_PROPS} />
                    <YAxis
                      {...DARK_Y_AXIS_PROPS}
                      yAxisId="left"
                      stroke={meta.color}
                      unit={meta.unit}
                      domain={[0, 'auto']}
                      padding={{ top: 28 }}
                    />
                    <YAxis
                      {...DARK_Y_AXIS_PROPS}
                      yAxisId="right"
                      orientation="right"
                      stroke="#fb923c"
                      unit="℃"
                      padding={{ top: 16, bottom: 16 }}
                    />
                    <Tooltip
                      cursor={DARK_COMBO_CURSOR}
                      formatter={(val, name, item) => {
                        if (typeof val !== 'number') return ['--', String(name)];
                        if (name === '平均气温') return [`${val.toFixed(1)}℃`, '月均车外气温'];
                        const p = item?.payload as { energy_kwh?: number } | undefined;
                        const extra = p?.energy_kwh && p.energy_kwh > 0 ? `（总耗电 ${p.energy_kwh} kWh）` : '';
                        return [`${meta.formatValue(val)}${extra}`, meta.label];
                      }}
                      contentStyle={DARK_TOOLTIP_CONTENT_STYLE}
                    />
                    <Legend />
                    <Bar
                      yAxisId="left"
                      dataKey={meta.dataKey}
                      name={meta.label}
                      fill={meta.color}
                      maxBarSize={energyLayout.maxBarSize}
                      radius={[8, 8, 0, 0]}
                      animationDuration={350}
                    >
                      {energyLayout.showBarLabels && (
                        <LabelList
                          dataKey={meta.dataKey}
                          position="insideTop"
                          offset={10}
                          fill="#022c22"
                          fontSize={11}
                          fontWeight={700}
                          formatter={(val: unknown) =>
                            typeof val === 'number' ? meta.formatBarLabel(val) : ''
                          }
                        />
                      )}
                    </Bar>
                    <Line
                      yAxisId="right"
                      type="monotone"
                      dataKey="avg_outside_temp"
                      name="平均气温"
                      stroke="#fb923c"
                      strokeWidth={2.5}
                      dot={{ r: 4, fill: '#fb923c', stroke: '#0f172a', strokeWidth: 2 }}
                      activeDot={{ r: 6 }}
                      connectNulls
                      animationDuration={350}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className={`h-72 ${metricLayout.containerClassName}`}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={monthlyTrend} margin={metricLayout.margin}>
                    <CartesianGrid {...DARK_GRID_PROPS} />
                    <XAxis dataKey="month" {...DARK_X_AXIS_PROPS} />
                    <YAxis
                      {...DARK_Y_AXIS_PROPS}
                      unit={meta.unit}
                      domain={[0, 'auto']}
                      padding={{ top: 24 }}
                    />
                    <Tooltip
                      cursor={DARK_BAR_CURSOR}
                      formatter={(val) =>
                        typeof val === 'number' ? [meta.formatValue(val), meta.label] : ['--', meta.label]
                      }
                      contentStyle={DARK_TOOLTIP_CONTENT_STYLE}
                    />
                    <Bar
                      dataKey={meta.dataKey}
                      name={meta.label}
                      fill={meta.color}
                      maxBarSize={metricLayout.maxBarSize}
                      radius={[8, 8, 0, 0]}
                      animationDuration={350}
                    >
                      {metricLayout.showBarLabels && (
                        <LabelList
                          dataKey={meta.dataKey}
                          position="top"
                          offset={8}
                          fill="#cbd5e1"
                          fontSize={11}
                          fontWeight={500}
                          formatter={(val: unknown) =>
                            typeof val === 'number' ? meta.formatBarLabel(val) : ''
                          }
                        />
                      )}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </>
      ) : null}
    </div>
  );
}
