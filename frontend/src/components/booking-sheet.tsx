import { motion } from "framer-motion";
import { ArrowLeft, Banknote, CircleCheck, CreditCard, LogIn, Minus, Plus } from "lucide-react";
import { type ReactNode, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { api, type Booking, type Computer, useAction, useApi, useSession } from "@/lib/api";
import { addDays, clubDate, clubTime, dayLabel, money, SLOTS, toInstant, weekday, ZONES } from "@/lib/format";
import { cn } from "@/lib/utils";
import { ChladniFigure } from "./chladni";
import { LiveBadge } from "./common";

export interface Slot {
  date: string;
  time: string;
  hours: number;
}

const HOUR = 3_600_000;
const PAYMENTS = [
  { id: "demo_card", label: "Демо карта", icon: CreditCard },
  { id: "demo_cash", label: "Кассада (демо)", icon: Banknote },
] as const;

export function HoursStepper({ value, onChange }: { value: number; onChange: (hours: number) => void }) {
  return (
    <div className="flex items-center gap-1" role="group" aria-label="Ұзақтығы">
      <Button
        type="button"
        variant="secondary"
        size="icon"
        aria-label="Бір сағатқа азайту"
        disabled={value <= 1}
        onClick={() => onChange(value - 1)}
      >
        <Minus />
      </Button>
      <output className="font-display w-20 text-center font-semibold whitespace-nowrap">{value} сағат</output>
      <Button
        type="button"
        variant="secondary"
        size="icon"
        aria-label="Бір сағатқа көбейту"
        disabled={value >= 12}
        onClick={() => onChange(value + 1)}
      >
        <Plus />
      </Button>
    </div>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b py-2.5 last:border-0">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-right font-medium">{children}</dd>
    </div>
  );
}

function Receipt({ booking, onClose }: { booking: Booking; onClose: () => void }) {
  return (
    <motion.div initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} className="space-y-5">
      <p className="text-ok flex items-center gap-2 text-lg font-semibold">
        <CircleCheck /> Брон расталды
      </p>
      <dl>
        <Row label="Брон нөмірі">№{booking.id}</Row>
        <Row label="Орын">{booking.computer_label}</Row>
        <Row label="Уақыты">
          {dayLabel(clubDate(booking.start_at))}, {clubTime(booking.start_at)}–{clubTime(booking.end_at)}
        </Row>
        <Row label="Құны">{money(booking.total_price)}</Row>
      </dl>
      <div className="grid gap-2">
        <Button asChild className="action">
          <Link to="/account">Менің брондарым</Link>
        </Button>
        <Button variant="ghost" onClick={onClose}>
          Картаға оралу
        </Button>
      </div>
    </motion.div>
  );
}

