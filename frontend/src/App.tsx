import { useState } from 'react';
import { BarChart3, BatteryCharging, Navigation, RefreshCw } from 'lucide-react';
import { DashboardPage } from './pages/DashboardPage';
import { DrivesPage } from './pages/DrivesPage';
import { OrdersPage } from './pages/OrdersPage';
import { SyncPage } from './pages/SyncPage';

type NavKey = 'dashboard' | 'drives' | 'orders' | 'sync';

const NAV_ITEMS: { key: NavKey; label: string; icon: typeof BarChart3 }[] = [
  { key: 'dashboard', label: '用车总览', icon: BarChart3 },
  { key: 'drives', label: '智驾与行程', icon: Navigation },
  { key: 'orders', label: '换电与账本', icon: BatteryCharging },
  { key: 'sync', label: '数据同步', icon: RefreshCw },
];

export function App() {
  const [page, setPage] = useState<NavKey>('dashboard');

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5">
            <img
              src="/favicon.svg"
              alt="nio-mate logo"
              className="h-8 w-8 rounded-xl shadow-sm"
            />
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
        {page === 'drives' && <DrivesPage />}
        {page === 'orders' && <OrdersPage />}
        {page === 'sync' && <SyncPage />}
      </main>
    </div>
  );
}

export default App;
