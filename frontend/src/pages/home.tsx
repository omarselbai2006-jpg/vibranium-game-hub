import { motion } from "framer-motion";
import { CalendarCheck, Clock3, Headphones, MapPin, ShieldCheck, Wallet } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { HoursStepper } from "@/components/booking-sheet";
import { ChladniFigure, ChladniPlate } from "@/components/chladni";
import { ClubMap, MapLegend } from "@/components/club-map";
import { ErrorState, Loading } from "@/components/common";
import { GameCard } from "@/components/game-card";
import { Button } from "@/components/ui/button";
import { type ClubStats, type Computer, type Game, useApi, type ZoneSlug } from "@/lib/api";
import { LIVE, money, ZONES } from "@/lib/format";
import { cn } from "@/lib/utils";

const SLUGS: ZoneSlug[] = ["standard", "pro", "vip"];

const ADVANTAGES = [
  {
    icon: CalendarCheck,
    title: "Орныңыз кепілді",
    text: "Бір орынды бір уақытта екі адам брондай алмайды. Мұны сервер де, деректер қоры да тексереді.",
  },
  {
    icon: Wallet,
    title: "Баға алдын ала белгілі",
    text: "Құны брондау кезінде есептеледі. Тариф кейін өзгерсе де, сіздің броныңыз сол бағада қалады.",
  },
  {
    icon: Clock3,
    title: "Тәулік бойы ашық",
    text: "Жарты сағат дәлдікпен кез келген уақытты таңдап, 12 сағатқа дейін ойнауға болады.",
  },
  {
    icon: ShieldCheck,
    title: "Жоспар өзгерсе",
    text: "Ойын басталғанға дейін броннан жеке кабинет арқылы бір батырмамен бас тартасыз.",
  },
];

