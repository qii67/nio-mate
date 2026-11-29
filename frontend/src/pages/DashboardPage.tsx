import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BatteryCharging, Coins, Gauge, PiggyBank, TrendingDown } from 'lucide-react';
import { api } from '../api/client';
import type { CostPerKmSummary } from '../types/api';

type RangePreset = '30d' | '90d' | '180d' | 'all' | 'custom';

function toIsoDate(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function DashboardPage() {
  const [preset, setPreset] = useState<RangePreset>('90d');
  const [customStart, setCustomStart] = useState('');
  const [customEnd, setCustomEnd] = useState('');
  const [summary, setSummary] = useState<CostPerKmSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError('');
      try {
        let start_date: string | undefined;
        let end_date: string | undefined;
        const now = new Date();
        if (preset === '30d' || preset === '90d' || preset === '180d') {
          const days = preset === '30d' ? 30 : preset === '90d' ? 90 : 180;
          const start = new Date(now.getTime() - days * 86400 * 1000);
          start_date = `${toIsoDate(start)}T00:00:00`;
        } else if (preset === 'custom') {
          if (customStart) start_date = `${customStart}T00:00:00`;
          if (customEnd) end_date = `${customEnd}T23:59:59`;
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
  }, [preset, customStart, customEnd]);

  const savedPercent =
    summary && summary.total_original_amount > 0
      ? ((summary.total_saved_amount / summary.total_original_amount) * 100).toFixed(1)
      : '0.0';

  return (
    <div className="space-y-6">
      {/* Header & Range Selector */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">单位公里成本总览</h1>
          <p className="mt-1 text-sm text-slate-400">
            实付金额与换电原价双口径核算，自动结合车辆总里程快照与订单里程
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {(
            [
              ['30d', '近 30 天'],
              ['90d', '近 90 天'],
              ['180d', '近半年'],
              ['all', '全部'],
              ['custom', '自定义'],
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
          <span className="text-slate-400">自定义日期：</span>
          <input
            type="date"
            value={customStart}
            onChange={(e) => setCustomStart(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-slate-200"
          />
          <span className="text-slate-500">至</span>
          <input
            type="date"
            value={customEnd}
            onChange={(e) => setCustomEnd(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-slate-200"
          />
        </div>
      )}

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
          {/* KPI Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-cyan-500/30 bg-gradient-to-br from-cyan-950/50 to-slate-900 p-5">
              <div className="flex items-center justify-between text-cyan-300">
                <span className="text-sm font-medium">实付单位公里成本</span>
                <TrendingDown className="h-5 w-5" />
              </div>
              <div className="mt-3 flex items-baseline gap-1.5">
                <span className="text-3xl font-bold text-white">
                  {summary.actual_cost_per_km !== null ? `¥${summary.actual_cost_per_km.toFixed(3)}` : '--'}
                </span>
                <span className="text-xs text-slate-400">/ km</span>
              </div>
              <p className="mt-2 text-xs text-slate-400">
                区间实付总额 <span className="text-cyan-300">¥{summary.total_actual_amount.toFixed(2)}</span>
              </p>
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
              <div className="flex items-center justify-between text-amber-300">
                <span className="text-sm font-medium">原价单位公里成本</span>
                <Coins className="h-5 w-5" />
              </div>
              <div className="mt-3 flex items-baseline gap-1.5">
                <span className="text-3xl font-bold text-white">
                  {summary.original_cost_per_km !== null ? `¥${summary.original_cost_per_km.toFixed(3)}` : '--'}
                </span>
                <span className="text-xs text-slate-400">/ km</span>
              </div>
              <p className="mt-2 text-xs text-slate-400">
                区间原价总额 <span className="text-amber-300">¥{summary.total_original_amount.toFixed(2)}</span>
              </p>
            </div>

            <div className="rounded-2xl border border-emerald-500/30 bg-gradient-to-br from-emerald-950/40 to-slate-900 p-5">
              <div className="flex items-center justify-between text-emerald-300">
                <span className="text-sm font-medium">换电券 / 权益节省</span>
                <PiggyBank className="h-5 w-5" />
              </div>
              <div className="mt-3 flex items-baseline gap-1.5">
                <span className="text-3xl font-bold text-emerald-300">
                  ¥{summary.total_saved_amount.toFixed(2)}
                </span>
              </div>
              <p className="mt-2 text-xs text-slate-400">
                相当于原价立省 <span className="text-emerald-300">{savedPercent}%</span> · 共 {summary.order_count} 次换电
              </p>
            </div>

            <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
              <div className="flex items-center justify-between text-indigo-300">
                <span className="text-sm font-medium">行驶里程 & 能耗</span>
                <Gauge className="h-5 w-5" />
              </div>
              <div className="mt-3 flex items-baseline gap-1.5">
                <span className="text-3xl font-bold text-white">
                  {summary.total_distance_km.toLocaleString()}
                </span>
                <span className="text-xs text-slate-400">km</span>
              </div>
              <p className="mt-2 text-xs text-slate-400">
                百公里电耗{' '}
                <span className="text-indigo-300">
                  {summary.avg_kwh_per_100km !== null ? `${summary.avg_kwh_per_100km} kWh` : '--'}
                </span>
                {' · '}
                {summary.total_energy_kwh} kWh
              </p>
            </div>
          </div>

          {/* Secondary Metric Strip */}
          <div className="grid grid-cols-1 gap-4 rounded-2xl border border-slate-800 bg-slate-900/50 p-4 sm:grid-cols-3">
            <div className="flex items-center gap-3">
              <BatteryCharging className="h-5 w-5 text-cyan-400" />
              <div>
                <div className="text-xs text-slate-400">平均单度电原价</div>
                <div className="text-base font-semibold text-white">
                  {summary.avg_original_price_per_kwh !== null
                    ? `¥${summary.avg_original_price_per_kwh.toFixed(3)} / kWh`
                    : '--'}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <BatteryCharging className="h-5 w-5 text-emerald-400" />
              <div>
                <div className="text-xs text-slate-400">平均单度电实付</div>
                <div className="text-base font-semibold text-emerald-300">
                  {summary.avg_actual_price_per_kwh !== null
                    ? `¥${summary.avg_actual_price_per_kwh.toFixed(3)} / kWh`
                    : '--'}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <Gauge className="h-5 w-5 text-slate-400" />
              <div>
                <div className="text-xs text-slate-400">区间总里程表读数</div>
                <div className="text-base font-semibold text-slate-200">
                  {summary.start_odometer_km !== null && summary.end_odometer_km !== null
                    ? `${summary.start_odometer_km.toLocaleString()} → ${summary.end_odometer_km.toLocaleString()} km`
                    : '暂无里程记录'}
                </div>
              </div>
            </div>
          </div>

          {/* Monthly Trend Chart */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-white">月度单位公里成本趋势（元/km）</h2>
                <p className="text-xs text-slate-400">直观对比每月原价与实付的每公里用车成本</p>
              </div>
            </div>

            {summary.monthly_trend.length === 0 ? (
              <div className="flex h-64 items-center justify-center text-sm text-slate-500">
                当前时间范围内暂无换电与里程数据
              </div>
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.monthly_trend} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="month" stroke="#94a3b8" fontSize={12} />
                    <YAxis stroke="#94a3b8" fontSize={12} unit="元" />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        borderColor: '#334155',
                        borderRadius: '0.75rem',
                        color: '#f8fafc',
                      }}
                    />
                    <Legend />
                    <Bar
                      dataKey="original_cost_per_km"
                      name="原价 (元/km)"
                      fill="#f59e0b"
                      radius={[6, 6, 0, 0]}
                    />
                    <Bar
                      dataKey="actual_cost_per_km"
                      name="实付 (元/km)"
                      fill="#06b6d4"
                      radius={[6, 6, 0, 0]}
                    />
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
