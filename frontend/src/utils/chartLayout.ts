export interface MonthlyChartLayout {
  containerClassName: string;
  maxBarSize: number;
  showBarLabels: boolean;
  margin: {
    top: number;
    right: number;
    left: number;
    bottom: number;
  };
}

export const DARK_TOOLTIP_CONTENT_STYLE = {
  backgroundColor: '#0f172a',
  borderColor: '#334155',
  borderRadius: '0.75rem',
  color: '#f8fafc',
} as const;

export const DARK_BAR_CURSOR = {
  fill: 'rgba(148, 163, 184, 0.08)',
  radius: 6,
} as const;

export const DARK_COMBO_CURSOR = {
  stroke: 'rgba(148, 163, 184, 0.35)',
  strokeWidth: 1,
  strokeDasharray: '4 4',
} as const;

export const DARK_GRID_PROPS = {
  strokeDasharray: '3 3',
  stroke: '#1e293b',
  vertical: false,
} as const;

export const DARK_X_AXIS_PROPS = {
  stroke: '#94a3b8',
  fontSize: 12,
  tickLine: false,
  axisLine: { stroke: '#334155' },
} as const;

export const DARK_Y_AXIS_PROPS = {
  stroke: '#94a3b8',
  fontSize: 12,
  tickLine: false,
  axisLine: false,
} as const;

export function formatCostPerKmLabel(val: number): string {
  return `¥${val.toFixed(3)}`;
}

export function formatYuanLabel(val: number): string {
  return `¥${Math.round(val)}`;
}

export function formatKmLabel(val: number): string {
  return `${Math.round(val)} km`;
}

export function formatEnergyLabel(val: number): string {
  return val.toFixed(1);
}

export function getMonthlyBarChartLayout(count: number, hasRightAxis = false): MonthlyChartLayout {
  const showBarLabels = count > 0 && count <= 6;

  let containerClassName = 'w-full';
  if (count <= 1) {
    containerClassName = 'mx-auto w-full max-w-md';
  } else if (count === 2) {
    containerClassName = 'mx-auto w-full max-w-xl';
  } else if (count === 3) {
    containerClassName = 'mx-auto w-full max-w-2xl';
  }

  return {
    containerClassName,
    maxBarSize: 44,
    showBarLabels,
    margin: {
      top: showBarLabels ? 24 : 12,
      right: hasRightAxis ? 12 : 16,
      left: 0,
      bottom: 0,
    },
  };
}
