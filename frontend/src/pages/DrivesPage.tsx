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
import { Compass, Gauge, MapPin, Navigation, ShieldCheck, X } from 'lucide-react';
import { api } from '../api/client';
import type { MonthlyNopPoint, NopDrivingResponse, TripsSummaryResponse } from '../types/api';
import {
  DARK_COMBO_CURSOR,
  DARK_GRID_PROPS,
  DARK_TOOLTIP_CONTENT_STYLE,
  DARK_X_AXIS_PROPS,
  DARK_Y_AXIS_PROPS,
  formatKmLabel,
  getMonthlyBarChartLayout,
} from '../utils/chartLayout';

type SubView = 'nop' | 'trips';

function NopChartTooltip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: Array<{ payload?: MonthlyNopPoint }>;
}) {
  const point = active ? payload?.[0]?.payload : undefined;
  if (!point) return null;
  const hasSplit = point.nop_freeway_mileage + point.nop_urban_mileage > 0;

  return (
    <div
      style={DARK_TOOLTIP_CONTENT_STYLE}
      className="min-w-44 border px-3.5 py-2.5 text-xs shadow-lg"
    >
      <div className="mb-1.5 font-semibold text-white">{point.month}</div>
      <div className="space-y-1">
        <div className="flex items-center justify-between gap-4">
          <span className="text-slate-400">NOP+ 智驾里程</span>
          <span className="font-semibold text-cyan-300">
            {point.nop_mileage.toLocaleString()} km
          </span>
        </div>
        <div className="flex items-center justify-between gap-4">
          <span className="text-slate-400">智驾占比</span>
          <span className="font-semibold text-violet-300">{point.nop_ratio_pct}%</span>
        </div>
        <div className="flex items-center justify-between gap-4">
          <span className="text-slate-400">当月总里程</span>
          <span className="text-slate-200">{point.total_mileage.toLocaleString()} km</span>
        </div>
      </div>
      {hasSplit && (
        <div className="mt-2 space-y-1 border-t border-slate-800 pt-2">
          <div className="flex items-center justify-between gap-4">
            <span className="text-slate-400">高速领航</span>
            <span className="text-slate-200">{point.nop_freeway_mileage.toLocaleString()} km</span>
          </div>
          <div className="flex items-center justify-between gap-4">
            <span className="text-slate-400">城区领航</span>
            <span className="text-slate-200">{point.nop_urban_mileage.toLocaleString()} km</span>
          </div>
        </div>
      )}
    </div>
  );
}

