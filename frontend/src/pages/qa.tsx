import { Download, Loader2, Play, Square } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Bars, Donut, Lines, Meter } from "@/components/charts";
import { EmptyState, ErrorState, EvidenceBadge, Loading, Panel, RunBadge, Stat } from "@/components/common";
import { Architecture, Pipeline } from "@/components/diagrams";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  ApiError,
  api,
  type LoadPoint,
  type LoadStage,
  type QaRun,
  type QaState,
  type QaSummary,
  type QaTask,
  queryClient,
  type TestCase,
  useAction,
  useApi,
  useSession,
} from "@/lib/api";
import { dateTime, number, ZONES } from "@/lib/format";
import { cn } from "@/lib/utils";
import findings from "../../../docs/findings.json";

const ms = (value: number) => `${number(value)} мс`;
const CYAN = ZONES.standard.color;
const VIOLET = ZONES.pro.color;
const PINK = ZONES.vip.color;

function Verdict({ ok }: { ok: boolean }) {
  return <span className={cn("font-semibold", ok ? "text-ok" : "text-bad")}>{ok ? "PASS" : "FAIL"}</span>;
}

function Elapsed({ since }: { since: string }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = Math.max(0, Math.round((now - Date.parse(since)) / 1000));
  return (
    <span className="tabular-nums">
      {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}
    </span>
  );
}

function RunnerPanel() {
  const tasks = useApi<{ enabled: boolean; tasks: QaTask[] }>("/qa/tasks");
  const state = useApi<QaState>("/qa/state", { refetchInterval: (query) => (query.state.data?.busy ? 1000 : 5000) });
  const start = useAction((task: string) => api<QaState>("/qa/runs", "POST", { task }));
  const cancel = useAction(() => api("/qa/cancel", "POST"), { success: "Тест тоқтатылуда" });
  const log = useRef<HTMLPreElement>(null);
  const seen = useRef<string | null | undefined>(undefined);
  const busy = state.data?.busy ?? false;
  const lastId = state.data?.last_id;
  const lastStatus = state.data?.last_status;

  useEffect(() => {
    log.current?.scrollTo(0, log.current.scrollHeight);
  }, [state.data?.log.length]);
  useEffect(() => {
    if (lastId === undefined) return;
    if (seen.current !== undefined && lastId && lastId !== seen.current) {
      void queryClient.invalidateQueries();
      if (lastStatus === "passed") toast.success("Тест сәтті аяқталды");
      else if (lastStatus === "cancelled") toast.info("Тест тоқтатылды");
      else toast.error("Тест қатемен аяқталды, тарихты қараңыз");
    }
    seen.current = lastId;
  }, [lastId, lastStatus]);

  if (!tasks.data) return null;
  if (!tasks.data.enabled) {
    return <EmptyState title="Тест іске қосу өшірулі">Ол тек жергілікті әзірлеу режимінде жұмыс істейді.</EmptyState>;
  }
  const blocked = busy || start.isPending;
  const all = tasks.data.tasks.find((t) => t.id === "all");
  const groups = [
    ["Тест түрлері", tasks.data.tasks.filter((t) => t.id !== "all" && !t.id.startsWith("load"))],
    ["Жүктемелік тест (Locust)", tasks.data.tasks.filter((t) => t.id.startsWith("load"))],
  ] as const;
  const running = tasks.data.tasks.find((t) => t.id === state.data?.task);

  return (
    <Panel>
      <div className="grid gap-x-10 gap-y-6 lg:grid-cols-[auto_1fr_1fr]">
        <div>
          <Button size="lg" className="action cut h-14 px-7 text-base" disabled={blocked} onClick={() => start.mutate("all")}>
            {blocked ? <Loader2 className="animate-spin" /> : <Play />} Барлық тесттерді іске қосу
          </Button>
          <p className="text-muted-foreground mt-2 max-w-72 text-sm">
            {all?.estimate}. Жүктемелік тест ұзақ болғандықтан бөлек іске қосылады.
          </p>
        </div>
        {groups.map(([title, items]) => (
          <div key={title}>
            <p className="mb-2 text-sm font-medium">{title}</p>
            <div className="flex max-w-md flex-wrap gap-1.5">
              {items.map((t) => (
                <Button
                  key={t.id}
                  variant="secondary"
                  size="sm"
                  disabled={blocked}
                  title={`${t.description} (${t.estimate})`}
                  onClick={() => start.mutate(t.id)}
                >
                  {t.title}
                </Button>
              ))}
            </div>
          </div>
        ))}
      </div>
      {state.data && state.data.log.length + Number(busy) > 0 && (
        <div className="mt-6">
          <div className="mb-2 flex items-center justify-between gap-3">
            <p className="font-medium">
              {running?.title}{" "}
              {busy && state.data.started_at ? (
                <Elapsed since={state.data.started_at} />
              ) : (
                state.data.last_status && <RunBadge status={state.data.last_status} />
              )}
            </p>
            {busy && (
              <Button variant="secondary" size="sm" onClick={() => cancel.mutate(undefined)}>
                <Square /> Тоқтату
              </Button>
            )}
          </div>
          <pre
            ref={log}
            tabIndex={0}
            aria-label="Тест журналы"
            className="bg-background h-56 overflow-auto rounded-md border p-3 font-mono text-xs leading-relaxed"
          >
            {state.data.log.join("\n") || "Іске қосылуда…"}
          </pre>
        </div>
      )}
    </Panel>
  );
}

