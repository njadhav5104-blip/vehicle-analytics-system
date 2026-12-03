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
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={categoryData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    color: "#f8fafc",
                  }}
                />
                <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                  {categoryData.map((entry) => (
                    <Cell key={entry.key} fill={TYPE_COLORS[entry.key] ?? "#38bdf8"} />
                  ))}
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
              <ResponsiveContainer width="100%" height={220}>
                <PieChart>
                  <Pie
                    data={colorData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={45}
                    outerRadius={78}
                    paddingAngle={2}
                  >
                    {colorData.map((entry) => (
                      <Cell
                        key={entry.key}
                        fill={VEHICLE_PAINT_HEX[entry.key] ?? "#94a3b8"}
                        stroke="#0f172a"
                        strokeWidth={2}
                      />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      color: "#f8fafc",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "12px", color: "#cbd5e1" }} />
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
            <ResponsiveContainer width="100%" height={230}>
              <BarChart data={dailyData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="date" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    color: "#f8fafc",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Bar dataKey="car" stackId="a" fill={TYPE_COLORS.car} name="Cars" />
                <Bar dataKey="bus" stackId="a" fill={TYPE_COLORS.bus} name="Buses" />
                <Bar dataKey="truck" stackId="a" fill={TYPE_COLORS.truck} name="Trucks" />
                <Bar
                  dataKey="motorcycle"
                  stackId="a"
                  fill={TYPE_COLORS.motorcycle}
                  name="Motorcycles"
                />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </article>
    </section>
  );
}
