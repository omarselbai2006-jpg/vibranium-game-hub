import { AnimatePresence, motion } from "framer-motion";
import { ChevronLeft, ChevronRight, Expand, MessageSquareText, Shrink } from "lucide-react";
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Bars, Donut } from "@/components/charts";
import { ChladniFigure } from "@/components/chladni";
import { ErrorState, EvidenceBadge, Loading, Mark } from "@/components/common";
import { Architecture, Pipeline } from "@/components/diagrams";
import { Button } from "@/components/ui/button";
import { type QaSummary, useApi } from "@/lib/api";
import { number, ZONES } from "@/lib/format";
import { cn } from "@/lib/utils";
import speech from "../../../docs/speech.md?raw";

// Әр «## » бөлімі бір слайдтың мәтіні
const NOTES = speech
  .split(/^## .*$/m)
  .slice(1)
  .map((part) => part.trim());

const FEATURES = [
  ["/booking", "Интерактивті карта", "30 орын, төрт күй, таңдалған уақыттағы бос орындар"],
  ["/booking", "Онлайн брондау", "Күн, уақыт, ұзақтық, автоматты баға, қиылысудан қорғау"],
  ["/games", "Ойын каталогы", "10 ойын, іздеу, санат және аймақ сүзгісі"],
  ["/account", "Жеке кабинет", "Белсенді брондар, тарих, ойналған сағат, профиль"],
  ["/admin", "Әкімші панелі", "Компьютерлер, пайдаланушылар, тарифтер, статистика, журнал"],
  ["/qa", "QA Testing Center", "Сегіз критерий, нақты тест іске қосу, PDF және DOCX есеп"],
];

const STACK = [
  ["Frontend", "React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Framer Motion, Recharts"],
  ["Backend", "Python, FastAPI, Pydantic, SQLAlchemy, JWT, Argon2id"],
  ["Деректер қоры", "SQLite (WAL), Alembic миграциялары, SQL триггерлер"],
  ["Тестілеу", "pytest, pytest-cov, Playwright, Locust, Bandit"],
  ["CI/CD", "GitHub Actions, ruff, mypy, ESLint"],
];

function Title({ children }: { children: ReactNode }) {
  return <h2 className="mb-[4vh] text-3xl sm:text-5xl">{children}</h2>;
}

function buildSlides(data: QaSummary): ReactNode[] {
  const { tests, coverage, bandit, load } = data;
  const last = load[load.length - 1];
  const bars = load.map((s) => ({ ...s, label: `${s.users}` }));
  return [
    <div key="title" className="max-w-4xl">
      <Mark className="size-20" />
      <h1 className="font-brand mt-8 text-5xl font-bold sm:text-7xl">VIBRANIUM GAME HUB</h1>
      <p className="mt-6 text-xl sm:text-2xl">Компьютерлік клубты басқару және орындарды онлайн брондау жүйесі</p>
      <p className="text-muted-foreground mt-10 text-lg">№8 зертханалық жұмыс. Орындаған: Селбай Омар</p>
    </div>,
    <div key="goal" className="max-w-4xl">
      <Title>Жұмыстың мақсаты</Title>
      <p className="text-xl leading-relaxed sm:text-2xl">
        Нақты жұмыс істейтін ақпараттық жүйе құрып, оны сегіз бағыт бойынша тексеру: архитектура, API, деректер қоры,
        жүктеме, қауіпсіздік, автотесттер, CI/CD және есеп.
      </p>
      <p className="text-muted-foreground mt-8 text-xl leading-relaxed">
        Шешілетін мәселе: клубта орынның бос-бос еместігі алдын ала белгісіз, ал қолмен жазу бір орынды екі адамға беріп
        қоюы мүмкін.
      </p>
    </div>,
    <div key="features">
      <Title>Жүйе не істейді</Title>
      <ul className="grid gap-x-12 gap-y-7 sm:grid-cols-2">
        {FEATURES.map(([to, title, text]) => (
          <li key={title}>
            <Link to={to} className="font-display text-xl font-semibold underline-offset-4 hover:underline sm:text-2xl">
              {title}
            </Link>
            <p className="text-muted-foreground mt-1 sm:text-lg">{text}</p>
          </li>
        ))}
      </ul>
    </div>,
    <div key="architecture">
      <Title>Архитектура</Title>
      <div className="max-w-5xl overflow-x-auto">
        <Architecture plain />
      </div>
    </div>,
    <div key="stack">
      <Title>Технологиялар</Title>
      <dl className="grid max-w-5xl gap-y-6">
        {STACK.map(([name, items]) => (
          <div key={name} className="grid gap-1 border-b pb-5 sm:grid-cols-[14rem_1fr]">
            <dt className="font-display text-xl font-semibold">{name}</dt>
            <dd className="text-muted-foreground text-lg">{items}</dd>
          </div>
        ))}
      </dl>
    </div>,
    <div key="tests">
      <Title>Тестілеу нәтижесі</Title>
      <div className="grid items-center gap-10 lg:grid-cols-2">
        <Donut
          parts={[
            { name: "Сәтті", value: tests.passed, color: "#22c55e" },
            { name: "Сәтсіз", value: tests.failed, color: "#ef4444" },
            { name: "Өткізілді", value: tests.skipped, color: "#8286a0" },
          ]}
          center={
            <>
              <span className="font-display text-5xl font-bold">{tests.total}</span>
              <span className="text-muted-foreground">тест</span>
            </>
          }
        />
        <dl className="grid gap-5 text-lg sm:text-xl">
          {tests.categories.map((c) => (
            <div key={c.id} className="flex justify-between gap-6 border-b pb-2">
              <dt>{c.title}</dt>
              <dd className="font-semibold tabular-nums">
                {c.passed}/{c.total}
              </dd>
            </div>
          ))}
        </dl>
      </div>
    </div>,
    <div key="load">
      <Title>Жүктемелік тест</Title>
      {last ? (
        <>
          <div className="grid gap-10 lg:grid-cols-2">
            <div>
              <p className="mb-3 text-lg">P95 жауап уақыты, мс (пайдаланушы саны бойынша)</p>
              <Bars data={bars} x="label" y="p95_ms" name="P95" labels height={280} />
            </div>
            <div>
              <p className="mb-3 text-lg">Секундтағы сұраныс (пайдаланушы саны бойынша)</p>
              <Bars data={bars} x="label" y="rps" name="RPS" color={ZONES.standard.color} labels height={280} />
            </div>
          </div>
          <p className="mt-6 text-xl">
            {last.users} пайдаланушыда {number(last.requests)} сұраныс, қате үлесі {number(last.error_percent, 2)}%.
          </p>
        </>
      ) : (
        <p className="text-xl">Жүктемелік тест әлі іске қосылмаған.</p>
      )}
    </div>,
    <div key="security" className="max-w-5xl">
      <Title>Қауіпсіздік және CI/CD</Title>
      <ul className="mb-10 space-y-3 text-lg sm:text-xl">
        <li>Құпиясөз Argon2id хеші түрінде сақталады, токен HttpOnly cookie ішінде.</li>
        <li>Әкімші маршруттарының бәрі серверде тексеріледі: 401 және 403.</li>
        <li>Бес қате әрекеттен кейін кіру уақытша шектеледі.</li>
        {bandit && (
          <li>
            Bandit {number(bandit.lines)} жолды тексерді: High {bandit.high}, Medium {bandit.medium}, Low {bandit.low}.
          </li>
        )}
        {coverage && <li>Бизнес-логиканың қамтуы {number(coverage.business, 1)}%.</li>}
      </ul>
      <Pipeline ci={data.ci} />
    </div>,
    <div key="criteria">
      <Title>Сегіз критерий</Title>
      <table className="w-full max-w-5xl text-left sm:text-lg">
        <tbody>
          {data.criteria.map((c) => (
            <tr key={c.number} className="border-b">
              <td className="py-2.5 pr-4">{c.number}</td>
              <td className="py-2.5 pr-4 font-medium">{c.title}</td>
              <td className="py-2.5 pr-4 tabular-nums">{c.max_points} балл</td>
              <td className="py-2.5 pr-4">
                <EvidenceBadge status={c.status} />
              </td>
              <td className="text-muted-foreground hidden py-2.5 lg:table-cell">{c.evidence}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>,
    <div key="end" className="max-w-4xl">
      <Title>Қорытынды</Title>
      <p className="text-xl leading-relaxed sm:text-2xl">
        Жүйе брондаудың толық циклін орындайды, ал оның дұрыстығы қолмен емес, қайталап іске қосуға болатын тесттермен
        дәлелденеді.
      </p>
      <p className="text-muted-foreground mt-8 text-xl leading-relaxed">
        Келесі қадам: SQLite орнына PostgreSQL қосып, бірнеше клубқа бейімдеу.
      </p>
      <p className="font-display mt-14 text-3xl font-semibold">Назарларыңызға рақмет!</p>
    </div>,
  ];
}

const FIGURES: [number, number][] = [
  [3, 5],
  [2, 5],
  [4, 5],
  [3, 7],
  [5, 6],
  [4, 7],
  [5, 8],
  [6, 7],
  [5, 9],
  [7, 10],
];

export default function DefensePage() {
  const summary = useApi<QaSummary>("/qa/summary");
  const [index, setIndex] = useState(0);
  const [notes, setNotes] = useState(false);
  const [full, setFull] = useState(false);
  const stage = useRef<HTMLDivElement>(null);
  const slides = summary.data ? buildSlides(summary.data) : [];
  const count = slides.length;

  const move = useCallback(
    (step: number) => setIndex((i) => Math.min(Math.max(i + step, 0), Math.max(count - 1, 0))),
    [count],
  );
  const toggleFull = useCallback(() => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void stage.current?.requestFullscreen();
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const onControl = (event.target as HTMLElement).closest("button, a");
      if (event.key === "ArrowRight" || event.key === "PageDown" || (event.key === " " && !onControl)) {
        event.preventDefault();
        move(1);
      } else if (event.key === "ArrowLeft" || event.key === "PageUp") {
        event.preventDefault();
        move(-1);
      } else if (event.code === "KeyF" && !event.ctrlKey && !event.metaKey) toggleFull();
    };
    const onFull = () => setFull(Boolean(document.fullscreenElement));
    window.addEventListener("keydown", onKey);
    document.addEventListener("fullscreenchange", onFull);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.removeEventListener("fullscreenchange", onFull);
    };
  }, [move, toggleFull]);

  if (summary.isPending) return <Loading className="page py-10" />;
  if (summary.error) {
    return (
      <div className="page py-10">
        <ErrorState message={summary.error.message} retry={() => void summary.refetch()} />
      </div>
    );
  }

  return (
    <div
      ref={stage}
      className={cn("bg-background relative isolate flex flex-col overflow-hidden", full ? "h-dvh" : "min-h-[calc(100dvh-4rem)]")}
    >
      <h1 className="sr-only">Жобаны қорғау</h1>
      <ChladniFigure
        modes={FIGURES[index % FIGURES.length]}
        color="#8b5cf6"
        width={700}
        height={700}
        sharp={12}
        className="absolute -top-1/4 -right-1/4 -z-10 size-[110vh] max-w-none rotate-12 [mask-image:radial-gradient(circle,#000_30%,transparent_70%)] opacity-35"
      />
      <section
        aria-live="polite"
        aria-label={`${index + 1}-слайд`}
        className="flex flex-1 flex-col justify-center overflow-y-auto px-6 py-10 sm:px-16"
      >
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={index}
            initial={{ opacity: 0, x: 40 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -40 }}
            transition={{ duration: 0.28, ease: "easeOut" }}
            className="my-auto w-full"
          >
            {slides[index]}
          </motion.div>
        </AnimatePresence>
      </section>
      {notes && (
        <aside className="bg-card max-h-[30vh] overflow-y-auto border-t px-6 py-4 leading-relaxed whitespace-pre-line sm:px-16">
          {NOTES[index]}
        </aside>
      )}
      <div className="glass flex items-center justify-between gap-3 border-t px-4 py-3 sm:px-8">
        <div className="flex gap-1">
          <Button variant="secondary" size="icon" aria-label="Алдыңғы слайд" disabled={index === 0} onClick={() => move(-1)}>
            <ChevronLeft />
          </Button>
          <Button variant="secondary" size="icon" aria-label="Келесі слайд" disabled={index === count - 1} onClick={() => move(1)}>
            <ChevronRight />
          </Button>
        </div>
        <div className="flex flex-1 items-center gap-1 sm:max-w-md">
          {slides.map((_, i) => (
            <button
              key={i}
              type="button"
              aria-label={`${i + 1}-слайдқа өту`}
              aria-current={i === index}
              onClick={() => setIndex(i)}
              className="group flex h-6 flex-1 items-center"
            >
              <span className={cn("h-1 w-full rounded-full", i <= index ? "bg-primary" : "bg-input group-hover:bg-off")} />
            </button>
          ))}
        </div>
        <div className="flex gap-1">
          <Button variant="ghost" aria-pressed={notes} onClick={() => setNotes(!notes)}>
            <MessageSquareText /> <span className="hidden sm:inline">Сөйлеу мәтіні</span>
          </Button>
          <Button variant="ghost" onClick={toggleFull}>
            {full ? <Shrink /> : <Expand />} <span className="hidden sm:inline">{full ? "Шығу" : "Толық экран"}</span>
          </Button>
        </div>
      </div>
    </div>
  );
}