export function DrivesPage() {
  const [subView, setSubView] = useState<SubView>('nop');
  const [nopData, setNopData] = useState<NopDrivingResponse | null>(null);
  const [tripsData, setTripsData] = useState<TripsSummaryResponse | null>(null);

  // Trip filters
  const [selectedMonth, setSelectedMonth] = useState('');
  const [selectedCity, setSelectedCity] = useState('');
  const [longTripOnly, setLongTripOnly] = useState(false);

  useEffect(() => {
    api
      .getNopAndDriving({})
      .then(setNopData)
      .catch(() => {});
  }, []);

  useEffect(() => {
    api
      .getTrips({
        month: selectedMonth || undefined,
        city: selectedCity || undefined,
        min_distance_km: longTripOnly ? 50 : 0,
        limit: 120,
      })
      .then(setTripsData)
      .catch(() => {});
  }, [selectedMonth, selectedCity, longTripOnly]);

  const nopLayout = getMonthlyBarChartLayout(nopData?.monthly.length ?? 0, true);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">智驾与行程足迹</h1>
          <p className="mt-1 text-sm text-slate-400">
            NOP+ 领航辅助里程与驾驶行为分析，以及已点亮城市与单次行程账本
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-800 bg-slate-900 p-1">
          <button
            onClick={() => setSubView('nop')}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition ${
              subView === 'nop' ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
            }`}
          >
            智驾与驾驶行为
          </button>
          <button
            onClick={() => setSubView('trips')}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition ${
              subView === 'trips' ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
            }`}
          >
            行程与城市足迹
          </button>
        </div>
      </div>

      {subView === 'nop' ? (
        nopData && nopData.monthly.length > 0 ? (
          <div className="space-y-5">
            {/* NOP KPI Cards */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="rounded-2xl border border-cyan-500/30 bg-gradient-to-br from-cyan-950/50 to-slate-900 p-5">
                <div className="flex items-center justify-between text-cyan-300">
                  <span className="text-sm font-medium">NOP+ 累计智驾里程</span>
                  <Navigation className="h-5 w-5" />
                </div>
                <div className="mt-3 flex items-baseline gap-1.5">
                  <span className="text-3xl font-bold text-white">
                    {nopData.total_nop_mileage.toLocaleString()}
                  </span>
                  <span className="text-xs text-slate-400">km</span>
                </div>
                <p className="mt-2 text-xs text-slate-400">
                  占总里程 <span className="font-semibold text-cyan-300">{nopData.nop_ratio_pct}%</span>（累计行驶{' '}
                  {nopData.total_mileage.toLocaleString()} km）
                </p>
              </div>

              <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
                <div className="flex items-center justify-between text-emerald-300">
                  <span className="text-sm font-medium">零接管行程</span>
                  <ShieldCheck className="h-5 w-5" />
                </div>
                <div className="mt-3 flex items-baseline gap-1.5">
                  <span className="text-3xl font-bold text-white">{nopData.zero_touch_trips}</span>
                  <span className="text-xs text-slate-400">次</span>
                </div>
                <p className="mt-2 text-xs text-slate-400">
                  覆盖 {nopData.monthly.length} 个已完结月度报告
                </p>
              </div>

              <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
                <div className="flex items-center justify-between text-amber-300">
                  <span className="text-sm font-medium">急加减速 / 急转弯</span>
                  <Gauge className="h-5 w-5" />
                </div>
                <div className="mt-3 flex items-baseline gap-1.5">
                  <span className="text-3xl font-bold text-white">{nopData.rapid_events_total}</span>
                  <span className="text-xs text-slate-400">次</span>
                </div>
                <p className="mt-2 text-xs text-slate-400">
                  平均每千公里{' '}
                  {nopData.total_mileage > 0
                    ? ((nopData.rapid_events_total / nopData.total_mileage) * 1000).toFixed(1)
                    : '--'}{' '}
                  次
                </p>
              </div>
            </div>

            {/* Monthly NOP+ Mileage & Ratio Combo Chart */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-white">月度 NOP+ 智驾里程与占比</h2>
                <p className="text-xs text-slate-400">
                  柱状展示每月领航辅助总里程，折线展示智驾占比（悬停可查看有拆分月份的高速 / 城区明细）
                </p>
              </div>
              <div className={`h-72 ${nopLayout.containerClassName}`}>
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={nopData.monthly} margin={nopLayout.margin}>
                    <CartesianGrid {...DARK_GRID_PROPS} />
                    <XAxis dataKey="month" {...DARK_X_AXIS_PROPS} />
                    <YAxis
                      {...DARK_Y_AXIS_PROPS}
                      yAxisId="left"
                      stroke="#06b6d4"
                      unit="km"
                      domain={[0, 'auto']}
                      padding={{ top: 24 }}
                    />
                    <YAxis
                      {...DARK_Y_AXIS_PROPS}
                      yAxisId="right"
                      orientation="right"
                      stroke="#a78bfa"
                      unit="%"
                      domain={[
                        0,
                        (dataMax: number) =>
                          Math.min(100, Math.ceil(Math.max(dataMax * 1.15, 20) / 20) * 20),
                      ]}
                      padding={{ top: 12 }}
                    />
                    <Tooltip cursor={DARK_COMBO_CURSOR} content={<NopChartTooltip />} />
                    <Legend />
                    <Bar
                      yAxisId="left"
                      dataKey="nop_mileage"
                      name="NOP+ 智驾里程 (km)"
                      fill="#06b6d4"
                      maxBarSize={nopLayout.maxBarSize}
                      radius={[8, 8, 0, 0]}
                      animationDuration={350}
                    >
                      {nopLayout.showBarLabels && (
                        <LabelList
                          dataKey="nop_mileage"
                          position="top"
                          offset={8}
                          fill="#a5f3fc"
                          fontSize={11}
                          fontWeight={500}
                          formatter={(val: unknown) =>
                            typeof val === 'number' ? formatKmLabel(val) : ''
                          }
                        />
                      )}
                    </Bar>
                    <Line
                      yAxisId="right"
                      type="monotone"
                      dataKey="nop_ratio_pct"
                      name="智驾占比 (%)"
                      stroke="#a78bfa"
                      strokeWidth={2.5}
                      dot={{ r: 3.5, fill: '#a78bfa', stroke: '#0f172a', strokeWidth: 2 }}
                      activeDot={{ r: 5.5 }}
                      animationDuration={350}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Driving Smoothness Chart */}
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="mb-4">
                <h2 className="text-base font-semibold text-white">月度驾驶平顺度（急加速 / 急减速 / 急转弯）</h2>
                <p className="text-xs text-slate-400">越低表示驾驶越平稳省电</p>
              </div>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={nopData.monthly} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="month" stroke="#94a3b8" fontSize={12} />
                    <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                    <Tooltip contentStyle={DARK_TOOLTIP_CONTENT_STYLE} />
                    <Legend />
                    <Bar dataKey="rapid_acceleration" name="急加速" fill="#f59e0b" maxBarSize={18} radius={[4, 4, 0, 0]} />
                    <Bar dataKey="rapid_deceleration" name="急减速" fill="#fb7185" maxBarSize={18} radius={[4, 4, 0, 0]} />
                    <Bar dataKey="rapid_swerve" name="急转弯" fill="#a78bfa" maxBarSize={18} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        ) : (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-10 text-center text-sm text-slate-400">
            暂无月度智驾报告数据，请在「数据同步」页导入包含行程的 HAR 文件
          </div>
        )
      ) : (
        <div className="space-y-5">
          {/* Visited Cities */}
          {tripsData && tripsData.cities.length > 0 && (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Compass className="h-4 w-4 text-cyan-400" />
                  <h2 className="text-sm font-semibold text-white">
                    已点亮城市足迹（{tripsData.total_cities} 座城市 · 共 {tripsData.total_trips} 次行程）
                  </h2>
                </div>
                {selectedCity && (
                  <button
                    onClick={() => setSelectedCity('')}
                    className="inline-flex items-center gap-1 rounded-full bg-cyan-500/20 px-2.5 py-0.5 text-xs text-cyan-300"
                  >
                    {selectedCity}
                    <X className="h-3 w-3" />
                  </button>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                {tripsData.cities.map((c) => {
                  const active = selectedCity === c.city;
                  return (
                    <button
                      key={c.city}
                      type="button"
                      onClick={() => setSelectedCity(active ? '' : c.city)}
                      className={`inline-flex items-center gap-2 rounded-xl border px-3 py-2 text-xs transition ${
                        active
                          ? 'border-cyan-400/70 bg-cyan-500/20 text-cyan-200'
                          : 'border-slate-800 bg-slate-950/70 text-slate-300 hover:border-slate-700 hover:bg-slate-800/70'
                      }`}
                    >
                      <MapPin className="h-3.5 w-3.5 text-cyan-400" />
                      <span className="font-semibold text-white">{c.city}</span>
                      <span className="text-slate-400">{c.trip_count}次</span>
                      <span className="text-slate-500">{c.total_km}km</span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {/* Trip Filters */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 p-4 text-sm">
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-slate-400">筛选行程：</span>
              <select
                value={selectedMonth}
                onChange={(e) => setSelectedMonth(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200"
              >
                <option value="">全部月份</option>
                {(tripsData?.available_months || []).map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>

              <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={longTripOnly}
                  onChange={(e) => setLongTripOnly(e.target.checked)}
                  className="rounded accent-cyan-500"
                />
                仅看长途（≥ 50 km）
              </label>
            </div>
            <span className="text-xs text-slate-500">
              当前展示 {tripsData?.trips.length ?? 0} 条记录
            </span>
          </div>

          {/* Trip Table */}
          <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 bg-slate-900 text-xs text-slate-400">
                <tr>
                  <th className="px-4 py-3">出发时间</th>
                  <th className="px-4 py-3">起点 → 终点</th>
                  <th className="px-4 py-3 text-right">里程</th>
                  <th className="px-4 py-3 text-right">耗时</th>
                  <th className="px-4 py-3 text-right">均速 / 极速</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {(tripsData?.trips || []).map((t) => (
                  <tr key={t.id} className="hover:bg-slate-800/40">
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-300">
                      {t.start_time.replace('T', ' ').slice(0, 16)}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <div className="font-medium text-white">
                        {t.start_city && t.end_city && t.start_city !== t.end_city
                          ? `${t.start_city} → ${t.end_city}`
                          : t.end_city || t.start_city || '--'}
                      </div>
                      <div className="mt-0.5 max-w-md truncate text-slate-500">
                        {t.start_address || '--'} → {t.end_address || '--'}
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right font-semibold text-cyan-300">
                      {t.distance_km.toFixed(1)} km
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right text-slate-300">
                      {t.duration_min > 0 ? `${Math.round(t.duration_min)} 分钟` : '--'}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right text-xs text-slate-400">
                      {t.avg_speed.toFixed(0)} / {t.max_speed.toFixed(0)} km/h
                    </td>
                  </tr>
                ))}
                {(!tripsData || tripsData.trips.length === 0) && (
                  <tr>
                    <td colSpan={5} className="px-4 py-10 text-center text-slate-500">
                      暂无符合条件的行程记录
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
