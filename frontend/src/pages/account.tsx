import { type FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { Avatar, AVATAR_COUNT } from "@/components/chladni";
import { Dot, EmptyState, ErrorState, Loading, Panel, RequireUser, Stat, ZoneBadge } from "@/components/common";
import { Confirm } from "@/components/confirm";
import { Field } from "@/components/field";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, type Booking, useAction, useApi, type User, type UserStats, useSession } from "@/lib/api";
import { clubTime, dateTime, money, number, PHASE } from "@/lib/format";
import { cn } from "@/lib/utils";

function ActiveBooking({ booking }: { booking: Booking }) {
  const cancel = useAction(() => api(`/bookings/${booking.id}`, "DELETE"), { success: "Брон тоқтатылды" });
  return (
    <li className="bg-card flex flex-wrap items-center justify-between gap-4 rounded-lg border p-4">
      <div className="flex items-center gap-4">
        <span className="font-display text-2xl font-semibold">{booking.computer_label}</span>
        <div>
          <div className="font-medium">
            {dateTime(booking.start_at)}–{clubTime(booking.end_at)}
          </div>
          <div className="text-muted-foreground text-sm">
            {booking.zone_name}, {money(booking.total_price)}
          </div>
        </div>
      </div>
      <div className="flex items-center gap-4">
        <Dot color={PHASE[booking.phase].color}>{PHASE[booking.phase].label}</Dot>
        {booking.phase === "upcoming" && (
          <Confirm
            title={`${booking.computer_label} броныннан бас тартасыз ба?`}
            text="Орын басқа ойыншыларға босайды. Демо төлем қайтарылды деп есептеледі."
            action="Броннан бас тарту"
            onConfirm={() => cancel.mutate(undefined)}
          >
            <Button variant="secondary" disabled={cancel.isPending}>
              Бас тарту
            </Button>
          </Confirm>
        )}
      </div>
    </li>
  );
}

