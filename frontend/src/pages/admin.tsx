import { Pencil, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Bars, Meter } from "@/components/charts";
import {
  Dot,
  EmptyState,
  ErrorState,
  LiveBadge,
  Loading,
  Panel,
  RequireUser,
  Stat,
  ZoneBadge,
} from "@/components/common";
import { Confirm } from "@/components/confirm";
import { Field } from "@/components/field";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  type AdminBooking,
  type AdminStats,
  type AdminUser,
  api,
  type AuditItem,
  type Computer,
  type ManualStatus,
  useAction,
  useApi,
  useSession,
  type Zone,
} from "@/lib/api";
import { clubTime, dateTime, dayLabel, MANUAL, money, monthLabel, number, PHASE, ZONES } from "@/lib/format";

const GROUPS = { day: "Күн", week: "Апта", month: "Ай" };
type Group = keyof typeof GROUPS;

const ACTIONS: Record<string, string> = {
  "computer.create": "Компьютер қосылды",
  "computer.update": "Компьютер өзгертілді",
  "computer.status": "Күйі ауысты",
  "computer.delete": "Компьютер жойылды",
  "zone.price": "Тариф өзгерді",
  "booking.cancel": "Брон тоқтатылды",
  "user.update": "Пайдаланушы өзгертілді",
  "user.delete": "Пайдаланушы жойылды",
  "qa.run": "Тест іске қосылды",
};

