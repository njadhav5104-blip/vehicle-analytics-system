import type { VehicleEvent } from "../types/analytics";

interface RecentDetectionsTableProps {
  events: VehicleEvent[];
  typeFilter: string;
  directionFilter: string;
  onTypeFilterChange: (val: string) => void;
  onDirectionFilterChange: (val: string) => void;
}

const SWATCH_HEX: Record<string, string> = {
  white: "#f8fafc",
  silver: "#cbd5e1",
  gray: "#64748b",
  black: "#0f172a",
  red: "#ef4444",
  blue: "#3b82f6",
  green: "#22c55e",
  yellow: "#eab308",
  brown: "#a16207",
  unknown: "#94a3b8",
};

export function RecentDetectionsTable({
  events,
  typeFilter,
  directionFilter,
  onTypeFilterChange,
  onDirectionFilterChange,
}: RecentDetectionsTableProps) {
  return (
    <section className="panel table-panel">
      <div className="panel-header">
        <div>
          <h2>Recent Vehicle Detections</h2>
          <p className="panel-subtitle">
            PostgreSQL-backed line-crossing events updated live via WebSocket
          </p>
        </div>
        <div className="table-filters">
          <select
            aria-label="Filter by vehicle type"
            value={typeFilter}
            onChange={(e) => onTypeFilterChange(e.target.value)}
          >
            <option value="">All Categories</option>
            <option value="car">Car</option>
            <option value="bus">Bus</option>
            <option value="truck">Truck</option>
            <option value="motorcycle">Motorcycle</option>
          </select>
          <select
            aria-label="Filter by direction"
            value={directionFilter}
            onChange={(e) => onDirectionFilterChange(e.target.value)}
          >
            <option value="">All Directions</option>
            <option value="entry">Entry</option>
            <option value="exit">Exit</option>
          </select>
        </div>
      </div>

      <div className="table-wrapper">
        <table>
          <thead>
            <tr>
              <th>Event</th>
              <th>Track ID</th>
              <th>Category</th>
              <th>Colour</th>
              <th>Det. Conf.</th>
              <th>Direction</th>
              <th>Stream</th>
              <th>Timestamp</th>
            </tr>
          </thead>
          <tbody>
            {events.length === 0 ? (
              <tr>
                <td colSpan={8} className="empty-row">
                  No vehicle crossing events recorded yet. Start a stream to begin real-time detection.
                </td>
              </tr>
            ) : (
              events.map((ev) => (
                <tr key={ev.id}>
                  <td className="mono event-id">#{ev.id}</td>
                  <td className="mono">
                    <span className="track-chip">ID-{ev.vehicle_id}</span>
                  </td>
                  <td>
                    <span className={`type-badge type-${ev.vehicle_type}`}>
                      {ev.vehicle_type.toUpperCase()}
                    </span>
                  </td>
                  <td>
                    <span className="color-cell">
                      <span
                        className="color-swatch"
                        style={{ backgroundColor: SWATCH_HEX[ev.vehicle_color] ?? "#94a3b8" }}
                      />
                      <span>{ev.vehicle_color}</span>
                      <span className="muted">({Math.round(ev.color_confidence * 100)}%)</span>
                    </span>
                  </td>
                  <td className="mono">
                    <span className="conf-pill">{Math.round(ev.confidence * 100)}%</span>
                  </td>
                  <td>
                    <span className={`dir-badge dir-${ev.direction}`}>
                      {ev.direction.toUpperCase()}
                    </span>
                  </td>
                  <td className="mono stream-id-cell">{ev.stream_id}</td>
                  <td className="mono muted">{new Date(ev.timestamp).toLocaleString()}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
