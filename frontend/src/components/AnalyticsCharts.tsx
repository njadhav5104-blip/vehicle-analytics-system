import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { AnalyticsSummary } from "../types/analytics";

interface AnalyticsChartsProps {
  summary: AnalyticsSummary | null;
  startDate: string;
  endDate: string;
  onStartDateChange: (value: string) => void;
  onEndDateChange: (value: string) => void;
  onClearDates: () => void;
}

const TYPE_COLORS: Record<string, string> = {
  car: "#22c55e",
  bus: "#38bdf8",
  truck: "#f59e0b",
  motorcycle: "#fb7185",
};

const VEHICLE_PAINT_HEX: Record<string, string> = {
  white: "#f8fafc",
  silver: "#cbd5e1",
  gray: "#64748b",
  black: "#1e293b",
  red: "#ef4444",
  blue: "#3b82f6",
  green: "#22c55e",
  yellow: "#eab308",
  brown: "#a16207",
  unknown: "#94a3b8",
};

const TOOLTIP_STYLE = {
  backgroundColor: "rgba(10, 16, 30, 0.96)",
  borderColor: "rgba(148, 163, 184, 0.25)",
  borderRadius: "10px",
  boxShadow: "0 12px 28px rgba(0, 0, 0, 0.55)",
  color: "#f8fafc",
  fontSize: "12px",
};

export function AnalyticsCharts({
  summary,
  startDate,
  endDate,
  onStartDateChange,
  onEndDateChange,
  onClearDates,
}: AnalyticsChartsProps) {
  const categoryData = ["car", "bus", "truck", "motorcycle"].map((type) => ({
    name: type.charAt(0).toUpperCase() + type.slice(1),
    key: type,
    count: summary?.by_type?.[type] ?? 0,
  }));

  const colorData = Object.entries(summary?.by_color ?? {})
    .filter(([, value]) => value > 0)
    .map(([name, value]) => ({
      name: name.charAt(0).toUpperCase() + name.slice(1),
      key: name,
      value,
    }));

  const dailyData = (summary?.daily_breakdown ?? []).map((pt) => ({
    date: pt.date,
    total: pt.total,
    car: pt.by_type?.car ?? 0,
    bus: pt.by_type?.bus ?? 0,
    truck: pt.by_type?.truck ?? 0,
    motorcycle: pt.by_type?.motorcycle ?? 0,
  }));

  return (
    <section className="charts-column">
      <div className="charts-two-col">
        <article className="panel chart-card">
          <div className="panel-header compact">
            <h3>Vehicle Categories</h3>
            <span className="panel-subtitle">Total counts by class</span>
          </div>
          <div className="chart-box">
            <ResponsiveContainer width="100%" height={224}>
              <BarChart data={categoryData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <defs>
                  <linearGradient id="gradCar" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#4ade80" stopOpacity={0.95} />
                    <stop offset="100%" stopColor="#16a34a" stopOpacity={0.75} />
                  </linearGradient>
                  <linearGradient id="gradBus" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#38bdf8" stopOpacity={0.95} />
                    <stop offset="100%" stopColor="#0284c7" stopOpacity={0.75} />
                  </linearGradient>
                  <linearGradient id="gradTruck" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#fbbf24" stopOpacity={0.95} />
                    <stop offset="100%" stopColor="#d97706" stopOpacity={0.75} />
                  </linearGradient>
                  <linearGradient id="gradMoto" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#fb7185" stopOpacity={0.95} />
                    <stop offset="100%" stopColor="#e11d48" stopOpacity={0.75} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148, 163, 184, 0.12)" vertical={false} />
                <XAxis
                  dataKey="name"
                  stroke="#94a3b8"
                  fontSize={12}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  stroke="#94a3b8"
                  fontSize={12}
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(148, 163, 184, 0.08)" }} />
                <Bar dataKey="count" radius={[7, 7, 0, 0]} maxBarSize={46}>
                  {categoryData.map((entry) => {
                    const gradMap: Record<string, string> = {
                      car: "url(#gradCar)",
                      bus: "url(#gradBus)",
                      truck: "url(#gradTruck)",
                      motorcycle: "url(#gradMoto)",
                    };
                    return <Cell key={entry.key} fill={gradMap[entry.key] ?? TYPE_COLORS[entry.key]} />;
                  })}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>

        <article className="panel chart-card">
          <div className="panel-header compact">
            <h3>Colour Distribution</h3>
            <span className="panel-subtitle">Estimated vehicle paint colours</span>
          </div>
          <div className="chart-box">
            {colorData.length === 0 ? (
              <div className="chart-empty">No colour classifications recorded yet</div>
            ) : (
              <ResponsiveContainer width="100%" height={224}>
                <PieChart>
                  <Pie
                    data={colorData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="47%"
                    innerRadius={48}
                    outerRadius={78}
                    paddingAngle={3}
                  >
                    {colorData.map((entry) => (
                      <Cell
                        key={entry.key}
                        fill={VEHICLE_PAINT_HEX[entry.key] ?? "#94a3b8"}
                        stroke="#0b1220"
                        strokeWidth={2}
                      />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={TOOLTIP_STYLE} itemStyle={{ color: "#f8fafc" }} />
                  <Legend wrapperStyle={{ fontSize: "12px", color: "#cbd5e1" }} iconType="circle" />
                </PieChart>
              </ResponsiveContainer>
            )}
          </div>
        </article>
      </div>

      <article className="panel chart-card">
        <div className="panel-header">
          <div>
            <h3>Date-Wise Traffic Analytics</h3>
            <span className="panel-subtitle">Daily crossings stacked by vehicle category</span>
          </div>
          <div className="date-filters">
            <input
              type="date"
              aria-label="Start date"
              value={startDate}
              onChange={(e) => onStartDateChange(e.target.value)}
            />
            <input
              type="date"
              aria-label="End date"
              value={endDate}
              onChange={(e) => onEndDateChange(e.target.value)}
            />
            {(startDate || endDate) && (
              <button type="button" className="btn btn-secondary btn-sm" onClick={onClearDates}>
                Clear
              </button>
            )}
          </div>
        </div>
        <div className="chart-box">
          {dailyData.length === 0 ? (
            <div className="chart-empty">No historical daily data for the selected range</div>
          ) : (
            <ResponsiveContainer width="100%" height={232}>
              <BarChart data={dailyData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148, 163, 184, 0.12)" vertical={false} />
                <XAxis
                  dataKey="date"
                  stroke="#94a3b8"
                  fontSize={12}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  stroke="#94a3b8"
                  fontSize={12}
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "rgba(148, 163, 184, 0.08)" }} />
                <Legend wrapperStyle={{ fontSize: "12px" }} iconType="circle" />
                <Bar dataKey="car" stackId="a" fill={TYPE_COLORS.car} name="Cars" radius={[0, 0, 0, 0]} maxBarSize={54} />
                <Bar dataKey="bus" stackId="a" fill={TYPE_COLORS.bus} name="Buses" maxBarSize={54} />
                <Bar dataKey="truck" stackId="a" fill={TYPE_COLORS.truck} name="Trucks" maxBarSize={54} />
                <Bar
                  dataKey="motorcycle"
                  stackId="a"
                  fill={TYPE_COLORS.motorcycle}
                  name="Motorcycles"
                  radius={[5, 5, 0, 0]}
                  maxBarSize={54}
                />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </article>
    </section>
  );
}