function Overview() {
  const [group, setGroup] = useState<Group>("day");
  const stats = useApi<AdminStats>(`/admin/stats?group=${group}`);
  const series = stats.data?.series.map((p) => ({
    ...p,
    label: group === "month" ? monthLabel(p.period) : dayLabel(p.period),
  }));
  const topHours = stats.data?.top_computers[0]?.hours ?? 1;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs value={group} onValueChange={(value) => setGroup(value as Group)}>
          <TabsList aria-label="Кезең">
            {Object.entries(GROUPS).map(([id, label]) => (
              <TabsTrigger key={id} value={id}>
                {label}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
        {stats.data && <p className="text-muted-foreground text-sm">Соңғы {stats.data.period_days} күн</p>}
      </div>
      {stats.isPending && <Loading className="lg:grid-cols-3" />}
      {stats.error && <ErrorState message={stats.error.message} retry={() => void stats.refetch()} />}
      {stats.data && series && (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat label="Демо түсім" value={money(stats.data.revenue)} />
            <Stat label="Келу саны" value={number(stats.data.visits)} />
            <Stat label="Бірегей ойыншы" value={stats.data.unique_visitors} />
            <Stat label="Бас тартылған брон" value={stats.data.cancelled} />
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Келу саны">
              <Bars data={series} x="label" y="visits" name="Келу" color={ZONES.standard.color} />
            </Panel>
            <Panel title="Демо түсім, ₸">
              <Bars data={series} x="label" y="revenue" name="Түсім" format={money} />
            </Panel>
            <Panel title="Аймақтардың жүктелуі" aside="Мүмкін болған сағаттардан, %">
              <div className="space-y-5">
                {stats.data.zones.map((zone) => (
                  <Meter
                    key={zone.slug}
                    label={zone.name}
                    value={zone.load_percent}
                    text={`${number(zone.load_percent, 1)}%, ${number(zone.hours)} сағат, ${money(zone.revenue)}`}
                    color={ZONES[zone.slug].color}
                  />
                ))}
              </div>
            </Panel>
            <Panel title="Танымал компьютерлер" aside="Ойналған сағат бойынша">
              <div className="space-y-3">
                {stats.data.top_computers.map((pc) => (
                  <Meter
                    key={pc.label}
                    label={
                      <>
                        {pc.label} <span className="text-muted-foreground">{ZONES[pc.zone_slug].short}</span>
                      </>
                    }
                    value={(pc.hours / topHours) * 100}
                    text={`${pc.hours} сағат, ${pc.bookings} брон`}
                    color={ZONES[pc.zone_slug].color}
                  />
                ))}
              </div>
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}

function ComputerDialog({ computer, zones, onClose }: { computer: Computer | null; zones: Zone[]; onClose: () => void }) {
  const [zoneId, setZoneId] = useState(String(computer?.zone.id ?? zones[0].id));
  const save = useAction(
    (data: object) => api(`/admin/computers${computer ? `/${computer.id}` : ""}`, computer ? "PUT" : "POST", data),
    { success: computer ? "Компьютер сақталды" : "Компьютер қосылды", onSuccess: onClose, silent: true },
  );
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    save.mutate({
      ...form,
      zone_id: Number(zoneId),
      ram_gb: Number(form.ram_gb),
      monitor_hz: Number(form.monitor_hz),
      status: computer?.status ?? "available",
    });
  };
  const errors = save.error?.fields ?? {};
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{computer ? `${computer.label} өзгерту` : "Компьютер қосу"}</DialogTitle>
          <DialogDescription>Сақталған соң орын картада бірден көрінеді.</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2">
          <Field label="Атауы" name="label" placeholder="S-13" defaultValue={computer?.label} error={errors.label} />
          <div className="space-y-2">
            <Label htmlFor="pc-zone">Аймақ</Label>
            <Select value={zoneId} onValueChange={setZoneId}>
              <SelectTrigger id="pc-zone" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {zones.map((zone) => (
                  <SelectItem key={zone.id} value={String(zone.id)}>
                    {zone.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Field label="Процессор" name="cpu" defaultValue={computer?.cpu} error={errors.cpu} />
          <Field label="Видеокарта" name="gpu" defaultValue={computer?.gpu} error={errors.gpu} />
          <Field label="RAM, GB" name="ram_gb" type="number" defaultValue={computer?.ram_gb ?? 16} error={errors.ram_gb} />
          <Field
            label="Монитор, Гц"
            name="monitor_hz"
            type="number"
            defaultValue={computer?.monitor_hz ?? 165}
            error={errors.monitor_hz}
          />
          {save.error && Object.keys(errors).length === 0 && (
            <p role="alert" className="text-sm text-red-400 sm:col-span-2">
              {save.error.message}
            </p>
          )}
          <Button type="submit" className="action sm:col-span-2" disabled={save.isPending}>
            Сақтау
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Computers() {
  const computers = useApi<Computer[]>("/computers", { refetchInterval: 15_000 });
  const zones = useApi<Zone[]>("/zones");
  const [editing, setEditing] = useState<Computer | "new" | null>(null);
  const setStatus = useAction(
    ({ id, status }: { id: number; status: string }) =>
      api<{ label: string; status: ManualStatus; upcoming_bookings: number }>(`/admin/computers/${id}/status`, "PUT", {
        status,
      }),
    {
      success: (pc) => `${pc.label}: ${MANUAL[pc.status]}`,
      onSuccess: (pc) => {
        if (pc.status === "maintenance" && pc.upcoming_bookings) {
          toast.warning(`${pc.label} орнында ${pc.upcoming_bookings} аяқталмаған брон бар, ойыншыларды ескертіңіз`);
        }
      },
    },
  );
  const remove = useAction((id: number) => api(`/admin/computers/${id}`, "DELETE"), { success: "Компьютер жойылды" });
  if (computers.isPending || zones.isPending) return <Loading />;
  if (computers.error) return <ErrorState message={computers.error.message} retry={() => void computers.refetch()} />;
  return (
    <Panel
      title={`Компьютерлер: ${computers.data.length}`}
      aside={
        <Button className="action" onClick={() => setEditing("new")}>
          <Plus /> Компьютер қосу
        </Button>
      }
    >
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Атауы</TableHead>
            <TableHead>Аймақ</TableHead>
            <TableHead>Құрамы</TableHead>
            <TableHead>Картадағы күйі</TableHead>
            <TableHead>Әкімші күйі</TableHead>
            <TableHead className="text-right">Әрекет</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {computers.data.map((pc) => (
            <TableRow key={pc.id}>
              <TableCell className="font-display font-semibold">{pc.label}</TableCell>
              <TableCell>
                <ZoneBadge slug={pc.zone.slug} />
              </TableCell>
              <TableCell className="text-muted-foreground">
                {pc.gpu}, {pc.ram_gb} GB, {pc.monitor_hz} Гц
              </TableCell>
              <TableCell>
                <LiveBadge status={pc.live_status} />
              </TableCell>
              <TableCell>
                <Select value={pc.status} onValueChange={(status) => setStatus.mutate({ id: pc.id, status })}>
                  <SelectTrigger size="sm" className="w-60" aria-label={`${pc.label} күйі`}>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {Object.entries(MANUAL).map(([id, label]) => (
                      <SelectItem key={id} value={id}>
                        {label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </TableCell>
              <TableCell className="text-right whitespace-nowrap">
                <Button variant="ghost" size="icon" aria-label={`${pc.label} өзгерту`} onClick={() => setEditing(pc)}>
                  <Pencil />
                </Button>
                <Confirm
                  title={`${pc.label} жойылсын ба?`}
                  text="Орын картадан алынады. Бұрынғы брондар тарихта сақталады."
                  action="Жою"
                  onConfirm={() => remove.mutate(pc.id)}
                >
                  <Button variant="ghost" size="icon" aria-label={`${pc.label} жою`}>
                    <Trash2 />
                  </Button>
                </Confirm>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {editing && zones.data && (
        <ComputerDialog
          computer={editing === "new" ? null : editing}
          zones={zones.data}
          onClose={() => setEditing(null)}
        />
      )}
    </Panel>
  );
}

function Bookings() {
  const bookings = useApi<AdminBooking[]>("/admin/bookings", { refetchInterval: 30_000 });
  const [search, setSearch] = useState("");
  const [phase, setPhase] = useState("all");
  const cancel = useAction((id: number) => api(`/admin/bookings/${id}`, "DELETE"), { success: "Брон тоқтатылды" });
  if (bookings.isPending) return <Loading />;
  if (bookings.error) return <ErrorState message={bookings.error.message} retry={() => void bookings.refetch()} />;
  const needle = search.trim().toLowerCase();
  const rows = bookings.data.filter(
    (b) =>
      (phase === "all" || b.phase === phase) &&
      `${b.id} ${b.computer_label} ${b.user_name} ${b.user_email}`.toLowerCase().includes(needle),
  );
  return (
    <Panel title="Брондар" aside="Соңғы 200 жазба">
      <div className="mb-4 flex flex-wrap gap-3">
        <Input
          type="search"
          aria-label="Брон іздеу"
          placeholder="Ойыншы, орын немесе нөмір"
          className="w-full sm:w-72"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <Select value={phase} onValueChange={setPhase}>
          <SelectTrigger aria-label="Брон күйі" className="w-52">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Барлық күй</SelectItem>
            {Object.entries(PHASE).map(([id, item]) => (
              <SelectItem key={id} value={id}>
                {item.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      {rows.length === 0 && <EmptyState title="Сәйкес брон жоқ" />}
      {rows.length > 0 && (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>№</TableHead>
              <TableHead>Ойыншы</TableHead>
              <TableHead>Орын</TableHead>
              <TableHead>Уақыты</TableHead>
              <TableHead className="text-right">Құны</TableHead>
              <TableHead>Күйі</TableHead>
              <TableHead className="text-right">Әрекет</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((b) => (
              <TableRow key={b.id}>
                <TableCell className="tabular-nums">{b.id}</TableCell>
                <TableCell>
                  {b.user_name}
                  <div className="text-muted-foreground text-sm">{b.user_email}</div>
                </TableCell>
                <TableCell className="font-display font-semibold">{b.computer_label}</TableCell>
                <TableCell>
                  {dateTime(b.start_at)}–{clubTime(b.end_at)}
                </TableCell>
                <TableCell className="text-right tabular-nums">{money(b.total_price)}</TableCell>
                <TableCell>
                  <Dot color={PHASE[b.phase].color}>{PHASE[b.phase].label}</Dot>
                </TableCell>
                <TableCell className="text-right">
                  {(b.phase === "upcoming" || b.phase === "active") && (
                    <Confirm
                      title={`№${b.id} брон тоқтатылсын ба?`}
                      text={`${b.user_name}, ${b.computer_label}. Орын бірден босайды.`}
                      action="Бронды тоқтату"
                      onConfirm={() => cancel.mutate(b.id)}
                    >
                      <Button variant="secondary" size="sm">
                        Тоқтату
                      </Button>
                    </Confirm>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </Panel>
  );
}

function Users() {
  const { user: me } = useSession();
  const users = useApi<AdminUser[]>("/admin/users");
  const update = useAction(
    ({ id, ...body }: { id: number; role: string; is_active: boolean }) => api(`/admin/users/${id}`, "PUT", body),
    { success: "Пайдаланушы жаңартылды" },
  );
  const remove = useAction((id: number) => api(`/admin/users/${id}`, "DELETE"), { success: "Пайдаланушы жойылды" });
  if (users.isPending) return <Loading />;
  if (users.error) return <ErrorState message={users.error.message} retry={() => void users.refetch()} />;
  return (
    <Panel title={`Пайдаланушылар: ${users.data.length}`}>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Есімі</TableHead>
            <TableHead>Email</TableHead>
            <TableHead className="text-right">Брон саны</TableHead>
            <TableHead>Рөлі</TableHead>
            <TableHead>Белсенді</TableHead>
            <TableHead className="text-right">Әрекет</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {users.data.map((u) => {
            const self = u.id === me?.id;
            return (
              <TableRow key={u.id}>
                <TableCell className="font-medium">{u.name}</TableCell>
                <TableCell className="text-muted-foreground">{u.email}</TableCell>
                <TableCell className="text-right tabular-nums">{u.bookings_count}</TableCell>
                <TableCell>
                  <Select
                    value={u.role}
                    disabled={self}
                    onValueChange={(role) => update.mutate({ id: u.id, role, is_active: u.is_active })}
                  >
                    <SelectTrigger size="sm" className="w-32" aria-label={`${u.name} рөлі`}>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="user">Ойыншы</SelectItem>
                      <SelectItem value="admin">Әкімші</SelectItem>
                    </SelectContent>
                  </Select>
                </TableCell>
                <TableCell>
                  <Switch
                    checked={u.is_active}
                    disabled={self}
                    aria-label={`${u.name} белсенді`}
                    onCheckedChange={(is_active) => update.mutate({ id: u.id, role: u.role, is_active })}
                  />
                </TableCell>
                <TableCell className="text-right">
                  {!self && u.bookings_count === 0 && (
                    <Confirm
                      title={`${u.name} аккаунты жойылсын ба?`}
                      text="Аккаунтты қалпына келтіру мүмкін емес."
                      action="Аккаунтты жою"
                      onConfirm={() => remove.mutate(u.id)}
                    >
                      <Button variant="ghost" size="icon" aria-label={`${u.name} жою`}>
                        <Trash2 />
                      </Button>
                    </Confirm>
                  )}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </Panel>
  );
}

function Tariff({ zone }: { zone: Zone }) {
  const save = useAction(
    (price: number) => api<Zone>(`/admin/zones/${zone.id}`, "PUT", { price_per_hour: price }),
    { success: (z) => `${z.name}: ${money(z.price_per_hour)}/сағ`, silent: true },
  );
  return (
    <Panel title={zone.name}>
      <form
        noValidate
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(Number(new FormData(event.currentTarget).get("price")));
        }}
      >
        <Field
          label="Бір сағат құны, ₸"
          name="price"
          type="number"
          defaultValue={zone.price_per_hour}
          error={save.error?.message}
          hint="Жаңа брондарға ғана әсер етеді"
        />
        <Button type="submit" className="action" disabled={save.isPending}>
          Тарифті сақтау
        </Button>
      </form>
    </Panel>
  );
}

function Tariffs() {
  const zones = useApi<Zone[]>("/zones");
  if (zones.isPending) return <Loading className="lg:grid-cols-3" />;
  if (zones.error) return <ErrorState message={zones.error.message} retry={() => void zones.refetch()} />;
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      {zones.data.map((zone) => (
        <Tariff key={zone.id} zone={zone} />
      ))}
    </div>
  );
}

function Audit() {
  const log = useApi<AuditItem[]>("/admin/audit");
  if (log.isPending) return <Loading />;
  if (log.error) return <ErrorState message={log.error.message} retry={() => void log.refetch()} />;
  if (log.data.length === 0) return <EmptyState title="Журнал бос">Әкімші әрекеттері осында жазылады.</EmptyState>;
  return (
    <Panel title="Әкімші әрекеттерінің журналы">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Уақыты</TableHead>
            <TableHead>Әкімші</TableHead>
            <TableHead>Әрекет</TableHead>
            <TableHead>Мәліметі</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {log.data.map((item) => (
            <TableRow key={item.id}>
              <TableCell className="whitespace-nowrap">{dateTime(item.created_at)}</TableCell>
              <TableCell className="text-muted-foreground">{item.admin_email}</TableCell>
              <TableCell className="font-medium">{ACTIONS[item.action] ?? item.action}</TableCell>
              <TableCell>{item.details}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Panel>
  );
}

const SECTIONS = [
  ["overview", "Статистика", Overview],
  ["computers", "Компьютерлер", Computers],
  ["bookings", "Брондар", Bookings],
  ["users", "Пайдаланушылар", Users],
  ["tariffs", "Тарифтер", Tariffs],
  ["audit", "Журнал", Audit],
] as const;

export default function AdminPage() {
  const [params, setParams] = useSearchParams();
  return (
    <RequireUser admin>
      <div className="page pt-10">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h1>Әкімші панелі</h1>
          <Button asChild variant="secondary">
            <Link to="/qa">№8 зертханалық жұмыс</Link>
          </Button>
        </div>
        <Tabs
          value={params.get("tab") ?? "overview"}
          onValueChange={(tab) => setParams({ tab }, { replace: true })}
          className="mt-8"
        >
          <div className="no-scrollbar -mx-4 overflow-x-auto px-4">
            <TabsList>
              {SECTIONS.map(([id, label]) => (
                <TabsTrigger key={id} value={id}>
                  {label}
                </TabsTrigger>
              ))}
            </TabsList>
          </div>
          {SECTIONS.map(([id, , Section]) => (
            <TabsContent key={id} value={id} className="mt-4">
              <Section />
            </TabsContent>
          ))}
        </Tabs>
      </div>
    </RequireUser>
  );
}
