import { motion } from "framer-motion";
import type { Computer, ZoneSlug } from "@/lib/api";
import { clubTime, LIVE, money, ZONES } from "@/lib/format";
import { cn } from "@/lib/utils";
import { LIVE_ICON } from "./common";

const ROOMS: { slug: ZoneSlug; className: string; grid: string }[] = [
  { slug: "standard", className: "lg:col-span-5", grid: "grid-cols-4 sm:grid-cols-6" },
  { slug: "pro", className: "lg:col-span-5", grid: "grid-cols-4 sm:grid-cols-6" },
  { slug: "vip", className: "lg:col-span-2 lg:row-span-2 lg:col-start-6 lg:row-start-1", grid: "grid-cols-3 sm:grid-cols-6 lg:grid-cols-2" },
];

function Seat({
  computer,
  slotMode,
  selected,
  onSelect,
}: {
  computer: Computer;
  slotMode: boolean;
  selected: boolean;
  onSelect: (computer: Computer) => void;
}) {
  const status =
    slotMode && computer.status !== "maintenance" && computer.slot_available !== null ? (computer.slot_available ? "free" : "occupied") : computer.live_status;
  const { color, label } = LIVE[status];
  const Icon = LIVE_ICON[status];
  const until =
    !slotMode && computer.live_until
      ? status === "reserved"
        ? `, ${clubTime(computer.live_until)} бастап`
        : `, ${clubTime(computer.live_until)} дейін`
      : "";
  const title = `${computer.label}: ${label}${until}`;
  return (
    <motion.button
      type="button"
      whileTap={{ scale: 0.94 }}
      onClick={() => onSelect(computer)}
      aria-label={title}
      aria-pressed={selected}
      title={title}
      data-status={status}
      className="group focus-visible:ring-ring relative rounded-md pb-2 outline-none focus-visible:ring-2"
    >
      <span
        className={cn(
          "flex aspect-[5/4] flex-col items-center justify-center gap-0.5 rounded-md border transition-[box-shadow,background] duration-200",
          "group-hover:shadow-[0_0_22px_-4px_var(--seat)]",
          selected && "outline-cyan outline-2 outline-offset-2",
        )}
        style={
          {
            "--seat": color,
            borderColor: `color-mix(in srgb, ${color} 65%, transparent)`,
            background: `linear-gradient(180deg, color-mix(in srgb, ${color} 26%, #0c0e17), color-mix(in srgb, ${color} 7%, #0c0e17))`,
          } as React.CSSProperties
        }
      >
        <Icon className="size-4 sm:size-5" style={{ color }} aria-hidden />
        <span className="font-display text-xs font-semibold sm:text-sm">{computer.label}</span>
      </span>
      <span className="mx-auto block h-1 w-2/5 rounded-b" style={{ background: color, opacity: 0.55 }} />
    </motion.button>
  );
}

export function ClubMap({
  computers,
  slotMode = false,
  selectedId,
  zone,
  onSelect,
}: {
  computers: Computer[];
  slotMode?: boolean;
  selectedId?: number;
  zone?: ZoneSlug | "all";
  onSelect: (computer: Computer) => void;
}) {
  const single = zone && zone !== "all";
  return (
    <div className="grid gap-3 lg:grid-cols-7 lg:grid-rows-[1fr_1fr]">
      {ROOMS.filter((room) => !single || room.slug === zone).map(({ slug, className, grid }) => {
        const seats = computers.filter((c) => c.zone.slug === slug);
        const info = seats[0]?.zone;
        return (
          <section
            key={slug}
            aria-label={info?.name}
            className={cn("metal cut flex flex-col p-4 sm:p-5", single ? "lg:col-span-7 lg:row-span-2" : className)}
            style={{ boxShadow: `inset 0 3px 0 ${ZONES[slug].color}` }}
          >
            <header className="mb-4 flex flex-wrap items-baseline justify-between gap-x-3">
              <h3 className="text-lg font-semibold">{info?.name ?? ZONES[slug].short}</h3>
              {info && (
                <span className="text-muted-foreground text-sm">
                  {ZONES[slug].hz} Гц, {money(info.price_per_hour)}/сағ
                </span>
              )}
            </header>
            <div className={cn("my-auto grid gap-x-2 gap-y-4 sm:gap-x-3", grid)}>
              {seats.map((computer) => (
                <Seat
                  key={computer.id}
                  computer={computer}
                  slotMode={slotMode}
                  selected={computer.id === selectedId}
                  onSelect={onSelect}
                />
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}

export function MapLegend({ slotMode = false }: { slotMode?: boolean }) {
  const keys = slotMode ? (["free", "occupied", "maintenance"] as const) : (["free", "occupied", "reserved", "maintenance"] as const);
  return (
    <ul className="text-muted-foreground flex flex-wrap gap-x-5 gap-y-2 text-sm">
      {keys.map((key) => {
        const Icon = LIVE_ICON[key];
        return (
          <li key={key} className="flex items-center gap-1.5">
            <Icon className="size-4" style={{ color: LIVE[key].color }} /> {LIVE[key].label}
          </li>
        );
      })}
    </ul>
  );
}