function Hero() {
  const [zone, setZone] = useState<ZoneSlug>("pro");
  const stats = useApi<ClubStats>("/stats", { refetchInterval: 15_000 });
  const computers = useApi<Computer[]>("/computers", { refetchInterval: 15_000 });
  const sample = computers.data?.find((c) => c.zone.slug === zone);
  const live = [
    ["Бос компьютер", stats.data?.free, LIVE.free.color],
    ["Бос емес", stats.data?.occupied, LIVE.occupied.color],
    ["Белсенді брон", stats.data?.active_bookings, LIVE.reserved.color],
  ] as const;

  return (
    <section className="relative isolate overflow-hidden">
      <ChladniPlate modes={ZONES[zone].modes} tint={zone} className="absolute inset-0 -z-10" />
      <div className="page flex min-h-[calc(100dvh-4rem)] flex-col justify-between gap-10 pt-12 pb-8 sm:pt-20">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, ease: "easeOut" }}
          className="max-w-2xl"
        >
          <p className="font-brand text-lg font-medium tracking-wide">VIBRANIUM GAME HUB</p>
          <h1 className="mt-4 text-[clamp(2.4rem,6.6vw,5rem)] leading-[1.04] font-extrabold tracking-[-0.025em]">
            Ойынның жаңа деңгейін сезін
          </h1>
          <p className="text-foreground/85 mt-5 max-w-md text-lg leading-relaxed">
            Отыз орын, үш аймақ. Бос компьютерді картадан таңдап, келетін уақытыңызға брондаңыз.
          </p>
          <Button asChild size="lg" className="action cut mt-8 h-14 px-8 text-base">
            <Link to="/booking">Компьютерді брондау</Link>
          </Button>
        </motion.div>

        <div className="grid items-end gap-5 lg:grid-cols-[auto_1fr]">
          <dl className="metal cut grid grid-cols-3">
            {live.map(([label, value, color]) => (
              <div key={label} className="flex flex-col justify-between px-4 py-4 sm:px-7">
                <dt className="text-muted-foreground text-xs sm:text-sm">{label}</dt>
                <dd className="font-display mt-1 flex items-center gap-2.5 text-3xl font-semibold sm:text-4xl">
                  <span
                    className="size-2 rounded-full"
                    style={{ background: color, boxShadow: `0 0 10px ${color}` }}
                  />
                  {value ?? "–"}
                </dd>
              </div>
            ))}
          </dl>
          <div className="lg:justify-self-end lg:text-right">
            <p className="text-sm" aria-live="polite">
              {sample ? `${sample.zone.name}: ${sample.gpu}, ${money(sample.zone.price_per_hour)}/сағ` : " "}
            </p>
            <div className="glass mt-2 inline-flex rounded-md border p-1" role="group" aria-label="Монитор жиілігі">
              {SLUGS.map((slug) => (
                <button
                  key={slug}
                  type="button"
                  aria-pressed={slug === zone}
                  onClick={() => setZone(slug)}
                  className={cn(
                    "font-display rounded px-4 py-2 font-semibold transition-colors",
                    slug === zone ? "text-white" : "text-muted-foreground hover:text-foreground",
                  )}
                  style={
                    slug === zone
                      ? { background: `color-mix(in srgb, ${ZONES[slug].color} 70%, #08090f)` }
                      : undefined
                  }
                >
                  {ZONES[slug].hz} Гц
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function Zones({ computers }: { computers: Computer[] }) {
  const [hours, setHours] = useState(3);
  return (
    <section className="page pt-24">
      <div className="flex flex-wrap items-end justify-between gap-5">
        <div className="max-w-xl">
          <h2>Аймақтар мен тарифтер</h2>
          <p className="text-muted-foreground mt-3">
            Өрнектер Хладни фигуралары: металл пластина дірілдегенде пайда болады. Жиілік жоғарылаған сайын өрнек те
            күрделенеді.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-muted-foreground text-sm">Құнын есептеу</span>
          <HoursStepper value={hours} onChange={setHours} />
        </div>
      </div>
      <div className="mt-8 grid gap-px overflow-hidden rounded-lg border bg-(--border) lg:grid-cols-3">
        {SLUGS.map((slug) => {
          const seats = computers.filter((c) => c.zone.slug === slug);
          const pc = seats[0];
          if (!pc) return null;
          return (
            <article key={slug} className="bg-card relative flex flex-col overflow-hidden p-6">
              <ChladniFigure
                modes={ZONES[slug].modes}
                color={ZONES[slug].color}
                width={260}
                height={260}
                className="absolute -top-12 -right-12 size-56 [mask-image:radial-gradient(circle,#000_35%,transparent_70%)] opacity-70"
              />
              <h3 className="relative text-xl font-semibold">{pc.zone.name}</h3>
              <p className="font-display relative mt-6 text-5xl font-bold">
                {pc.monitor_hz} <span className="text-2xl font-medium">Гц</span>
              </p>
              <p className="text-muted-foreground relative mt-10 lg:min-h-18">{pc.zone.description}</p>
              <ul className="mt-4 space-y-1.5">
                <li>{pc.cpu}</li>
                <li>{pc.gpu}</li>
                <li>{pc.ram_gb} GB RAM</li>
              </ul>
              <div className="mt-6 flex flex-1 flex-wrap items-end justify-between gap-4 border-t pt-5">
                <div>
                  <div className="font-display text-2xl font-semibold">{money(pc.zone.price_per_hour * hours)}</div>
                  <div className="text-muted-foreground text-sm">
                    {hours} сағат, {money(pc.zone.price_per_hour)}/сағ
                  </div>
                </div>
                <Button asChild variant="secondary">
                  <Link to={`/booking?zone=${slug}`}>
                    Бос орын: {seats.filter((c) => c.live_status === "free").length}
                  </Link>
                </Button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

export default function Home() {
  const navigate = useNavigate();
  const computers = useApi<Computer[]>("/computers", { refetchInterval: 15_000 });
  const games = useApi<Game[]>("/games");
  return (
    <>
      <Hero />
      {computers.isPending && <Loading className="page pt-20" />}
      {computers.error && (
        <div className="page pt-20">
          <ErrorState message={computers.error.message} retry={() => void computers.refetch()} />
        </div>
      )}
      {computers.data && (
        <>
          <Zones computers={computers.data} />
          <section className="page pt-24">
            <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
              <h2>Залда дәл қазір</h2>
              <MapLegend />
            </div>
            <ClubMap computers={computers.data} onSelect={(c) => navigate(`/booking?pc=${c.id}`)} />
          </section>
        </>
      )}
      <section className="page pt-24">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <h2>Танымал ойындар</h2>
          <Link to="/games" className="text-cyan font-medium underline-offset-4 hover:underline">
            Барлық ойындар
          </Link>
        </div>
        {games.isPending && <Loading className="sm:grid-cols-3" />}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {games.data?.filter((g) => g.is_popular).map((game) => <GameCard key={game.id} game={game} />)}
        </div>
      </section>
      <section className="page grid gap-x-16 gap-y-10 pt-24 lg:grid-cols-[2fr_3fr]">
        <div>
          <h2>Клуб туралы</h2>
          <p className="text-muted-foreground mt-4 max-w-prose leading-relaxed">
            VIBRANIUM GAME HUB ашық зал, жаттығу аймағы және жабық VIP бөлмеден тұрады. Атауы дірілді сіңіретін ойдан
            шығарылған металдан алынған.
          </p>
          <ul className="mt-6 space-y-3">
            <li className="flex items-center gap-3">
              <MapPin className="text-cyan size-5 shrink-0" /> Алматы қаласы (демонстрациялық клуб)
            </li>
            <li className="flex items-center gap-3">
              <Clock3 className="text-cyan size-5 shrink-0" /> Күн сайын, 24 сағат
            </li>
            <li className="flex items-center gap-3">
              <Headphones className="text-cyan size-5 shrink-0" /> Гарнитура мен пернетақта бағаға кіреді
            </li>
          </ul>
        </div>
        <dl className="grid gap-x-10 gap-y-8 sm:grid-cols-2">
          {ADVANTAGES.map(({ icon: Icon, title, text }) => (
            <div key={title}>
              <dt className="font-display flex items-center gap-3 text-lg font-semibold">
                <Icon className="text-primary size-5 shrink-0" /> {title}
              </dt>
              <dd className="text-muted-foreground mt-2 leading-relaxed">{text}</dd>
            </div>
          ))}
        </dl>
      </section>
    </>
  );
}
