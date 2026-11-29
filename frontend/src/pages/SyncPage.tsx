import { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Database,
  FileUp,
  RefreshCw,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import type { SyncConfig, SyncLog } from '../types/api';

export function SyncPage() {
  const [config, setConfig] = useState<SyncConfig | null>(null);
  const [logs, setLogs] = useState<SyncLog[]>([]);
  const [notice, setNotice] = useState('');
  const harRef = useRef<HTMLInputElement>(null);

  const [vehicleUrl, setVehicleUrl] = useState('');
  const [vehicleToken, setVehicleToken] = useState('');
  const [orderUrl, setOrderUrl] = useState('');
  const [orderToken, setOrderToken] = useState('');
  const [pollDay, setPollDay] = useState(30);
  const [pollNight, setPollNight] = useState(60);
  const [enabled, setEnabled] = useState(false);

  async function loadAll() {
    const [cfg, logList] = await Promise.all([api.getSyncConfig(), api.listSyncLogs()]);
    setConfig(cfg);
    setLogs(logList);
    setPollDay(cfg.poll_day_minutes);
    setPollNight(cfg.poll_night_minutes);
    setEnabled(cfg.enabled);
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleSaveConfig(e: React.FormEvent) {
    e.preventDefault();
    const payload: Record<string, unknown> = {
      poll_day_minutes: pollDay,
      poll_night_minutes: pollNight,
      enabled,
    };
    if (vehicleUrl.trim()) payload.vehicle_api_url = vehicleUrl.trim();
    if (vehicleToken.trim()) payload.vehicle_access_token = vehicleToken.trim();
    if (orderUrl.trim()) payload.order_api_url = orderUrl.trim();
    if (orderToken.trim()) payload.order_access_token = orderToken.trim();

    await api.updateSyncConfig(payload);
    setVehicleUrl('');
    setVehicleToken('');
    setOrderUrl('');
    setOrderToken('');
    setNotice('同步配置已安全保存（敏感凭证仅存本地 DB，界面已脱敏）。');
    await loadAll();
  }

  async function handleHarUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const res = await api.importHar(file);
    setNotice(res.message);
    e.target.value = '';
    await loadAll();
  }

  async function handleTrigger(type: 'vehicle' | 'orders') {
    const log = type === 'vehicle' ? await api.triggerVehicleSync() : await api.triggerOrdersSync();
    setNotice(`[${log.status}] ${log.message}`);
    await loadAll();
  }

  async function handleSeedDemo() {
    await api.seedDemo();
    setNotice('已重置并加载 90 天 NIO ES6 演示数据！');
    await loadAll();
  }

  async function handleClearDemo() {
    if (!confirm('确认清空全部车辆、换电站、分时电价和换电订单数据吗？（同步配置不受影响）')) return;
    await api.clearDemo();
    setNotice('已清空所有业务数据，你可以开始录入或同步真实数据。');
    await loadAll();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">NIO 数据同步与管理</h1>
        <p className="mt-1 text-sm text-slate-400">
          支持上传 Reqable / Charles 导出的 .har 文件自动提取凭证，或手动配置蔚来私有 API 只读重放
        </p>
      </div>

      {notice && (
        <div className="rounded-xl border border-cyan-500/40 bg-cyan-950/40 px-4 py-3 text-sm text-cyan-200">
          {notice}
        </div>
      )}

      {/* HAR Quick Import + Demo Data */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2 text-cyan-300">
            <FileUp className="h-5 w-5" />
            <h2 className="font-semibold text-white">一键导入 .har 抓包文件（推荐）</h2>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-slate-400">
            在手机抓包刷新蔚来 App「爱车」与「换电订单」页后导出 .har 文件。系统仅在内存中提取{' '}
            <code className="text-cyan-300">icar.nio.com</code> 与订单接口 URL 及 Bearer Token，解析后立即丢弃原始文件。
          </p>
          <div className="mt-4 flex items-center gap-3">
            <button
              onClick={() => harRef.current?.click()}
              className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
            >
              选择 .har 文件自动配置
            </button>
            <input ref={harRef} type="file" accept=".har,.json" onChange={handleHarUpload} className="hidden" />
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2 text-amber-300">
            <Database className="h-5 w-5" />
            <h2 className="font-semibold text-white">演示数据管理</h2>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-slate-400">
            首次体验可一键加载 90 天 NIO ES6 演示数据（含 5 座换电站峰平谷电价与 18 笔含券换电账单）；准备导入自己真实数据时，可一键清空。
          </p>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              onClick={handleSeedDemo}
              className="rounded-lg bg-slate-800 px-4 py-2 text-xs font-medium text-white hover:bg-slate-700"
            >
              重置并加载演示数据
            </button>
            <button
              onClick={handleClearDemo}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-2 text-xs font-medium text-rose-300 hover:bg-rose-950/60"
            >
              <Trash2 className="h-3.5 w-3.5" />
              清空全部业务数据
            </button>
          </div>
        </div>
      </div>

      {/* Security Warning */}
      <div className="flex items-start gap-3 rounded-xl border border-amber-500/30 bg-amber-950/20 p-4 text-xs text-amber-200/90">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
        <div>
          <span className="font-semibold text-amber-300">安全提示：</span>
          Bearer Token 等同于你的蔚来 App 登录凭证。nio-mate 仅做只读查询，请务必仅部署在个人电脑或内网 NAS 上，切勿公网裸奔暴露。
        </div>
      </div>

      {/* Manual Config Form */}
      <form
        onSubmit={handleSaveConfig}
        className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold text-white">NIO 私有接口重放配置</h2>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => handleTrigger('vehicle')}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              立即拉取车况里程
            </button>
            <button
              type="button"
              onClick={() => handleTrigger('orders')}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              立即拉取换电订单
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs text-slate-400">
              车辆状态 API 完整 URL（含 sign）{' '}
              {config?.vehicle_api_url_masked && (
                <span className="text-emerald-400">已配置: {config.vehicle_api_url_masked}</span>
              )}
            </label>
            <input
              value={vehicleUrl}
              onChange={(e) => setVehicleUrl(e.target.value)}
              placeholder="https://icar.nio.com/api/2/rvs/vehicle/.../status?...&sign=..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">
              Authorization Bearer Token{' '}
              {config?.has_vehicle_token && <span className="text-emerald-400">（已安全存储）</span>}
            </label>
            <input
              type="password"
              value={vehicleToken}
              onChange={(e) => setVehicleToken(e.target.value)}
              placeholder="粘贴 Bearer Token（留空则保持原配置不变）"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">
              换电订单 API 完整 URL{' '}
              {config?.order_api_url_masked && (
                <span className="text-emerald-400">已配置: {config.order_api_url_masked}</span>
              )}
            </label>
            <input
              value={orderUrl}
              onChange={(e) => setOrderUrl(e.target.value)}
              placeholder="https://gateway-front-external.nio.com/..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">
              订单接口 Token（留空默认复用车辆 Token）{' '}
              {config?.has_order_token && <span className="text-emerald-400">（已配置）</span>}
            </label>
            <input
              type="password"
              value={orderToken}
              onChange={(e) => setOrderToken(e.target.value)}
              placeholder="可选"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-slate-800 pt-4">
          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={enabled}
                onChange={(e) => setEnabled(e.target.checked)}
                className="accent-cyan-500"
              />
              启用后台自动定时同步
            </label>
            <label className="flex items-center gap-1.5">
              白天间隔(分)
              <input
                type="number"
                min={5}
                value={pollDay}
                onChange={(e) => setPollDay(Number(e.target.value))}
                className="w-16 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-white"
              />
            </label>
            <label className="flex items-center gap-1.5">
              夜间间隔(分)
              <input
                type="number"
                min={10}
                value={pollNight}
                onChange={(e) => setPollNight(Number(e.target.value))}
                className="w-16 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-white"
              />
            </label>
          </div>
          <button
            type="submit"
            className="rounded-lg bg-cyan-500 px-5 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
          >
            保存配置
          </button>
        </div>
      </form>

      {/* Sync Logs */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
        <h2 className="mb-3 font-semibold text-white">最近同步日志</h2>
        <div className="space-y-2">
          {logs.map((log) => (
            <div
              key={log.id}
              className="flex flex-col gap-1 rounded-xl border border-slate-800/80 bg-slate-950/60 px-3.5 py-2.5 text-xs sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="flex items-center gap-2">
                {log.status === 'success' ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                ) : (
                  <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
                )}
                <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] text-slate-300">
                  {log.sync_type}
                </span>
                {log.error_code && (
                  <span className="rounded bg-rose-950 px-1.5 py-0.5 text-[11px] text-rose-300">
                    {log.error_code}
                  </span>
                )}
                <span className="text-slate-200">{log.message}</span>
              </div>
              <span className="whitespace-nowrap text-slate-500">
                {log.created_at.replace('T', ' ').slice(0, 19)}
              </span>
            </div>
          ))}
          {logs.length === 0 && <div className="text-xs text-slate-500">暂无同步记录</div>}
        </div>
      </div>
    </div>
  );
}
