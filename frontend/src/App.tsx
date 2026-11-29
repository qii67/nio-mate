import { useState } from 'react';
import { BarChart3, BatteryCharging, ListOrdered, RefreshCw } from 'lucide-react';
import { DashboardPage } from './pages/DashboardPage';
import { OrdersPage } from './pages/OrdersPage';
import { StationsPage } from './pages/StationsPage';
import { SyncPage } from './pages/SyncPage';

type NavKey = 'dashboard' | 'stations' | 'orders' | 'sync';

const NAV_ITEMS: { key: NavKey; label: string; icon: typeof BarChart3 }[] = [
  { key: 'dashboard', label: '单位公里成本', icon: BarChart3 },
  { key: 'stations', label: '换电站比价', icon: BatteryCharging },
  { key: 'orders', label: '换电账本', icon: ListOrdered },
  { key: 'sync', label: '数据同步', icon: RefreshCw },
];

export function App() {
  const [page, setPage] = useState<NavKey>('dashboard');

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 to-blue-600 font-bold text-slate-950">
              N
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-white">nio-mate</span>
              <span className="ml-2 hidden rounded-md bg-slate-800 px-1.5 py-0.5 text-[11px] text-cyan-300 sm:inline">
                Self-Hosted
              </span>
            </div>
          </div>

          <nav className="flex items-center gap-1">
            {NAV_ITEMS.map(({ key, label, icon: Icon }) => (
              <button
                key={key}
                onClick={() => setPage(key)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                  page === key
                    ? 'bg-slate-800 text-cyan-300'
                    : 'text-slate-400 hover:bg-slate-900 hover:text-slate-200'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span className="hidden sm:inline">{label}</span>
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {page === 'dashboard' && <DashboardPage />}
        {page === 'stations' && <StationsPage />}
        {page === 'orders' && <OrdersPage />}
        {page === 'sync' && <SyncPage />}
      </main>
    </div>
  );
}

export default App;
