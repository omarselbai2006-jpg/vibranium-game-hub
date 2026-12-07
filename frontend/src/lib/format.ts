import type { LiveStatus, ManualStatus, Phase, ZoneSlug } from "./api";

const TZ = "Asia/Almaty";
// Қазақстанда 2024 жылдан бері бірыңғай UTC+5
const OFFSET = "+05:00";
const MONTHS = ["қаң", "ақп", "нау", "сәу", "мам", "мау", "шіл", "там", "қыр", "қаз", "қар", "жел"];
const DAYS = ["жс", "дс", "сс", "ср", "бс", "жм", "сб"];

function parts(value: string | Date) {
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: TZ,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  return Object.fromEntries(formatter.formatToParts(new Date(value)).map((p) => [p.type, p.value]));
}

export const money = (value: number) => `${Math.round(value).toLocaleString("ru-RU")} ₸`;
export const number = (value: number, digits = 0) =>
  value.toLocaleString("ru-RU", { maximumFractionDigits: digits });

export function clubDate(value: string | Date = new Date()) {
  const p = parts(value);
  return `${p.year}-${p.month}-${p.day}`;
}
export function clubTime(value: string | Date) {
  const p = parts(value);
  return `${p.hour}:${p.minute}`;
}
export function dayLabel(date: string) {
  const [, month, day] = date.split("-").map(Number);
  return `${day} ${MONTHS[month - 1]}`;
}
export const monthLabel = (date: string) => MONTHS[Number(date.slice(5, 7)) - 1];
export const weekday = (date: string) => DAYS[new Date(`${date}T12:00:00Z`).getUTCDay()];
export const dateTime = (value: string) => `${dayLabel(clubDate(value))}, ${clubTime(value)}`;
export function addDays(date: string, days: number) {
  const next = new Date(`${date}T12:00:00Z`);
  next.setUTCDate(next.getUTCDate() + days);
  return next.toISOString().slice(0, 10);
}
export const toInstant = (date: string, time: string) => new Date(`${date}T${time}:00${OFFSET}`);

/** Келесі жарты сағаттық слот */
export function nextSlot() {
  const half = 30 * 60_000;
  const next = new Date((Math.floor(Date.now() / half) + 1) * half);
  return { date: clubDate(next), time: clubTime(next) };
}

export const SLOTS = Array.from(
  { length: 48 },
  (_, i) => `${String(i >> 1).padStart(2, "0")}:${i % 2 ? "30" : "00"}`,
);

export const LIVE: Record<LiveStatus, { label: string; color: string }> = {
  free: { label: "Бос", color: "var(--ok)" },
  occupied: { label: "Бос емес", color: "var(--bad)" },
  reserved: { label: "Брондалған", color: "var(--warn)" },
  maintenance: { label: "Техникалық қызмет көрсету", color: "var(--off)" },
};
export const MANUAL: Record<ManualStatus, string> = {
  available: "Қолжетімді",
  occupied: "Бос емес (кассадан)",
  maintenance: "Техникалық қызмет көрсету",
};
export const PHASE: Record<Phase, { label: string; color: string }> = {
  upcoming: { label: "Алда", color: "var(--warn)" },
  active: { label: "Ойын жүріп жатыр", color: "var(--ok)" },
  completed: { label: "Аяқталды", color: "var(--off)" },
  cancelled: { label: "Тоқтатылды", color: "var(--bad)" },
};

/** Аймақтың жиілігі Хладни фигурасын анықтайды: герц көбейген сайын өрнек күрделенеді. */
export const ZONES: Record<ZoneSlug, { color: string; modes: [number, number]; hz: number; short: string }> = {
  standard: { color: "#0ea5c6", modes: [2, 3], hz: 165, short: "STANDARD" },
  pro: { color: "#8b5cf6", modes: [3, 5], hz: 240, short: "PRO" },
  vip: { color: "#d6539b", modes: [5, 8], hz: 360, short: "VIP" },
};