function BookingForm({
  computer,
  slot,
  onSlot,
  onClose,
}: {
  computer: Computer;
  slot: Slot;
  onSlot: (slot: Slot) => void;
  onClose: () => void;
}) {
  const { user } = useSession();
  const [confirming, setConfirming] = useState(false);
  const [payment, setPayment] = useState<Booking["payment"]>("demo_card");
  const [done, setDone] = useState<Booking | null>(null);
  const [now] = useState(() => Date.now());
  const busy = useApi<{ start_at: string; end_at: string }[]>(`/computers/${computer.id}/busy`);
  const book = useAction(
    () =>
      api<Booking>("/bookings", "POST", {
        computer_id: computer.id,
        start_at: toInstant(slot.date, slot.time).toISOString(),
        hours: slot.hours,
        payment,
      }),
    { success: `${computer.label} брондалды`, onSuccess: setDone },
  );

  if (done) return <Receipt booking={done} onClose={onClose} />;
  if (computer.status === "maintenance") {
    return (
      <p className="text-muted-foreground">Бұл орын техникалық қызмет көрсетуде. Картадан басқа орынды таңдаңыз.</p>
    );
  }

  const isFree = (time: string) => {
    if (!slot.date) return false;
    const start = toInstant(slot.date, time).getTime();
    const end = start + slot.hours * HOUR;
    if (start <= now || (computer.status === "occupied" && start < now + HOUR)) return false;
    return !busy.data?.some((b) => start < Date.parse(b.end_at) && end > Date.parse(b.start_at));
  };
  const free = isFree(slot.time);
  // Кіргеннен кейін таңдалған орын мен уақыт сақталады
  const back = `/booking?pc=${computer.id}&date=${slot.date}&time=${slot.time}&hours=${slot.hours}`;
  const today = clubDate();
  const total = computer.zone.price_per_hour * slot.hours;

  if (confirming) {
    const end = new Date(toInstant(slot.date, slot.time).getTime() + slot.hours * HOUR);
    return (
      <motion.div key="confirm" initial={{ opacity: 0, x: 16 }} animate={{ opacity: 1, x: 0 }} className="space-y-5">
        <dl>
          <Row label="Орын">
            {computer.label}, {computer.zone.name}
          </Row>
          <Row label="Күні">
            {dayLabel(slot.date)}, {weekday(slot.date)}
          </Row>
          <Row label="Уақыты">
            {slot.time}–{clubTime(end)}
          </Row>
          <Row label="Төлем">{PAYMENTS.find((p) => p.id === payment)?.label}</Row>
          <Row label="Құны">{money(total)}</Row>
        </dl>
        <div className="grid gap-2">
          <Button size="lg" className="action w-full" disabled={book.isPending} onClick={() => book.mutate(undefined)}>
            {book.isPending ? "Брондалуда…" : "Бронды растау"}
          </Button>
          <Button variant="ghost" onClick={() => setConfirming(false)}>
            <ArrowLeft /> Өзгерту
          </Button>
        </div>
      </motion.div>
    );
  }

  return (
    <form
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault();
        setConfirming(true);
      }}
    >
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-2">
          <Label htmlFor="booking-date">Күні</Label>
          <Input
            id="booking-date"
            type="date"
            required
            min={today}
            max={addDays(today, 29)}
            value={slot.date}
            onChange={(event) => onSlot({ ...slot, date: event.target.value })}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="booking-time">Басталуы</Label>
          <Select value={slot.time} onValueChange={(time) => onSlot({ ...slot, time })}>
            <SelectTrigger id="booking-time" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="max-h-72">
              {SLOTS.map((time) => (
                <SelectItem key={time} value={time} disabled={!isFree(time)}>
                  {time}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm font-medium">Ұзақтығы</span>
        <HoursStepper value={slot.hours} onChange={(hours) => onSlot({ ...slot, hours })} />
      </div>
      <fieldset>
        <legend className="mb-2 text-sm font-medium">Төлем түрі</legend>
        <div className="grid grid-cols-2 gap-2">
          {PAYMENTS.map(({ id, label, icon: Icon }) => (
            <label
              key={id}
              className={cn(
                "has-focus-visible:ring-ring flex cursor-pointer items-center gap-2 rounded-md border p-3 text-sm font-medium has-focus-visible:ring-2",
                payment === id && "border-primary bg-primary/15",
              )}
            >
              <input
                type="radio"
                name="payment"
                className="sr-only"
                checked={payment === id}
                onChange={() => setPayment(id)}
              />
              <Icon className="size-4 shrink-0" /> {label}
            </label>
          ))}
        </div>
        <p className="text-muted-foreground mt-2 text-sm">Нақты ақша алынбайды, карта деректері сұралмайды.</p>
      </fieldset>
      <div className="metal cut flex items-end justify-between p-4">
        <span className="text-muted-foreground text-sm">
          {money(computer.zone.price_per_hour)} × {slot.hours} сағат
        </span>
        <strong className="font-display text-2xl" data-testid="total">
          {money(total)}
        </strong>
      </div>
      {!free && !busy.isPending && (
        <p role="alert" className="text-warn text-sm">
          Бұл уақытта орын бос емес. Басқа уақытты немесе қысқа ұзақтықты таңдаңыз.
        </p>
      )}
      {user ? (
        <Button type="submit" size="lg" className="action w-full" disabled={!free}>
          Тексеріп, растау
        </Button>
      ) : (
        <Button asChild size="lg" className="action w-full">
          <Link to={`/login?next=${encodeURIComponent(back)}`}>
            <LogIn /> Кіріп, брондау
          </Link>
        </Button>
      )}
    </form>
  );
}

export function BookingSheet({
  computer,
  slot,
  onSlot,
  onClose,
}: {
  computer: Computer | undefined;
  slot: Slot;
  onSlot: (slot: Slot) => void;
  onClose: () => void;
}) {
  return (
      <Sheet open={Boolean(computer)} onOpenChange={(open) => !open && onClose()}>
        {computer && (
          <SheetContent className="w-full gap-0 overflow-y-auto sm:max-w-md">
            <div className="relative h-36 shrink-0 overflow-hidden">
              <ChladniFigure
                modes={ZONES[computer.zone.slug].modes}
                color={ZONES[computer.zone.slug].color}
                width={450}
                height={160}
                className="size-full object-cover opacity-60"
              />
              <div className="from-background absolute inset-0 bg-gradient-to-t to-transparent" />
            </div>
            <SheetHeader className="relative -mt-14 px-6">
              <SheetTitle className="font-display text-3xl">{computer.label}</SheetTitle>
              <SheetDescription asChild>
                <div className="text-foreground flex flex-wrap gap-x-4">
                  <span>{computer.zone.name}</span>
                  <LiveBadge status={computer.live_status} />
                </div>
              </SheetDescription>
            </SheetHeader>
            <div className="space-y-6 px-6 pb-8">
              <dl className="text-sm">
                <Row label="Процессор">{computer.cpu}</Row>
                <Row label="Видеокарта">{computer.gpu}</Row>
                <Row label="Жедел жады">{computer.ram_gb} GB</Row>
                <Row label="Монитор">{computer.monitor_hz} Гц</Row>
              </dl>
              <BookingForm key={computer.id} computer={computer} slot={slot} onSlot={onSlot} onClose={onClose} />
            </div>
          </SheetContent>
        )}
      </Sheet>
  );
}