function Bookings() {
  const bookings = useApi<Booking[]>("/bookings", { refetchInterval: 30_000 });
  if (bookings.isPending) return <Loading />;
  if (bookings.error) return <ErrorState message={bookings.error.message} retry={() => void bookings.refetch()} />;
  const active = bookings.data.filter((b) => b.phase === "upcoming" || b.phase === "active").reverse();
  const history = bookings.data.filter((b) => b.phase === "completed" || b.phase === "cancelled");
  return (
    <div className="space-y-10">
      <section>
        <h2 className="mb-4 text-xl sm:text-2xl">Белсенді брондар</h2>
        {active.length ? (
          <ul className="grid gap-3">
            {active.map((booking) => (
              <ActiveBooking key={booking.id} booking={booking} />
            ))}
          </ul>
        ) : (
          <EmptyState title="Алдағы брон жоқ">
            <Button asChild className="action">
              <Link to="/booking">Компьютерді брондау</Link>
            </Button>
          </EmptyState>
        )}
      </section>
      <section>
        <h2 className="mb-4 text-xl sm:text-2xl">Тарих</h2>
        {history.length ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Орын</TableHead>
                <TableHead>Аймақ</TableHead>
                <TableHead>Уақыты</TableHead>
                <TableHead className="text-right">Құны</TableHead>
                <TableHead>Күйі</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {history.map((b) => (
                <TableRow key={b.id}>
                  <TableCell className="font-medium">{b.computer_label}</TableCell>
                  <TableCell>
                    <ZoneBadge slug={b.zone_slug} />
                  </TableCell>
                  <TableCell>
                    {dateTime(b.start_at)}–{clubTime(b.end_at)}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{money(b.total_price)}</TableCell>
                  <TableCell>
                    <Dot color={PHASE[b.phase].color}>{PHASE[b.phase].label}</Dot>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <EmptyState title="Аяқталған ойын әзірге жоқ" />
        )}
      </section>
    </div>
  );
}

function Settings({ user }: { user: User }) {
  const [avatar, setAvatar] = useState(user.avatar);
  const profile = useAction(
    (data: { name: string; phone: string | null; avatar: number }) => api<User>("/me", "PUT", data),
    { success: "Профиль сақталды", silent: true },
  );
  const password = useAction(
    (data: { form: HTMLFormElement; body: unknown }) =>
      api("/me/password", "PUT", data.body).then(() => data.form.reset()),
    { success: "Құпиясөз ауыстырылды, басқа құрылғылардағы сессиялар жабылды", silent: true },
  );
  const saveProfile = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    profile.mutate({ name: String(form.get("name")), phone: String(form.get("phone")) || null, avatar });
  };
  const savePassword = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    password.mutate({ form, body: Object.fromEntries(new FormData(form)) });
  };
  const passwordErrors = password.error?.fields ?? {};
  const profileFields = profile.error?.fields ?? {};
  const profileProblem = profile.error && !profileFields.name && !profileFields.phone && profile.error.message;
  const passwordProblem =
    password.error &&
    password.error.status !== 400 &&
    !passwordErrors.current_password &&
    !passwordErrors.new_password &&
    password.error.message;

  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Panel title="Профиль">
        <form onSubmit={saveProfile} noValidate className="space-y-5">
          <fieldset>
            <legend className="mb-2 text-sm font-medium">Аватар</legend>
            <div className="flex flex-wrap gap-2">
              {Array.from({ length: AVATAR_COUNT }, (_, index) => (
                <button
                  key={index}
                  type="button"
                  aria-label={`Аватар ${index + 1}`}
                  aria-pressed={avatar === index}
                  onClick={() => setAvatar(index)}
                  className={cn(
                    "focus-visible:ring-ring rounded-full p-0.5 ring-2 ring-transparent outline-none",
                    avatar === index && "ring-primary",
                  )}
                >
                  <Avatar index={index} className="block size-12" />
                </button>
              ))}
            </div>
          </fieldset>
          <Field label="Есіміңіз" name="name" defaultValue={user.name} error={profile.error?.fields.name} />
          <Field
            label="Телефон"
            name="phone"
            type="tel"
            placeholder="+7 700 000 00 00"
            defaultValue={user.phone ?? ""}
            hint="Міндетті емес"
            error={profile.error?.fields.phone}
          />
          {profileProblem && (
            <p role="alert" className="text-sm text-red-400">
              {profileProblem}
            </p>
          )}
          <Button type="submit" className="action" disabled={profile.isPending}>
            Профильді сақтау
          </Button>
        </form>
      </Panel>
      <Panel title="Құпиясөз">
        <form onSubmit={savePassword} noValidate className="space-y-5">
          <Field
            label="Қазіргі құпиясөз"
            name="current_password"
            type="password"
            autoComplete="current-password"
            error={
              passwordErrors.current_password ?? (password.error?.status === 400 ? password.error.message : undefined)
            }
          />
          <Field
            label="Жаңа құпиясөз"
            name="new_password"
            type="password"
            autoComplete="new-password"
            hint="Кемінде 8 таңба, әріп пен сан болсын"
            error={passwordErrors.new_password}
          />
          {passwordProblem && (
            <p role="alert" className="text-sm text-red-400">
              {passwordProblem}
            </p>
          )}
          <Button type="submit" variant="secondary" disabled={password.isPending}>
            Құпиясөзді ауыстыру
          </Button>
        </form>
      </Panel>
    </div>
  );
}

function Account() {
  const { user } = useSession();
  const stats = useApi<UserStats>("/me/stats");
  if (!user) return null;
  return (
    <div className="page pt-10">
      <div className="flex items-center gap-5">
        <Avatar index={user.avatar} className="size-20" />
        <div className="min-w-0">
          <h1 className="truncate">{user.name}</h1>
          <p className="text-muted-foreground truncate">{user.email}</p>
        </div>
      </div>
      <div className="my-8 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Белсенді брон" value={stats.data?.active_bookings ?? "–"} />
        <Stat label="Ойналған сағат" value={stats.data ? number(stats.data.hours_played, 1) : "–"} />
        <Stat label="Жалпы шығын" value={stats.data ? money(stats.data.total_spent) : "–"} note="Демо төлемдер" />
        <Stat label="Сүйікті аймақ" value={stats.data?.favorite_zone ?? "–"} />
      </div>
      <Tabs defaultValue="bookings">
        <TabsList className="mb-6">
          <TabsTrigger value="bookings">Брондар</TabsTrigger>
          <TabsTrigger value="settings">Аккаунт баптаулары</TabsTrigger>
        </TabsList>
        <TabsContent value="bookings">
          <Bookings />
        </TabsContent>
        <TabsContent value="settings">
          <Settings user={user} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

export default function AccountPage() {
  return (
    <RequireUser>
      <Account />
    </RequireUser>
  );
}
