import { AlertTriangle, CircleCheck, CircleDashed, CircleX, Clock, LogIn, User, Wrench } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { type Evidence, type LiveStatus, type QaRun, useSession, type ZoneSlug } from "@/lib/api";
import { LIVE, ZONES } from "@/lib/format";
import { cn } from "@/lib/utils";

export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("size-8 shrink-0", className)}>
      <defs>
        <linearGradient id="mark-metal" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f3f1ff" />
          <stop offset=".42" stopColor="#9b7bf7" />
          <stop offset=".5" stopColor="#d9d0ff" />
          <stop offset="1" stopColor="#4c1d95" />
        </linearGradient>
      </defs>
      <path d="M4 8h15l13 31L45 8h15L38 58H26z" fill="url(#mark-metal)" />
      <path d="M25 8h14l-7 17z" fill="#00d4ff" />
    </svg>
  );
}

export function Logo() {
  return (
    <span className="flex items-center gap-2.5">
      <Mark />
      <span className="font-brand leading-none">
        <span className="block text-lg font-bold tracking-wide">VIBRANIUM</span>
        <span className="text-muted-foreground block text-[0.68rem] font-medium tracking-[0.21em]">GAME HUB</span>
      </span>
    </span>
  );
}

export const LIVE_ICON: Record<LiveStatus, typeof User> = {
  free: CircleCheck,
  occupied: User,
  reserved: Clock,
  maintenance: Wrench,
};

export function Dot({ color, children, className }: { color: string; children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2 whitespace-nowrap", className)}>
      <span className="size-2 shrink-0 rounded-full" style={{ background: color, boxShadow: `0 0 8px ${color}` }} />
      {children}
    </span>
  );
}

export const LiveBadge = ({ status }: { status: LiveStatus }) => <Dot color={LIVE[status].color}>{LIVE[status].label}</Dot>;
export const ZoneBadge = ({ slug }: { slug: ZoneSlug }) => (
  <span className="inline-flex items-center gap-2 whitespace-nowrap">
    <span className="h-3.5 w-1 rounded-full" style={{ background: ZONES[slug].color }} />
    {ZONES[slug].short}
  </span>
);

const EVIDENCE: Record<Evidence, { label: string; color: string; icon: typeof User }> = {
  done: { label: "Орындалды", color: "text-ok", icon: CircleCheck },
  partial: { label: "Ішінара", color: "text-warn", icon: CircleDashed },
  failed: { label: "Қате бар", color: "text-bad", icon: CircleX },
  missing: { label: "Нәтиже жоқ", color: "text-off", icon: CircleDashed },
};
export function EvidenceBadge({ status }: { status: Evidence }) {
  const { label, color, icon: Icon } = EVIDENCE[status];
  return (
    <span className={cn("inline-flex items-center gap-1.5 font-medium whitespace-nowrap", color)}>
      <Icon className="size-4" /> {label}
    </span>
  );
}

const RUN: Record<QaRun["status"], [string, string]> = {
  passed: ["PASS", "text-ok"],
  failed: ["FAIL", "text-bad"],
  cancelled: ["Тоқтатылды", "text-off"],
  error: ["Қате", "text-bad"],
};
export const RunBadge = ({ status }: { status: QaRun["status"] }) => (
  <span className={cn("font-semibold whitespace-nowrap", RUN[status][1])}>{RUN[status][0]}</span>
);

export function Panel({
  title,
  aside,
  children,
  className,
}: {
  title?: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("bg-card min-w-0 rounded-lg border p-5", className)}>
      {(title || aside) && (
        <header className="mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          {title && <h3 className="text-lg font-semibold">{title}</h3>}
          {aside && <div className="text-muted-foreground text-sm">{aside}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: ReactNode }) {
  return (
    <div className="bg-card min-w-0 rounded-lg border p-4">
      <div className="text-muted-foreground text-sm">{label}</div>
      <div className="font-display mt-1 text-2xl font-semibold break-words sm:text-3xl">{value}</div>
      {note && <div className="text-muted-foreground mt-1 text-sm">{note}</div>}
    </div>
  );
}

export function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div role="alert" className="bg-card flex flex-col items-start gap-3 rounded-lg border p-6">
      <span className="flex items-center gap-2 font-medium">
        <AlertTriangle className="text-bad size-5" /> Деректер жүктелмеді
      </span>
      <p className="text-muted-foreground">{message}</p>
      {retry && (
        <Button variant="secondary" onClick={retry}>
          Қайта жүктеу
        </Button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed p-8 text-center">
      <p className="font-medium">{title}</p>
      {children && <div className="text-muted-foreground mt-2">{children}</div>}
    </div>
  );
}

export function Loading({ rows = 3, className }: { rows?: number; className?: string }) {
  return (
    <div className={cn("grid gap-4", className)} aria-busy="true" aria-label="Жүктелуде">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-28 rounded-lg" />
      ))}
    </div>
  );
}

export function RequireUser({ admin, children }: { admin?: boolean; children: ReactNode }) {
  const { user, loading, error, retry } = useSession();
  const { pathname } = useLocation();
  if (loading) return <Loading className="page py-10" />;
  if (error && !user) {
    return (
      <div className="page py-10">
        <ErrorState message={error.message} retry={() => void retry()} />
      </div>
    );
  }
  if (!user || (admin && user.role !== "admin")) {
    return (
      <div className="page flex min-h-[55vh] flex-col items-start justify-center gap-4">
        <h1>{user ? "Бұл бөлім әкімшіге арналған" : "Алдымен жүйеге кіріңіз"}</h1>
        <p className="text-muted-foreground max-w-prose">
          {user ? "Әкімші аккаунтымен кіріп, қайта ашыңыз." : "Кіргеннен кейін осы бетке қайта ораласыз."}
        </p>
        <Button asChild className="action">
          <Link to={`/login?next=${encodeURIComponent(pathname)}`}>
            <LogIn /> {user ? "Басқа аккаунтпен кіру" : "Кіру"}
          </Link>
        </Button>
      </div>
    );
  }
  return children;
}
