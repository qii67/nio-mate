import { useEffect, useState } from 'react';
import { Award, Clock, Plus, Star, Zap } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import type {
  StationHistoryComparisonResponse,
  StationTariffComparisonResponse,
  SwapStation,
} from '../types/api';

type TabMode = 'history' | 'tariff';

const HOUR_PRESETS = [
  { label: '全天 (00-24)', start: 0, end: 24 },
  { label: '夜间谷电 (22-06)', start: 22, end: 6 },
  { label: '早间 (06-10)', start: 6, end: 10 },
  { label: '白天 (10-18)', start: 10, end: 18 },
  { label: '晚间 (18-22)', start: 18, end: 22 },
];

const TARIFF_PRESETS = [
  { label: '夜间谷电 22:00-06:00', start: '22:00', end: '06:00' },
  { label: '早间平电 06:00-10:00', start: '06:00', end: '10:00' },
  { label: '午间峰电 10:00-15:00', start: '10:00', end: '15:00' },
  { label: '晚高峰 18:00-22:00', start: '18:00', end: '22:00' },
];

export function StationsPage() {
  const [tab, setTab] = useState<TabMode>('history');

  // History comparison state
  const [startHour, setStartHour] = useState(0);
  const [endHour, setEndHour] = useState(24);
  const [basis, setBasis] = useState<'original' | 'actual'>('original');
  const [historyData, setHistoryData] = useState<StationHistoryComparisonResponse | null>(null);

  // Tariff planning state
  const [targetStart, setTargetStart] = useState('22:00');
  const [targetEnd, setTargetEnd] = useState('06:00');
  const [estimatedKwh, setEstimatedKwh] = useState(50);
  const [favoriteOnly, setFavoriteOnly] = useState(false);
  const [tariffData, setTariffData] = useState<StationTariffComparisonResponse | null>(null);
  const [stations, setStations] = useState<SwapStation[]>([]);

  // Quick add tariff form
  const [showAddTariff, setShowAddTariff] = useState(false);
  const [selectedStationId, setSelectedStationId] = useState<number>(0);
  const [periodName, setPeriodName] = useState('谷电');
  const [ruleStart, setRuleStart] = useState('23:00');
  const [ruleEnd, setRuleEnd] = useState('07:00');
  const [elecPrice, setElecPrice] = useState('0.40');
  const [servPrice, setServPrice] = useState('0.20');

  async function loadHistory() {
    const res = await api.getCheapestStationsHistory({
      start_hour: startHour,
      end_hour: endHour,
      basis,
    });
    setHistoryData(res);
  }

  async function loadTariffs() {
    const [res, list] = await Promise.all([
      api.getCheapestStationsTariffs({
        target_start: targetStart,
        target_end: targetEnd,
        estimated_kwh: estimatedKwh,
        favorite_only: favoriteOnly,
      }),
      api.listStations(),
    ]);
    setTariffData(res);
    setStations(list);
    if (list.length > 0 && selectedStationId === 0) {
      setSelectedStationId(list[0].id);
    }
  }

  useEffect(() => {
    if (tab === 'history') loadHistory();
  }, [tab, startHour, endHour, basis]);

  useEffect(() => {
    if (tab === 'tariff') loadTariffs();
  }, [tab, targetStart, targetEnd, estimatedKwh, favoriteOnly]);

  async function handleAddTariff(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedStationId) return;
    await api.addTariffRule(selectedStationId, {
      period_name: periodName,
      start_time: ruleStart,
      end_time: ruleEnd,
      electricity_price: Number(elecPrice),
      service_price: Number(servPrice),
    });
    setShowAddTariff(false);
    await loadTariffs();
  }

  async function handleToggleFavorite(stId: number, current: boolean) {
    await api.toggleStationFavorite(stId, !current);
    await loadTariffs();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">换电站比价排行</h1>
          <p className="mt-1 text-sm text-slate-400">
            找出指定时间段内换电单价最便宜的换电站，支持「历史实测」与「分时电价规划」双视角
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-800 bg-slate-900 p-1">
          <button
            onClick={() => setTab('history')}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition ${
              tab === 'history' ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
            }`}
          >
            历史实测比价
          </button>
          <button
            onClick={() => setTab('tariff')}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition ${
              tab === 'tariff' ? 'bg-cyan-500 text-slate-950' : 'text-slate-300 hover:text-white'
            }`}
          >
            分时电价规划
          </button>
        </div>
      </div>

      {tab === 'history' ? (
        <div className="space-y-5">
          {/* Filters */}
          <div className="flex flex-col gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 p-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex flex-wrap items-center gap-2">
              <Clock className="h-4 w-4 text-cyan-400" />
              <span className="text-sm text-slate-300">时段筛选：</span>
              {HOUR_PRESETS.map((p) => {
                const active = startHour === p.start && endHour === p.end;
                return (
                  <button
                    key={p.label}
                    onClick={() => {
                      setStartHour(p.start);
                      setEndHour(p.end);
                    }}
                    className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                      active
                        ? 'bg-cyan-500/20 text-cyan-300 ring-1 ring-cyan-500/50'
                        : 'bg-slate-800/80 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {p.label}
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-2 text-sm">
              <span className="text-slate-400">排序口径：</span>
              <button
                onClick={() => setBasis('original')}
                className={`rounded-lg px-3 py-1 text-xs font-medium ${
                  basis === 'original' ? 'bg-amber-500 text-slate-950' : 'bg-slate-800 text-slate-300'
                }`}
              >
                按原价单度电
              </button>
              <button
                onClick={() => setBasis('actual')}
                className={`rounded-lg px-3 py-1 text-xs font-medium ${
                  basis === 'actual' ? 'bg-emerald-500 text-slate-950' : 'bg-slate-800 text-slate-300'
                }`}
              >
                按实付单度电
              </button>
            </div>
          </div>

          {/* Winner Banner */}
          {historyData?.cheapest && (
            <div className="rounded-2xl border border-emerald-500/40 bg-gradient-to-r from-emerald-950/60 via-slate-900 to-slate-900 p-5">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-start gap-3">
                  <div className="rounded-xl bg-emerald-500/20 p-2.5 text-emerald-300">
                    <Award className="h-6 w-6" />
                  </div>
                  <div>
                    <div className="text-xs font-medium uppercase tracking-wider text-emerald-400">
                      当前时段最便宜换电站（历史实测）
                    </div>
                    <div className="mt-0.5 text-lg font-bold text-white">
                      {historyData.cheapest.station_name}
                    </div>
                    <div className="mt-1 text-xs text-slate-400">
                      共换电 {historyData.cheapest.order_count} 次 · 累计 {historyData.cheapest.total_energy_kwh} kWh
                    </div>
                  </div>
                </div>
                <div className="flex gap-6">
                  <div>
                    <div className="text-xs text-slate-400">原价均价</div>
                    <div className="text-2xl font-bold text-amber-300">
                      ¥{historyData.cheapest.avg_original_price_per_kwh.toFixed(3)}
                      <span className="text-xs font-normal text-slate-400">/度</span>
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-slate-400">实付均价</div>
                    <div className="text-2xl font-bold text-emerald-300">
                      ¥{historyData.cheapest.avg_actual_price_per_kwh.toFixed(3)}
                      <span className="text-xs font-normal text-slate-400">/度</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Chart & Table */}
          {historyData && historyData.stations.length > 0 ? (
            <>
              <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
                <h2 className="mb-4 text-sm font-semibold text-slate-200">各换电站单度电均价对比（元/kWh）</h2>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={historyData.stations}
                      layout="vertical"
                      margin={{ top: 5, right: 24, left: 20, bottom: 5 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis type="number" stroke="#94a3b8" fontSize={12} unit="元" />
                      <YAxis
                        type="category"
                        dataKey="station_name"
                        width={180}
                        stroke="#cbd5e1"
                        fontSize={11}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0f172a',
                          borderColor: '#334155',
                          borderRadius: '0.75rem',
                        }}
                      />
                      <Bar
                        dataKey={basis === 'original' ? 'avg_original_price_per_kwh' : 'avg_actual_price_per_kwh'}
                        name={basis === 'original' ? '原价均价 (元/kWh)' : '实付均价 (元/kWh)'}
                        fill={basis === 'original' ? '#f59e0b' : '#10b981'}
                        radius={[0, 6, 6, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-800 bg-slate-900 text-xs text-slate-400">
                    <tr>
                      <th className="px-4 py-3">排名</th>
                      <th className="px-4 py-3">换电站</th>
                      <th className="px-4 py-3 text-right">次数</th>
                      <th className="px-4 py-3 text-right">原价单度电</th>
                      <th className="px-4 py-3 text-right">实付单度电</th>
                      <th className="px-4 py-3 text-right">单次原价均值</th>
                      <th className="px-4 py-3 text-right">单次实付均值</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {historyData.stations.map((st, idx) => (
                      <tr key={st.station_name} className="hover:bg-slate-800/40">
                        <td className="px-4 py-3 font-semibold text-slate-300">#{idx + 1}</td>
                        <td className="px-4 py-3 font-medium text-white">{st.station_name}</td>
                        <td className="px-4 py-3 text-right text-slate-300">{st.order_count}</td>
                        <td className="px-4 py-3 text-right font-semibold text-amber-300">
                          ¥{st.avg_original_price_per_kwh.toFixed(3)}
                        </td>
                        <td className="px-4 py-3 text-right font-semibold text-emerald-300">
                          ¥{st.avg_actual_price_per_kwh.toFixed(3)}
                        </td>
                        <td className="px-4 py-3 text-right text-slate-300">
                          ¥{st.avg_order_original_amount.toFixed(2)}
                        </td>
                        <td className="px-4 py-3 text-right text-slate-300">
                          ¥{st.avg_order_actual_amount.toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          ) : (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-10 text-center text-sm text-slate-400">
              所选时段内暂无历史换电记录，可以切换为「全天」查看
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-5">
          {/* Tariff Controls */}
          <div className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <Zap className="h-4 w-4 text-cyan-400" />
                <span className="text-sm text-slate-300">计划换电时段：</span>
                {TARIFF_PRESETS.map((p) => {
                  const active = targetStart === p.start && targetEnd === p.end;
                  return (
                    <button
                      key={p.label}
                      onClick={() => {
                        setTargetStart(p.start);
                        setTargetEnd(p.end);
                      }}
                      className={`rounded-lg px-2.5 py-1 text-xs font-medium ${
                        active
                          ? 'bg-cyan-500/20 text-cyan-300 ring-1 ring-cyan-500/50'
                          : 'bg-slate-800 text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {p.label}
                    </button>
                  );
                })}
              </div>

              <button
                onClick={() => setShowAddTariff((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-cyan-300 hover:bg-slate-700"
              >
                <Plus className="h-3.5 w-3.5" />
                添加分时电价规则
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-6 text-sm">
              <div className="flex items-center gap-2">
                <span className="text-slate-400">自定义时段：</span>
                <input
                  type="time"
                  value={targetStart}
                  onChange={(e) => setTargetStart(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200"
                />
                <span className="text-slate-500">-</span>
                <input
                  type="time"
                  value={targetEnd === '24:00' ? '23:59' : targetEnd}
                  onChange={(e) => setTargetEnd(e.target.value)}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200"
                />
              </div>

              <div className="flex items-center gap-3">
                <span className="text-slate-400">预计换入电量：</span>
                <input
                  type="range"
                  min={20}
                  max={100}
                  step={5}
                  value={estimatedKwh}
                  onChange={(e) => setEstimatedKwh(Number(e.target.value))}
                  className="accent-cyan-500"
                />
                <span className="w-16 font-semibold text-cyan-300">{estimatedKwh} kWh</span>
              </div>

              <label className="flex cursor-pointer items-center gap-2 text-slate-300">
                <input
                  type="checkbox"
                  checked={favoriteOnly}
                  onChange={(e) => setFavoriteOnly(e.target.checked)}
                  className="rounded accent-cyan-500"
                />
                仅看收藏常用站
              </label>
            </div>

            {showAddTariff && (
              <form
                onSubmit={handleAddTariff}
                className="grid grid-cols-1 gap-3 border-t border-slate-800 pt-4 sm:grid-cols-6"
              >
                <select
                  value={selectedStationId}
                  onChange={(e) => setSelectedStationId(Number(e.target.value))}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm text-slate-200 sm:col-span-2"
                >
                  {stations.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
                <input
                  value={periodName}
                  onChange={(e) => setPeriodName(e.target.value)}
                  placeholder="时段名(谷电/峰电)"
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-sm text-slate-200"
                />
                <div className="flex items-center gap-1">
                  <input
                    value={ruleStart}
                    onChange={(e) => setRuleStart(e.target.value)}
                    placeholder="23:00"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-200"
                  />
                  <span className="text-slate-500">-</span>
                  <input
                    value={ruleEnd}
                    onChange={(e) => setRuleEnd(e.target.value)}
                    placeholder="07:00"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-200"
                  />
                </div>
                <div className="flex items-center gap-1">
                  <input
                    type="number"
                    step="0.01"
                    value={elecPrice}
                    onChange={(e) => setElecPrice(e.target.value)}
                    placeholder="电费"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-200"
                  />
                  <input
                    type="number"
                    step="0.01"
                    value={servPrice}
                    onChange={(e) => setServPrice(e.target.value)}
                    placeholder="服务费"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2 py-1.5 text-sm text-slate-200"
                  />
                </div>
                <button
                  type="submit"
                  className="rounded-lg bg-cyan-500 px-3 py-1.5 text-sm font-medium text-slate-950 hover:bg-cyan-400"
                >
                  保存规则
                </button>
              </form>
            )}
          </div>

          {/* Cheapest Tariff Winner */}
          {tariffData?.cheapest && (
            <div className="rounded-2xl border border-cyan-500/40 bg-gradient-to-r from-cyan-950/60 via-slate-900 to-slate-900 p-5">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="text-xs font-medium text-cyan-400">
                    {tariffData.target_start}–{tariffData.target_end} 最划算换电站推荐
                  </div>
                  <div className="mt-1 text-lg font-bold text-white">{tariffData.cheapest.station_name}</div>
                  <div className="mt-1 text-xs text-slate-400">
                    命中时段：{tariffData.cheapest.matched_period_name} ({tariffData.cheapest.matched_time_range}) ·{' '}
                    电费 ¥{tariffData.cheapest.electricity_price} + 服务费 ¥{tariffData.cheapest.service_price}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-2xl font-bold text-cyan-300">
                    ¥{tariffData.cheapest.total_price.toFixed(3)}
                    <span className="text-xs font-normal text-slate-400">/kWh</span>
                  </div>
                  <div className="text-xs text-emerald-400">
                    换 {tariffData.estimated_kwh} 度预计 ¥{tariffData.cheapest.estimated_swap_cost.toFixed(2)}（比最贵站省 ¥
                    {tariffData.cheapest.savings_vs_most_expensive.toFixed(2)}）
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Tariff Table */}
          <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 bg-slate-900 text-xs text-slate-400">
                <tr>
                  <th className="px-4 py-3">排名</th>
                  <th className="px-4 py-3">换电站</th>
                  <th className="px-4 py-3">命中时段</th>
                  <th className="px-4 py-3 text-right">电费</th>
                  <th className="px-4 py-3 text-right">服务费</th>
                  <th className="px-4 py-3 text-right">合计单价</th>
                  <th className="px-4 py-3 text-right">预估单次 ({estimatedKwh}度)</th>
                  <th className="px-4 py-3 text-center">收藏</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {tariffData?.stations.map((st, idx) => (
                  <tr key={st.station_id} className="hover:bg-slate-800/40">
                    <td className="px-4 py-3 font-semibold text-slate-300">#{idx + 1}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-white">{st.station_name}</div>
                      <div className="text-xs text-slate-500">
                        {st.city} {st.district} · {st.generation}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-300">
                      <span className="rounded bg-slate-800 px-2 py-0.5 text-xs">
                        {st.matched_period_name} {st.matched_time_range}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right text-slate-300">¥{st.electricity_price.toFixed(2)}</td>
                    <td className="px-4 py-3 text-right text-slate-300">¥{st.service_price.toFixed(2)}</td>
                    <td className="px-4 py-3 text-right font-bold text-cyan-300">¥{st.total_price.toFixed(3)}</td>
                    <td className="px-4 py-3 text-right font-semibold text-white">
                      ¥{st.estimated_swap_cost.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-center">
                      <button
                        onClick={() => handleToggleFavorite(st.station_id, st.is_favorite)}
                        className="text-slate-500 hover:text-amber-400"
                        title="切换常用收藏"
                      >
                        <Star
                          className={`mx-auto h-4 w-4 ${
                            st.is_favorite ? 'fill-amber-400 text-amber-400' : ''
                          }`}
                        />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