function Criteria({ data }: { data: QaSummary }) {
  return (
    <Panel title="Бағалау критерийлері" aside="Баллды оқытушы қояды, мұнда тек дәлел көрсетілген">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>№</TableHead>
            <TableHead>Критерий</TableHead>
            <TableHead className="text-right">Ең жоғары балл</TableHead>
            <TableHead>Күйі</TableHead>
            <TableHead>Дәлел</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.criteria.map((c) => (
            <TableRow key={c.number}>
              <TableCell>{c.number}</TableCell>
              <TableCell className="font-medium">{c.title}</TableCell>
              <TableCell className="text-right tabular-nums">{c.max_points}</TableCell>
              <TableCell>
                <EvidenceBadge status={c.status} />
              </TableCell>
              <TableCell className="text-muted-foreground">{c.evidence}</TableCell>
            </TableRow>
          ))}
          <TableRow>
            <TableCell />
            <TableCell className="font-semibold">Барлығы</TableCell>
            <TableCell className="text-right font-semibold">100</TableCell>
            <TableCell colSpan={2} />
          </TableRow>
        </TableBody>
      </Table>
    </Panel>
  );
}

function CaseTable({ cases }: { cases: TestCase[] }) {
  if (!cases.length) return <EmptyState title="Бұл санаттағы тест әлі іске қосылмаған" />;
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Тест</TableHead>
          <TableHead className="text-right">Уақыты</TableHead>
          <TableHead>Нәтиже</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {cases.map((c) => (
          <TableRow key={c.category + c.name}>
            <TableCell className="whitespace-normal">
              {c.title}
              {c.message && <pre className="mt-2 text-xs whitespace-pre-wrap text-red-400">{c.message}</pre>}
            </TableCell>
            <TableCell className="text-right tabular-nums">{number(c.seconds * 1000)} мс</TableCell>
            <TableCell>
              {c.outcome === "skipped" ? <span className="text-off">SKIP</span> : <Verdict ok={c.outcome === "passed"} />}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function ApiSection({ cases }: { cases: TestCase[] }) {
  const rows = cases.flatMap((c) => c.http.map((h, i) => ({ ...h, title: c.title, ok: c.outcome === "passed", key: `${c.name}-${i}` })));
  if (!rows.length) return <EmptyState title="API тесттері әлі іске қосылмаған" />;
  return (
    <Panel title="REST API интеграциялық тесттері" aside={`${cases.length} тест, ${rows.length} HTTP сұраныс`}>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Тест атауы</TableHead>
            <TableHead>Method</TableHead>
            <TableHead>Endpoint</TableHead>
            <TableHead className="text-right">Күтілген</TableHead>
            <TableHead className="text-right">Нақты</TableHead>
            <TableHead className="text-right">Уақыты</TableHead>
            <TableHead>Нәтиже</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.key}>
              <TableCell>{r.title}</TableCell>
              <TableCell className="font-semibold">{r.method}</TableCell>
              <TableCell className="text-muted-foreground">{r.endpoint}</TableCell>
              <TableCell className="text-right tabular-nums">{r.expected}</TableCell>
              <TableCell className="text-right tabular-nums">{r.actual}</TableCell>
              <TableCell className="text-right tabular-nums">{number(r.ms, 1)} мс</TableCell>
              <TableCell>
                <Verdict ok={r.ok} />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Panel>
  );
}

function loadConclusion(stages: LoadStage[], limits: QaSummary["load_limits"]) {
  const first = stages[0];
  const last = stages[stages.length - 1];
  const failed = stages.filter((s) => !s.passed);
  const verdict = failed.length
    ? `${failed.map((s) => s.users).join(", ")} пайдаланушыда шектен асты (P95 ${limits.p95_ms} мс, қате ${limits.error_percent}%).`
    : `Барлық өлшенген кезең шектен аспады (P95 ${limits.p95_ms} мс, қате ${limits.error_percent}%).`;
  if (first === last) return verdict;
  return `${verdict} Пайдаланушы саны ${first.users}-тен ${last.users}-ге өскенде P95 ${ms(first.p95_ms)} мәнінен ${ms(last.p95_ms)} мәніне, сервердің орташа CPU жүктемесі ${number(first.cpu_avg, 1)}% мәнінен ${number(last.cpu_avg, 1)}% мәніне өзгерді.`;
}

function LoadSection({ data, runs }: { data: QaSummary; runs?: QaRun[] }) {
  const [users, setUsers] = useState<number>();
  const stages = data.load;
  if (!stages.length) return <EmptyState title="Жүктемелік тест әлі іске қосылмаған" />;
  const stage = stages.find((s) => s.users === users) ?? stages[stages.length - 1];
  const bars = stages.map((s) => ({ ...s, label: `${s.users}` }));
  const line = (key: keyof LoadPoint & string, name: string, color: string) => ({ key, name, color });
  const second = (t: ReactNode) => `${t}-секунд`;
  const history = runs?.filter((r) => r.load.length) ?? [];
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Panel title="Қорытынды" className="lg:col-span-3">
        <p className="max-w-[80ch] leading-relaxed">{loadConclusion(stages, data.load_limits)}</p>
      </Panel>
      <Panel title="P95 жауап уақыты, мс" aside="Пайдаланушы саны">
        <Bars data={bars} x="label" y="p95_ms" name="P95" color={VIOLET} format={ms} labels />
      </Panel>
      <Panel title="Секундтағы сұраныс" aside="Пайдаланушы саны">
        <Bars data={bars} x="label" y="rps" name="RPS" color={CYAN} labels />
      </Panel>
      <Panel title="Орташа CPU, %" aside="Бөлінген 2 ядродан">
        <Bars data={bars} x="label" y="cpu_avg" name="CPU" color={PINK} format={(v) => `${number(v, 1)}%`} labels />
      </Panel>
      <Panel title="Кезеңдерді салыстыру" className="lg:col-span-3">
        <Table>
          <TableHeader>
            <TableRow>
              {["Пайдаланушы", "Ұзақтығы", "Сұраныс", "Орташа", "P95", "Ең баяу", "RPS", "Throughput", "Қате", "CPU орт./макс.", "RAM макс.", "Нәтиже"].map((h) => (
                <TableHead key={h}>{h}</TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody className="tabular-nums">
            {stages.map((s) => (
              <TableRow key={s.users}>
                <TableCell className="font-semibold">{s.users}</TableCell>
                <TableCell>{s.seconds / 60} мин</TableCell>
                <TableCell>{number(s.requests)}</TableCell>
                <TableCell>{ms(s.avg_ms)}</TableCell>
                <TableCell>{ms(s.p95_ms)}</TableCell>
                <TableCell>{ms(s.max_ms)}</TableCell>
                <TableCell>{number(s.rps, 1)}</TableCell>
                <TableCell>{number(s.throughput_kbs)} КБ/с</TableCell>
                <TableCell>{number(s.error_percent, 2)}%</TableCell>
                <TableCell>
                  {number(s.cpu_avg)}% / {number(s.cpu_max)}%
                </TableCell>
                <TableCell>{number(s.ram_max)} МБ</TableCell>
                <TableCell>
                  <Verdict ok={s.passed} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Panel>
      <div className="flex flex-wrap items-center gap-2 lg:col-span-3" role="group" aria-label="Кезең">
        <span className="mr-2 font-medium">Уақыт бойынша:</span>
        {stages.map((s) => (
          <Button
            key={s.users}
            size="sm"
            variant={s === stage ? "default" : "secondary"}
            aria-pressed={s === stage}
            onClick={() => setUsers(s.users)}
          >
            {s.users} пайдаланушы
          </Button>
        ))}
      </div>
      <Panel title="Жауап уақыты, мс" className="lg:col-span-3">
        <Lines
          data={stage.series}
          x="t"
          title={second}
          format={ms}
          series={[line("median", "Медиана", CYAN), line("p95", "P95", VIOLET)]}
        />
      </Panel>
      <Panel title="RPS">
        <Lines data={stage.series} x="t" title={second} height={180} series={[line("rps", "RPS", CYAN)]} />
      </Panel>
      <Panel title="CPU, %">
        <Lines data={stage.series} x="t" title={second} height={180} series={[line("cpu", "CPU", PINK)]} />
      </Panel>
      <Panel title="RAM, МБ">
        <Lines data={stage.series} x="t" title={second} height={180} series={[line("ram", "RAM", VIOLET)]} />
      </Panel>
      {history.length > 0 && (
        <Panel title="Жүктемелік тест тарихы" className="lg:col-span-3">
          <History runs={history} />
        </Panel>
      )}
    </div>
  );
}

function SecuritySection({ data, cases }: { data: QaSummary; cases: TestCase[] }) {
  const { bandit } = data;
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Panel title="Bandit статикалық талдауы">
        {bandit ? (
          <>
            <div className="grid grid-cols-3 gap-3">
              <Stat label="High" value={bandit.high} />
              <Stat label="Medium" value={bandit.medium} />
              <Stat label="Low" value={bandit.low} />
            </div>
            <p className="text-muted-foreground mt-4 text-sm">
              {number(bandit.lines)} жол Python коды тексерілді. Қаралып, nosec белгісімен ақталған жер: {bandit.suppressed}{" "}
              (бекітілген аргументпен процесс ашу және демо деректер генераторы).
            </p>
            {bandit.issues.map((i) => (
              <p key={i.file + i.line} className="mt-2 text-sm">
                {i.severity} {i.id}: {i.text} ({i.file}:{i.line})
              </p>
            ))}
          </>
        ) : (
          <EmptyState title="Bandit әлі іске қосылмаған" />
        )}
      </Panel>
      <Panel title="Анықталған мәселелер және түзетулер">
        <ul className="space-y-4">
          {findings.map((f) => (
            <li key={f.title} className="border-ok border-l-2 pl-4">
              <p className="font-medium">{f.title}</p>
              <p className="text-muted-foreground mt-1 text-sm">{f.detected}</p>
              <p className="mt-1 text-sm">
                <span className="text-ok font-medium">Түзетілді: </span>
                {f.fix}
              </p>
            </li>
          ))}
        </ul>
      </Panel>
      <Panel title="Қорғаныс тесттері" className="lg:col-span-2">
        <CaseTable cases={cases} />
      </Panel>
    </div>
  );
}

function AutoSection({ data }: { data: QaSummary }) {
  const { coverage, tests } = data;
  const [category, setCategory] = useState("unit");
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Panel title="Тест санаттары">
        <div className="space-y-4">
          {tests.categories.map((c) => (
            <Meter
              key={c.id}
              label={c.title}
              value={c.total ? (c.passed / c.total) * 100 : 0}
              text={c.total ? `${c.passed}/${c.total}, ${c.run_at ? dateTime(c.run_at) : ""}` : "іске қосылмаған"}
              color={c.failed ? "var(--bad)" : "var(--ok)"}
            />
          ))}
        </div>
      </Panel>
      <Panel title="Код қамтуы" aside={coverage && `Бизнес-логика ${number(coverage.business, 1)}%, барлығы ${number(coverage.total, 1)}%`}>
        {coverage ? (
          <div className="max-h-96 space-y-3 overflow-y-auto pr-3" tabIndex={0} aria-label="Файлдар бойынша қамту">
            {coverage.files.map((f) => (
              <Meter key={f.file} label={f.file} value={f.percent} text={`${number(f.percent, 1)}%`} color={VIOLET} />
            ))}
          </div>
        ) : (
          <EmptyState title="Қамту «Барлық тесттер» іске қосылғанда есептеледі" />
        )}
      </Panel>
      <Panel title="Тесттер тізімі" className="lg:col-span-2">
        <div className="mb-4 flex flex-wrap gap-1.5" role="group" aria-label="Санат">
          {tests.categories.map((c) => (
            <Button
              key={c.id}
              size="sm"
              variant={c.id === category ? "default" : "secondary"}
              aria-pressed={c.id === category}
              onClick={() => setCategory(c.id)}
            >
              {c.title}
            </Button>
          ))}
        </div>
        <CaseTable cases={data.cases.filter((c) => c.category === category)} />
      </Panel>
    </div>
  );
}

function History({ runs }: { runs: QaRun[] }) {
  if (!runs.length) return <EmptyState title="Іске қосу тарихы бос" />;
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Уақыты</TableHead>
          <TableHead>Тапсырма</TableHead>
          <TableHead>Нәтижесі</TableHead>
          <TableHead className="text-right">Ұзақтығы</TableHead>
          <TableHead>Күйі</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {runs.map((r) => (
          <TableRow key={r.id}>
            <TableCell className="whitespace-nowrap">{dateTime(r.started_at)}</TableCell>
            <TableCell className="font-medium">{r.title}</TableCell>
            <TableCell className="text-muted-foreground whitespace-normal">
              {r.error}
              {r.total > 0 && `${r.passed}/${r.total} тест`}
              {r.load.map((s) => `${s.users} пайд.: P95 ${ms(s.p95_ms)}, ${number(s.rps, 1)} RPS`).join("; ")}
            </TableCell>
            <TableCell className="text-right tabular-nums">{number(r.seconds, 1)} сек</TableCell>
            <TableCell>
              <RunBadge status={r.status} />
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

const CONNECT = [
  "GitHub сайтында бос репозиторий ашыңыз.",
  "Жоба бумасында git init орындап, файлдарды commit жасаңыз. .env файлы .gitignore арқылы сыртта қалады.",
  "git remote add origin <репозиторий адресі> және git push -u origin main.",
  "Actions бетінде «Tests» workflow өзі басталады, нәтижесі осы жерде көрінеді (gh CLI орнатылған болса).",
];

function ReportButton({ kind }: { kind: string }) {
  const download = useAction(
    async () => {
      const response = await fetch(`/api/qa/report/${kind}`);
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new ApiError(response.status, body?.detail ?? "Есеп жасалмады");
      }
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = `VIBRANIUM_GAME_HUB_esep.${kind}`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
    },
    { success: "Есеп жүктелді" },
  );
  return (
    <Button variant="secondary" disabled={download.isPending} onClick={() => download.mutate(undefined)}>
      {download.isPending ? <Loader2 className="animate-spin" /> : <Download />} Есеп, {kind.toUpperCase()}
    </Button>
  );
}

export default function QaPage() {
  const [params, setParams] = useSearchParams();
  const { user } = useSession();
  const admin = user?.role === "admin";
  const summary = useApi<QaSummary>("/qa/summary");
  const runs = useApi<QaRun[]>("/qa/runs", { enabled: admin });
  const data = summary.data;
  const cases = (category: string) => data?.cases.filter((c) => c.category === category) ?? [];
  const bandit = data?.bandit;

  return (
    <div className="page space-y-4 pt-10">
      <div className="flex flex-wrap items-end justify-between gap-4 pb-4">
        <div>
          <h1>QA Testing Center</h1>
          <p className="text-muted-foreground mt-2">
            №8 зертханалық жұмыс. Барлық сан осы жүйеде нақты іске қосылған тесттерден алынған.
          </p>
        </div>
        {admin && (
          <div className="flex gap-2">
            {["pdf", "docx"].map((kind) => (
              <ReportButton key={kind} kind={kind} />
            ))}
          </div>
        )}
      </div>

      {admin ? (
        <RunnerPanel />
      ) : (
        <p className="bg-card rounded-lg border p-4">
          Тест іске қосу мен есепті жүктеу әкімшіге ашық.{" "}
          <Link to="/login?next=/qa" className="text-cyan font-medium underline underline-offset-4">
            Әкімші ретінде кіру
          </Link>
        </p>
      )}

      {summary.isPending && <Loading className="lg:grid-cols-3" />}
      {summary.error && <ErrorState message={summary.error.message} retry={() => void summary.refetch()} />}
      {data?.warnings.map((text) => (
        <p key={text} role="alert" className="text-warn rounded-lg border p-4">
          {text}
        </p>
      ))}
      {data && (
        <>
          <div className="grid gap-4 lg:grid-cols-[2fr_3fr]">
            <Panel className="grid place-items-center">
              <Donut
                parts={[
                  { name: "Сәтті", value: data.tests.passed, color: "#22c55e" },
                  { name: "Сәтсіз", value: data.tests.failed, color: "#ef4444" },
                  { name: "Өткізілді", value: data.tests.skipped, color: "#8286a0" },
                ]}
                center={
                  <>
                    <span className="font-display text-4xl font-bold">
                      {data.tests.pass_rate === null ? "–" : `${number(data.tests.pass_rate, 1)}%`}
                    </span>
                    <span className="text-muted-foreground text-sm">өту үлесі</span>
                  </>
                }
              />
            </Panel>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <Stat label="Барлық тест" value={data.tests.total} />
              <Stat label="Сәтті" value={data.tests.passed} />
              <Stat label="Сәтсіз" value={data.tests.failed} />
              <Stat
                label="Test Coverage"
                value={data.coverage ? `${number(data.coverage.business, 1)}%` : "–"}
                note={data.coverage && `Бүкіл backend: ${number(data.coverage.total, 1)}%`}
              />
              <Stat
                label="Орташа жауап"
                value={data.avg_response_ms === null ? "–" : ms(data.avg_response_ms)}
                note="Locust өлшемі"
              />
              <Stat
                label="Қауіпсіздік"
                value={bandit ? `${bandit.high + bandit.medium + bandit.low} ескерту` : "–"}
                note={`${cases("security").filter((c) => c.outcome === "passed").length}/${cases("security").length} қорғаныс тесті`}
              />
            </div>
          </div>

          <Criteria data={data} />

          <Tabs
            value={params.get("tab") ?? "architecture"}
            onValueChange={(tab) => setParams({ tab }, { replace: true, preventScrollReset: true })}
            className="pt-6"
          >
            <div className="no-scrollbar -mx-4 overflow-x-auto px-4">
              <TabsList>
                {[
                  ["architecture", "1. Архитектура"],
                  ["api", "2. REST API"],
                  ["database", "3. Деректер қоры"],
                  ["load", "4. Жүктеме"],
                  ["security", "5. Қауіпсіздік"],
                  ["auto", "6. Автотесттер"],
                  ["ci", "7. CI/CD"],
                  ["history", "8. Есеп және тарих"],
                ].map(([id, label]) => (
                  <TabsTrigger key={id} value={id}>
                    {label}
                  </TabsTrigger>
                ))}
              </TabsList>
            </div>
            <TabsContent value="architecture">
              <Panel title="Жүйе архитектурасы" aside="Компонентті басыңыз">
                <Architecture />
              </Panel>
            </TabsContent>
            <TabsContent value="api">
              <ApiSection cases={cases("api")} />
            </TabsContent>
            <TabsContent value="database">
              <Panel title="SQLite тесттері" aside="Әр тест бөлек уақытша базада">
                <CaseTable cases={cases("database")} />
              </Panel>
            </TabsContent>
            <TabsContent value="load">
              <LoadSection data={data} runs={runs.data} />
            </TabsContent>
            <TabsContent value="security">
              <SecuritySection data={data} cases={cases("security")} />
            </TabsContent>
            <TabsContent value="auto">
              <AutoSection data={data} />
            </TabsContent>
            <TabsContent value="ci">
              <Panel title="CI/CD Pipeline" aside=".github/workflows/test.yml, push және pull request">
                <Pipeline ci={data.ci} />
                {!data.ci.connected && (
                  <>
                    <h4 className="mt-8 mb-3 font-medium">GitHub қосу</h4>
                    <ol className="text-muted-foreground list-decimal space-y-1.5 pl-5">
                      {CONNECT.map((step) => (
                        <li key={step}>{step}</li>
                      ))}
                    </ol>
                  </>
                )}
              </Panel>
            </TabsContent>
            <TabsContent value="history">
              <Panel title="Тестілеу тарихы" aside="reports/runs бумасында сақталады">
                {admin ? <History runs={runs.data ?? []} /> : <EmptyState title="Тарих әкімшіге ашық" />}
              </Panel>
            </TabsContent>
          </Tabs>
        </>
      )}
    </div>
  );
}
