import { useEffect, useRef, useState } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Clock, Download, MapPin, Plus, Trash2, Upload, X } from 'lucide-react';
import { api } from '../api/client';
import type { SwapHabitsResponse, SwapOrder } from '../types/api';
import {
  DARK_BAR_CURSOR,
  DARK_GRID_PROPS,
  DARK_TOOLTIP_CONTENT_STYLE,
  DARK_X_AXIS_PROPS,
  DARK_Y_AXIS_PROPS,
} from '../utils/chartLayout';

export function OrdersPage() {
  const [orders, setOrders] = useState<SwapOrder[]>([]);
  const [habits, setHabits] = useState<SwapHabitsResponse | null>(null);
  const [stationFilter, setStationFilter] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [notice, setNotice] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  const [stationName, setStationName] = useState('蔚来换电站 | 杭州钱塘下沙诚亿');
  const [swappedAt, setSwappedAt] = useState(() => new Date().toISOString().slice(0, 16));
  const [energyKwh, setEnergyKwh] = useState('50');
  const [odometerKm, setOdometerKm] = useState('20440');
  const [elecFee, setElecFee] = useState('22.00');
  const [servFee, setServFee] = useState('12.00');
  const [notes, setNotes] = useState('');

  async function loadOrders() {
    const [list, hb] = await Promise.all([api.listOrders(), api.getSwapHabits()]);
    setOrders(list);
    setHabits(hb);
  }

  useEffect(() => {
    loadOrders();
  }, []);

  const displayedOrders = stationFilter
    ? orders.filter((o) => o.station_name_snapshot === stationFilter)
    : orders;

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    await api.createOrder({
      station_name: stationName,
      swapped_at: `${swappedAt}:00`,
      energy_kwh: Number(energyKwh),
      odometer_km: odometerKm ? Number(odometerKm) : undefined,
      electricity_fee: Number(elecFee),
      service_fee: Number(servFee),
      discount_amount: 0,
      notes,
    });
    setShowForm(false);
    setNotice('已新增换电记录！');
    await loadOrders();
  }

  async function handleDelete(id: number) {
    if (!confirm('确认删除这条换电记录吗？')) return;
    await api.deleteOrder(id);
    await loadOrders();
  }

  async function handleCsvUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const res = await api.importCsv(file);
    setNotice(
      `CSV 导入完成：新增 ${res.imported} 条，更新 ${res.updated} 条，跳过 ${res.skipped} 条` +
        (res.errors.length ? `（${res.errors[0]}）` : '')
    );
    e.target.value = '';
    await loadOrders();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">换电分析与账本</h1>
        <p className="mt-1 text-sm text-slate-400">
          常去换电站与时段习惯洞察，结合完整换电订单账本管理
        </p>
      </div>

      {/* Swap Habits Insights */}
          {habits && habits.total_orders > 0 && (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
                <div className="mb-3 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <MapPin className="h-4 w-4 text-cyan-400" />
                    <h2 className="text-sm font-semibold text-white">常去换电站 Top 5</h2>
                  </div>
                  {habits.avg_km_per_swap !== null && (
                    <span className="rounded-md bg-slate-800 px-2 py-0.5 text-xs text-cyan-300">
                      均每 {habits.avg_km_per_swap} km 换电 1 次
                    </span>
                  )}
                </div>
                <div className="space-y-2">
                  {habits.top_stations.slice(0, 5).map((st, idx) => {
                    const active = stationFilter === st.station_name;
                    return (
                      <button
                        key={st.station_name}
                        type="button"
                        onClick={() => setStationFilter(active ? '' : st.station_name)}
                        className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs transition ${
                          active
                            ? 'bg-cyan-500/20 ring-1 ring-cyan-400/60'
                            : 'bg-slate-950/60 hover:bg-slate-800/70'
                        }`}
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <span className="w-5 font-semibold text-slate-500">#{idx + 1}</span>
                          <span className="truncate font-medium text-slate-200">{st.station_name}</span>
                        </div>
                        <div className="ml-3 flex shrink-0 items-center gap-3">
                          <span className="font-semibold text-cyan-300">{st.order_count} 次</span>
                          <span className="text-slate-400">均 ¥{st.avg_amount.toFixed(1)}</span>
                        </div>
                      </button>
                    );
                  })}
                </div>
                <p className="mt-2.5 text-[11px] text-slate-500">点击站点可筛选下方对应账单</p>
              </div>

              <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
                <div className="mb-3 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Clock className="h-4 w-4 text-amber-400" />
                    <h2 className="text-sm font-semibold text-white">24 小时换电时段分布</h2>
                  </div>
                  <span className="text-xs text-slate-400">共 {habits.total_orders} 笔</span>
                </div>
                <div className="h-48 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={habits.hourly_distribution} margin={{ top: 6, right: 8, left: -20, bottom: 0 }}>
                      <CartesianGrid {...DARK_GRID_PROPS} />
                      <XAxis {...DARK_X_AXIS_PROPS} dataKey="hour" fontSize={11} interval={2} />
                      <YAxis {...DARK_Y_AXIS_PROPS} fontSize={11} allowDecimals={false} />
                      <Tooltip
                        cursor={DARK_BAR_CURSOR}
                        formatter={(val) => [`${val} 次`, '换电次数']}
                        labelFormatter={(h) => `${String(h).padStart(2, '0')}:00 - ${String(h).padStart(2, '0')}:59`}
                        contentStyle={DARK_TOOLTIP_CONTENT_STYLE}
                      />
                      <Bar dataKey="count" fill="#f59e0b" maxBarSize={24} radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}

          {/* Ledger Action Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm text-slate-300">
              <span className="font-medium text-white">换电订单明细（{displayedOrders.length} 笔）</span>
              {stationFilter && (
                <button
                  onClick={() => setStationFilter('')}
                  className="inline-flex items-center gap-1 rounded-full bg-cyan-500/20 px-2.5 py-0.5 text-xs text-cyan-300 hover:bg-cyan-500/30"
                >
                  {stationFilter}
                  <X className="h-3 w-3" />
                </button>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <a
                href="/api/v1/orders/csv-template"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
              >
                <Download className="h-3.5 w-3.5" />
                下载 CSV 模板
              </a>
              <button
                onClick={() => fileRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
              >
                <Upload className="h-3.5 w-3.5" />
                导入 CSV
              </button>
              <input ref={fileRef} type="file" accept=".csv" onChange={handleCsvUpload} className="hidden" />
              <button
                onClick={() => setShowForm((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-3.5 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
              >
                <Plus className="h-4 w-4" />
                手动记一笔
              </button>
            </div>
          </div>

      {notice && (
        <div className="rounded-xl border border-cyan-500/40 bg-cyan-950/40 px-4 py-3 text-sm text-cyan-200">
          {notice}
        </div>
      )}

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="grid grid-cols-1 gap-4 rounded-2xl border border-slate-800 bg-slate-900/80 p-5 sm:grid-cols-2 lg:grid-cols-4"
        >
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs text-slate-400">换电站名称</label>
            <input
              required
              value={stationName}
              onChange={(e) => setStationName(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">换电时间</label>
            <input
              type="datetime-local"
              required
              value={swappedAt}
              onChange={(e) => setSwappedAt(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">换入电量 (kWh)</label>
            <input
              type="number"
              step="0.1"
              required
              value={energyKwh}
              onChange={(e) => setEnergyKwh(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">当时总里程 (km)</label>
            <input
              type="number"
              step="0.1"
              value={odometerKm}
              onChange={(e) => setOdometerKm(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">电费 (元)</label>
            <input
              type="number"
              step="0.01"
              value={elecFee}
              onChange={(e) => setElecFee(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">服务费 (元)</label>
            <input
              type="number"
              step="0.01"
              value={servFee}
              onChange={(e) => setServFee(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-3">
            <label className="mb-1 block text-xs text-slate-400">备注</label>
            <input
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="例如：夜间谷电换电"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              className="w-full rounded-lg bg-cyan-500 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
            >
              保存订单
            </button>
          </div>
        </form>
      )}

      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800 bg-slate-900 text-xs text-slate-400">
            <tr>
              <th className="px-4 py-3">时间</th>
              <th className="px-4 py-3">换电站</th>
              <th className="px-4 py-3 text-right">总里程</th>
              <th className="px-4 py-3 text-right">金额</th>
              <th className="px-4 py-3">备注</th>
              <th className="px-4 py-3 text-center">操作</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {displayedOrders.map((o) => (
              <tr key={o.id} className="hover:bg-slate-800/40">
                <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                  {o.swapped_at.replace('T', ' ').slice(0, 16)}
                </td>
                <td className="px-4 py-3 font-medium text-white">{o.station_name_snapshot}</td>
                <td className="px-4 py-3 text-right text-slate-400">
                  {o.odometer_km ? `${o.odometer_km.toLocaleString()} km` : '--'}
                </td>
                <td className="px-4 py-3 text-right font-semibold text-cyan-300">
                  ¥{o.original_amount.toFixed(2)}
                </td>
                <td className="max-w-xs truncate px-4 py-3 text-xs text-slate-400">{o.notes || '--'}</td>
                <td className="px-4 py-3 text-center">
                  <button
                    onClick={() => handleDelete(o.id)}
                    className="text-slate-500 hover:text-rose-400"
                    title="删除"
                  >
                    <Trash2 className="mx-auto h-4 w-4" />
                  </button>
                </td>
              </tr>
            ))}
            {displayedOrders.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-slate-500">
                  暂无换电记录，点击右上角「手动记一笔」或「导入 CSV」，或在同步页导入 HAR
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
