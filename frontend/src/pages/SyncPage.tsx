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
import type { SyncConfig, SyncLog, VehicleLiveStatus } from '../types/api';

export function SyncPage() {
  const [config, setConfig] = useState<SyncConfig | null>(null);
  const [logs, setLogs] = useState<SyncLog[]>([]);
  const [liveStatus, setLiveStatus] = useState<VehicleLiveStatus | null>(null);
  const [notice, setNotice] = useState('');
  const [pendingDangerAction, setPendingDangerAction] = useState<'seed' | 'clear' | null>(null);
  const [dangerBusy, setDangerBusy] = useState(false);
  const harRef = useRef<HTMLInputElement>(null);

  const [vehicleUrl, setVehicleUrl] = useState('');
  const [vehicleToken, setVehicleToken] = useState('');
  const [orderUrl, setOrderUrl] = useState('');
  const [orderToken, setOrderToken] = useState('');
  const [pollDay, setPollDay] = useState(60);
  const [pollNight, setPollNight] = useState(120);
  const [enabled, setEnabled] = useState(false);

  async function loadAll() {
    const [cfg, logList, st] = await Promise.all([
      api.getSyncConfig(),
      api.listSyncLogs(),
      api.getVehicleStatus(),
    ]);
    setConfig(cfg);
    setLogs(logList);
    setLiveStatus(st);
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

  async function executeDangerAction() {
    if (!pendingDangerAction) return;
    setDangerBusy(true);
    try {
      if (pendingDangerAction === 'seed') {
        await api.seedDemo();
        setNotice('已重置现有业务数据并加载 90 天 NIO 演示数据。');
      } else {
        await api.clearDemo();
        setNotice('已清空所有业务数据，你可以重新导入 HAR 或同步真实数据。');
      }
      setPendingDangerAction(null);
      await loadAll();
    } finally {
      setDangerBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">NIO 数据同步与管理</h1>
        <p className="mt-1 text-sm text-slate-400">
          支持上传 Reqable / Charles 导出的 .har 文件自动提取凭证，或手动配置蔚来私有 API 只读重放
        </p>
      </div>

      {/* Prominent Security & Privacy Notice at the very top */}
      <div className="rounded-2xl border-2 border-amber-500/50 bg-gradient-to-r from-amber-950/60 via-rose-950/30 to-slate-900/90 p-5 shadow-lg shadow-amber-950/20">
        <div className="flex items-start gap-3.5">
          <div className="rounded-xl bg-amber-500/20 p-2.5 text-amber-300 ring-1 ring-amber-400/40">
            <ShieldAlert className="h-6 w-6" />
          </div>
          <div className="space-y-2 text-xs leading-relaxed text-amber-100/90">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-bold text-amber-300">重要安全与隐私提示（使用前必读）</h2>
              <span className="rounded-full bg-amber-500/20 px-2 py-0.5 text-[11px] font-medium text-amber-200">
                仅限个人本地 / 内网自托管
              </span>
            </div>
            <ul className="list-disc space-y-1 pl-4 text-amber-100/85">
              <li>
                <strong className="text-white">Bearer Token 等同于你的蔚来 App 登录凭证</strong>
                ：nio-mate 仅做只读查询，但切勿将本服务直接暴露到公网。
              </li>
              <li>
                <strong className="text-white">HAR 文件仅内存解析，用完请立即删除</strong>
                ：上传的 <code className="rounded bg-slate-950/70 px-1 text-amber-200">.har</code> 不会落盘保存，导入成功后请务必立刻删除你电脑下载目录中的原始抓包文件。
              </li>
              <li>
                <strong className="text-white">本地数据库妥善保管</strong>
                ：凭证与用车数据存储在本地 <code className="rounded bg-slate-950/70 px-1 text-amber-200">data/nio_mate.db</code>，请勿分享给他人或提交到 Git 仓库。
              </li>
              <li>
                <strong className="text-white">低频控频防风控</strong>
                ：历史行程与月报已持久化缓存，不再重复拉取；日常车况轮询建议保持低频（白天 ≥ 60 分钟 / 夜间 ≥ 120 分钟）。
              </li>
            </ul>
          </div>
        </div>
      </div>

      {notice && (
        <div className="rounded-xl border border-cyan-500/40 bg-cyan-950/40 px-4 py-3 text-sm text-cyan-200">
          {notice}
        </div>
      )}

      {liveStatus && (
        <div className="grid grid-cols-2 gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 p-4 text-xs sm:grid-cols-4">
          <div>
            <div className="text-slate-400">本地缓存行程</div>
            <div className="mt-1 text-base font-semibold text-white">
              {liveStatus.cached_journey_months} 个月 · {liveStatus.total_trips} 笔
            </div>
          </div>
          <div>
            <div className="text-slate-400">已缓存月度报告</div>
            <div className="mt-1 text-base font-semibold text-emerald-300">
              {liveStatus.cached_report_months} 个月（不再重复请求）
            </div>
          </div>
          <div>
            <div className="text-slate-400">已同步换电订单</div>
            <div className="mt-1 text-base font-semibold text-cyan-300">
              {liveStatus.total_orders} 笔（增量拉取）
            </div>
          </div>
          <div>
            <div className="text-slate-400">车况轮询频率</div>
            <div className="mt-1 text-base font-semibold text-slate-200">
              白天 {pollDay}m / 夜间 {pollNight}m
            </div>
          </div>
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
            在手机抓包刷新蔚来 App「爱车」「行程」与「服务订单」页后导出 .har 文件。系统仅在内存中提取{' '}
            <code className="text-cyan-300">icar.nio.com</code> 与订单/行程接口配置及数据，解析后立即丢弃原始文件。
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
            <h2 className="font-semibold text-white">演示数据与重置管理</h2>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-slate-400">
            默认启动为空库，不会自动写入演示数据。如需体验演示数据或重置当前业务数据，请使用下方高危操作（均需二次确认）。
          </p>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              onClick={() => setPendingDangerAction('seed')}
              className="rounded-lg border border-amber-500/40 bg-amber-950/30 px-4 py-2 text-xs font-medium text-amber-200 hover:bg-amber-950/60"
            >
              重置并加载演示数据
            </button>
            <button
              onClick={() => setPendingDangerAction('clear')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-2 text-xs font-medium text-rose-300 hover:bg-rose-950/60"
            >
              <Trash2 className="h-3.5 w-3.5" />
              清空全部业务数据
            </button>
          </div>
        </div>
      </div>

      {/* Double-Confirmation Modal for Destructive Actions */}
      {pendingDangerAction && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md space-y-4 rounded-2xl border border-rose-500/40 bg-slate-900 p-6 shadow-2xl">
            <div className="flex items-start gap-3">
              <div className="rounded-xl bg-rose-500/20 p-2 text-rose-300">
                <ShieldAlert className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-white">
                  {pendingDangerAction === 'seed' ? '确认重置并加载演示数据？' : '确认清空全部业务数据？'}
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                  {pendingDangerAction === 'seed'
                    ? '此操作会先清空你当前已同步的全部真实车辆档案、换电订单、历史行程与智驾月报，再写入 90 天模拟演示数据（不可撤销；同步接口配置会保留）。'
                    : '此操作会永久清空全部车辆档案、换电订单、历史行程与智驾月报数据（不可撤销；同步接口配置会保留）。'}
                </p>
              </div>
            </div>
            <div className="flex items-center justify-end gap-2.5 pt-2">
              <button
                type="button"
                disabled={dangerBusy}
                onClick={() => setPendingDangerAction(null)}
                className="rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700"
              >
                取消
              </button>
              <button
                type="button"
                disabled={dangerBusy}
                onClick={executeDangerAction}
                className="rounded-lg bg-rose-500 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-400 disabled:opacity-50"
              >
                {dangerBusy
                  ? '处理中...'
                  : pendingDangerAction === 'seed'
                    ? '确认重置并加载演示'
                    : '确认永久清空'}
              </button>
            </div>
          </div>
        </div>
      )}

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
