import { useEffect, useRef, useState } from 'react';
import { Download, Plus, Trash2, Upload } from 'lucide-react';
import { api } from '../api/client';
import type { SwapOrder } from '../types/api';

export function OrdersPage() {
  const [orders, setOrders] = useState<SwapOrder[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [notice, setNotice] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  const [stationName, setStationName] = useState('蔚来换电站 | 上海金桥太茂站');
  const [swappedAt, setSwappedAt] = useState(() => new Date().toISOString().slice(0, 16));
  const [energyKwh, setEnergyKwh] = useState('50');
  const [odometerKm, setOdometerKm] = useState('18900');
  const [elecFee, setElecFee] = useState('22.00');
  const [servFee, setServFee] = useState('12.00');
  const [discount, setDiscount] = useState('0');
  const [notes, setNotes] = useState('');

  async function loadOrders() {
    const list = await api.listOrders();
    setOrders(list);
  }

  useEffect(() => {
    loadOrders();
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    await api.createOrder({
      station_name: stationName,
      swapped_at: `${swappedAt}:00`,
      energy_kwh: Number(energyKwh),
      odometer_km: odometerKm ? Number(odometerKm) : undefined,
      electricity_fee: Number(elecFee),
      service_fee: Number(servFee),
      discount_amount: Number(discount),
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
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">换电订单账本</h1>
          <p className="mt-1 text-sm text-slate-400">
            按 order_no 幂等管理全部换电记录，支持手动记账与 CSV 批量导入
          </p>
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
          <div>
            <label className="mb-1 block text-xs text-slate-400">换电券 / 积分抵扣 (元)</label>
            <input
              type="number"
              step="0.01"
              value={discount}
              onChange={(e) => setDiscount(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>
          <div className="sm:col-span-2 lg:col-span-3">
            <label className="mb-1 block text-xs text-slate-400">备注</label>
            <input
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="例如：谷电换电 / 使用月度免费券"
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
              <th className="px-4 py-3 text-right">电量</th>
              <th className="px-4 py-3 text-right">总里程</th>
              <th className="px-4 py-3 text-right">原价 (单价)</th>
              <th className="px-4 py-3 text-right">抵扣</th>
              <th className="px-4 py-3 text-right">实付 (单价)</th>
              <th className="px-4 py-3">备注</th>
              <th className="px-4 py-3 text-center">操作</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {orders.map((o) => (
              <tr key={o.id} className="hover:bg-slate-800/40">
                <td className="whitespace-nowrap px-4 py-3 text-slate-300">
                  {o.swapped_at.replace('T', ' ').slice(0, 16)}
                </td>
                <td className="px-4 py-3 font-medium text-white">{o.station_name_snapshot}</td>
                <td className="px-4 py-3 text-right text-slate-300">{o.energy_kwh} kWh</td>
                <td className="px-4 py-3 text-right text-slate-400">
                  {o.odometer_km ? `${o.odometer_km.toLocaleString()} km` : '--'}
                </td>
                <td className="px-4 py-3 text-right text-amber-300">
                  ¥{o.original_amount.toFixed(2)}{' '}
                  <span className="text-xs text-slate-500">({o.unit_original_price.toFixed(2)})</span>
                </td>
                <td className="px-4 py-3 text-right text-emerald-400">
                  {o.discount_amount > 0 ? `-¥${o.discount_amount.toFixed(2)}` : '--'}
                </td>
                <td className="px-4 py-3 text-right font-semibold text-cyan-300">
                  ¥{o.actual_amount.toFixed(2)}{' '}
                  <span className="text-xs font-normal text-slate-500">({o.unit_actual_price.toFixed(2)})</span>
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
            {orders.length === 0 && (
              <tr>
                <td colSpan={9} className="px-4 py-10 text-center text-slate-500">
                  暂无换电记录，点击右上角「手动记一笔」或「导入 CSV」，或在同步页加载演示数据
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
