import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BookingSheet, HoursStepper, type Slot } from "@/components/booking-sheet";
import { ClubMap, MapLegend } from "@/components/club-map";
import { ErrorState, Loading } from "@/components/common";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { type Computer, useApi, type ZoneSlug } from "@/lib/api";
import { addDays, clubDate, nextSlot, SLOTS, toInstant, ZONES } from "@/lib/format";

export default function BookingPage() {
  const [params, setParams] = useSearchParams();
  const [slot, setSlot] = useState<Slot>(() => {
    const suggested = nextSlot();
    return {
      date: params.get("date") ?? suggested.date,
      time: SLOTS.find((t) => t === params.get("time")) ?? suggested.time,
      hours: Math.min(Math.max(Number(params.get("hours")) || 2, 1), 12),
    };
  });
  const [mode, setMode] = useState<"now" | "slot">("now");
  const [now] = useState(() => Date.now());
  const zone = (params.get("zone") ?? "all") as ZoneSlug | "all";
  const selectedId = Number(params.get("pc")) || undefined;
  const start = slot.date ? toInstant(slot.date, slot.time) : null;
  const valid = start !== null && start.getTime() > now;
  const query =
    mode === "slot" && valid ? `?start_at=${encodeURIComponent(start.toISOString())}&hours=${slot.hours}` : "";
  const computers = useApi<Computer[]>(`/computers${query}`, { refetchInterval: 15_000, keepPrevious: true });
  const today = clubDate();

  const setParam = (key: string, value: string | null) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };
  const pickSlot = (next: Slot) => {
    setSlot(next);
    setMode("slot");
  };
  const visible = computers.data?.filter((c) => zone === "all" || c.zone.slug === zone) ?? [];
  const free = visible.filter((c) => (query && c.slot_available !== null ? c.slot_available : c.live_status === "free")).length;

  return (
    <div className="page pt-10">
      <h1>Орын таңдау</h1>
      <p className="text-muted-foreground mt-2">Картадағы компьютерді басыңыз, бағасы мен бос уақыты ашылады.</p>

      <div className="bg-card mt-8 grid grid-cols-2 gap-4 rounded-lg border p-4 sm:flex sm:flex-wrap sm:items-end">
        <div className="col-span-2 space-y-2">
          <span className="block text-sm leading-none font-medium">Карта күйі</span>
          <Tabs value={mode} onValueChange={(value) => setMode(value as typeof mode)}>
            <TabsList>
              <TabsTrigger value="now">Қазір</TabsTrigger>
              <TabsTrigger value="slot">Таңдалған уақыт</TabsTrigger>
            </TabsList>
          </Tabs>
        </div>
        <div className="space-y-2">
          <Label htmlFor="map-date">Күні</Label>
          <Input
            id="map-date"
            type="date"
            min={today}
            max={addDays(today, 29)}
            value={slot.date}
            onChange={(event) => pickSlot({ ...slot, date: event.target.value })}
            className="sm:w-40"
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="map-time">Басталуы</Label>
          <Select value={slot.time} onValueChange={(time) => pickSlot({ ...slot, time })}>
            <SelectTrigger id="map-time" className="w-full sm:w-28">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="max-h-72">
              {SLOTS.map((time) => (
                <SelectItem
                  key={time}
                  value={time}
                  disabled={!slot.date || toInstant(slot.date, time).getTime() <= now}
                >
                  {time}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="col-span-2 space-y-2">
          <span className="block text-sm leading-none font-medium">Ұзақтығы</span>
          <HoursStepper value={slot.hours} onChange={(hours) => pickSlot({ ...slot, hours })} />
        </div>
        <div className="col-span-2 space-y-2 sm:ml-auto">
          <Label htmlFor="map-zone">Аймақ</Label>
          <Select value={zone} onValueChange={(value) => setParam("zone", value === "all" ? null : value)}>
            <SelectTrigger id="map-zone" className="w-full sm:w-44">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Барлық аймақ</SelectItem>
              {(Object.keys(ZONES) as ZoneSlug[]).map((slug) => (
                <SelectItem key={slug} value={slug}>
                  {ZONES[slug].short}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="my-5 flex flex-wrap items-center justify-between gap-3">
        <MapLegend slotMode={Boolean(query)} />
        {computers.data && (
          <p className="font-medium" aria-live="polite">
            Бос орын: {free} / {visible.length}
          </p>
        )}
      </div>
      {mode === "slot" && !valid && (
        <p role="alert" className="text-warn mb-4">
          Бұл уақыт өтіп кетті. Картада қазіргі күй көрсетілген, кейінгі уақытты таңдаңыз.
        </p>
      )}

      {computers.isPending && <Loading className="lg:grid-cols-3" />}
      {computers.error && <ErrorState message={computers.error.message} retry={() => void computers.refetch()} />}
      {computers.data && (
        <ClubMap
          computers={computers.data}
          slotMode={Boolean(query)}
          selectedId={selectedId}
          zone={zone}
          onSelect={(computer) => setParam("pc", String(computer.id))}
        />
      )}
      <BookingSheet
        computer={computers.data?.find((c) => c.id === selectedId)}
        slot={slot}
        onSlot={setSlot}
        onClose={() => setParam("pc", null)}
      />
    </div>
  );
}
