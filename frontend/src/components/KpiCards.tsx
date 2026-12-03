import type { AnalyticsSummary } from "../types/analytics";

interface KpiCardsProps {
  summary: AnalyticsSummary | null;
}

export function KpiCards({ summary }: KpiCardsProps) {
  const byType = summary?.by_type ?? {};
  const byDir = summary?.by_direction ?? {};
  const entryCount = (byDir.entry ?? 0) + (byDir.inbound ?? 0);
  const exitCount = (byDir.exit ?? 0) + (byDir.outbound ?? 0);

  const cards = [
    {
      label: "Total Vehicles",
      value: summary?.total_vehicles ?? 0,
      accent: "var(--accent-cyan)",
      sub: summary?.last_event_at
        ? `Last: ${new Date(summary.last_event_at).toLocaleTimeString()}`
        : "No events recorded",
    },
    {
      label: "Cars",
      value: byType.car ?? 0,
      accent: "var(--accent-green)",
      sub: "Passenger vehicles",
    },
    {
      label: "Buses",
      value: byType.bus ?? 0,
      accent: "var(--accent-blue)",
      sub: "Transit & coaches",
    },
    {
      label: "Trucks",
      value: byType.truck ?? 0,
      accent: "var(--accent-amber)",
      sub: "Commercial & freight",
    },
    {
      label: "Motorcycles",
      value: byType.motorcycle ?? 0,
      accent: "var(--accent-coral)",
      sub: "Two-wheelers",
    },
    {
      label: "Direction Split",
      value: `${entryCount} / ${exitCount}`,
      accent: "var(--accent-purple)",
      sub: "Entry vs Exit crossings",
    },
  ];

  return (
    <section className="kpi-grid" aria-label="Vehicle Analytics Summary">
      {cards.map((card) => (
        <article key={card.label} className="kpi-card">
          <div className="kpi-header">
            <span className="kpi-label">{card.label}</span>
            <span className="kpi-dot" style={{ backgroundColor: card.accent }} />
          </div>
          <div className="kpi-value">{card.value}</div>
          <div className="kpi-sub">{card.sub}</div>
        </article>
      ))}
    </section>
  );
}
