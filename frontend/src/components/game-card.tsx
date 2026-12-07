import {
  Box,
  Car,
  Crosshair,
  Drumstick,
  Goal,
  Hammer,
  type LucideIcon,
  Rocket,
  Swords,
  Triangle,
  Zap,
} from "lucide-react";
import { Link } from "react-router-dom";
import type { Game } from "@/lib/api";
import { ChladniFigure } from "./chladni";
import { ZoneBadge } from "./common";

interface Cover {
  icon: LucideIcon;
  color: string;
  modes: [number, number];
}

/** Түпнұсқа мұқабалар: әр ойынның өз жиілігі, түсі және таңбасы бар. Ойын логотиптері қолданылмайды. */
const COVERS: Record<string, Cover> = {
  cs2: { icon: Crosshair, color: "#f5a524", modes: [3, 8] },
  fortnite: { icon: Hammer, color: "#38bdf8", modes: [4, 5] },
  valorant: { icon: Zap, color: "#fb5567", modes: [2, 7] },
  dota2: { icon: Swords, color: "#e0432f", modes: [5, 6] },
  gta5: { icon: Car, color: "#4ade80", modes: [1, 6] },
  pubg: { icon: Drumstick, color: "#eab308", modes: [3, 4] },
  minecraft: { icon: Box, color: "#84cc16", modes: [8, 10] },
  apex: { icon: Triangle, color: "#f97352", modes: [2, 5] },
  "rocket-league": { icon: Rocket, color: "#3b9dff", modes: [1, 8] },
  "ea-fc": { icon: Goal, color: "#2dd4bf", modes: [4, 9] },
};
const FALLBACK: Cover = { icon: Crosshair, color: "#8b5cf6", modes: [3, 5] };

export function GameCard({ game }: { game: Game }) {
  const { icon: Icon, color, modes } = COVERS[game.slug] ?? FALLBACK;
  return (
    <article className="bg-card group flex h-full flex-col overflow-hidden rounded-lg border">
      <div className="relative h-40 overflow-hidden" style={{ background: `${color}14` }}>
        <ChladniFigure
          modes={modes}
          color={color}
          width={480}
          height={240}
          sharp={7}
          className="size-full object-cover opacity-55 transition-transform duration-700 group-hover:scale-110"
        />
        <div
          className="absolute inset-0"
          style={{ background: "radial-gradient(circle at 50% 50%, #08090fdd 8%, transparent 62%)" }}
        />
        <Icon
          aria-hidden
          strokeWidth={1.4}
          className="absolute inset-0 m-auto size-16"
          style={{ color, filter: `drop-shadow(0 0 16px ${color})` }}
        />
      </div>
      <div className="flex flex-1 flex-col gap-2 p-4">
        <h3 className="text-xl font-semibold">{game.title}</h3>
        <p className="text-muted-foreground text-sm">{game.genre}</p>
        <p className="text-sm leading-relaxed">{game.description}</p>
        <div className="mt-auto flex flex-wrap items-center justify-between gap-x-3 gap-y-1 pt-3 text-sm">
          <ZoneBadge slug={game.recommended_zone} />
          <Link
            to={`/booking?zone=${game.recommended_zone}`}
            className="text-cyan font-medium underline-offset-4 hover:underline"
          >
            Орын таңдау
          </Link>
        </div>
      </div>
    </article>
  );
}
