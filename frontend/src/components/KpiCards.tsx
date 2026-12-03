import type { AnalyticsSummary } from "../types/analytics";
import {
  ActivityIcon,
  ArrowsIcon,
  BikeIcon,
  BusIcon,
  CarIcon,
  TruckIcon,
} from "./Icons";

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
      tint: "rgba(34, 211, 238, 0.14)",
      Icon: ActivityIcon,
      sub: summary?.last_event_at
        ? `Last: ${new Date(summary.last_event_at).toLocaleTimeString()}`
        : "No events recorded",
    },
    {
      label: "Cars",
      value: byType.car ?? 0,
      accent: "var(--accent-green)",
      tint: "rgba(34, 197, 94, 0.14)",
      Icon: CarIcon,
      sub: "Passenger vehicles",
    },
    {
      label: "Buses",
      value: byType.bus ?? 0,
      accent: "var(--accent-blue)",
      tint: "rgba(56, 189, 248, 0.14)",
      Icon: BusIcon,
      sub: "Transit & coaches",
    },
    {
      label: "Trucks",
      value: byType.truck ?? 0,
      accent: "var(--accent-amber)",
      tint: "rgba(245, 158, 11, 0.14)",
      Icon: TruckIcon,
      sub: "Commercial & freight",
    },
    {
      label: "Motorcycles",
      value: byType.motorcycle ?? 0,
      accent: "var(--accent-coral)",
      tint: "rgba(251, 113, 133, 0.14)",
      Icon: BikeIcon,
      sub: "Two-wheelers",
    },
    {
      label: "Direction Split",
      value: `${entryCount} / ${exitCount}`,
      accent: "var(--accent-purple)",
      tint: "rgba(167, 139, 250, 0.14)",
      Icon: ArrowsIcon,
      sub: "Entry vs Exit crossings",
    },
  ];

  return (
    <section className="kpi-grid" aria-label="Vehicle Analytics Summary">
      {cards.map((card) => {
        const Icon = card.Icon;
        return (
          <article
            key={card.label}
            className="kpi-card"
            style={{ ["--card-accent" as string]: card.accent }}
          >
            <div className="kpi-header">
              <span className="kpi-label">{card.label}</span>
              <span
                className="kpi-icon-wrap"
                style={{ backgroundColor: card.tint, color: card.accent }}
              >
                <Icon width={16} height={16} />
              </span>
            </div>
            <div className="kpi-value">{card.value}</div>
            <div className="kpi-sub">{card.sub}</div>
          </article>
        );
      })}
    </section>
  );
}
