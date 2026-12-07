import { useState } from "react";
import { cn } from "@/lib/utils";
import type { QaSummary } from "@/lib/api";
import architecture from "../../../docs/architecture.json";

const NODE = { width: 176, height: 72 };
type Component = (typeof architecture.components)[number];
const byId = Object.fromEntries(architecture.components.map((c) => [c.id, c])) as Record<string, Component>;

/** Екі түйін арасындағы сызық: шеттен шетке, қарсы бағыт қатар жүреді. */
function edge(from: Component, to: Component) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.hypot(dx, dy);
  const clip = (gap: number) =>
    Math.min(
      (NODE.width / 2 + gap) / Math.max(Math.abs(dx / length), 0.001),
      (NODE.height / 2 + gap) / Math.max(Math.abs(dy / length), 0.001),
    );
  const paired = architecture.links.some((l) => l.from === to.id && l.to === from.id);
  const shift = paired ? 9 : 0;
  const [ox, oy] = [(-dy / length) * shift, (dx / length) * shift];
  const start = clip(2);
  const end = length - clip(9);
  const at = (distance: number) => `${from.x + (dx / length) * distance + ox} ${from.y + (dy / length) * distance + oy}`;
  return `M ${at(start)} L ${at(end)}`;
}

function ArchitectureMap({ selected, onSelect }: { selected?: string; onSelect?: (id: string) => void }) {
  return (
    <svg viewBox="0 0 990 460" className="w-full min-w-[640px]" role="group" aria-label="Жүйе архитектурасының схемасы">
      <defs>
        {[
          ["arrow", "#6b7090"],
          ["arrow-on", "#00d4ff"],
        ].map(([id, color]) => (
          <marker key={id} id={id} viewBox="0 0 8 8" refX="4" refY="4" markerWidth="6" markerHeight="6" orient="auto">
            <path d="M0 0L8 4L0 8z" fill={color} />
          </marker>
        ))}
      </defs>
      {architecture.links.map((link) => {
        const on = link.from === selected || link.to === selected;
        return (
          <path
            key={link.from + link.to}
            d={edge(byId[link.from], byId[link.to])}
            className={cn(on && "flow")}
            stroke={on ? "#00d4ff" : "#6b7090"}
            strokeWidth={on ? 2.2 : 1.5}
            fill="none"
            markerEnd={`url(#${on ? "arrow-on" : "arrow"})`}
          >
            <title>{link.label}</title>
          </path>
        );
      })}
      {architecture.components.map((c) => (
        <foreignObject key={c.id} x={c.x - NODE.width / 2} y={c.y - NODE.height / 2} {...NODE}>
          <button
            type="button"
            disabled={!onSelect}
            aria-pressed={c.id === selected}
            onClick={() => onSelect?.(c.id)}
            className={cn(
              "flex size-full flex-col items-center justify-center rounded-md border-2 px-2 text-center",
              c.id === selected ? "border-cyan bg-[#12303d]" : "border-input bg-secondary enabled:hover:border-primary",
            )}
          >
            <span className="font-display text-lg leading-tight font-semibold">{c.title}</span>
            <span className="text-muted-foreground text-xs leading-tight">{c.tech}</span>
          </button>
        </foreignObject>
      ))}
    </svg>
  );
}

export function Architecture({ plain }: { plain?: boolean }) {
  const [selected, setSelected] = useState("api");
  if (plain) return <ArchitectureMap />;
  const current = byId[selected];
  const links = architecture.links.filter((l) => l.from === selected || l.to === selected);
  return (
    <div className="grid gap-8">
      <div className="overflow-x-auto">
        <ArchitectureMap selected={selected} onSelect={setSelected} />
      </div>
      <div className="grid gap-8 lg:grid-cols-[2fr_3fr]" aria-live="polite">
        <div>
          <h3 className="text-xl font-semibold">{current.title}</h3>
          <p className="mt-2 leading-relaxed">{current.role}</p>
          <h4 className="mt-5 mb-2 font-medium">Деректер ағыны</h4>
          <ul className="text-muted-foreground space-y-1.5 text-sm">
            {links.map((l) => (
              <li key={l.from + l.to}>
                <span className="text-foreground">
                  {byId[l.from].title} → {byId[l.to].title}
                </span>
                : {l.label}
              </li>
            ))}
          </ul>
        </div>
        <div className="space-y-5">
          <h4 className="font-medium">Ықтимал қателер</h4>
          {current.errors.map((error) => (
            <div key={error.title} className="border-l-2 border-[#b45309] pl-4">
              <p className="font-medium">{error.title}</p>
              <dl className="mt-2 grid gap-1 text-sm">
                <div>
                  <dt className="text-warn inline font-medium">Анықтау: </dt>
                  <dd className="text-muted-foreground inline">{error.detect}</dd>
                </div>
                <div>
                  <dt className="text-ok inline font-medium">Алдын алу: </dt>
                  <dd className="text-muted-foreground inline">{error.prevent}</dd>
                </div>
              </dl>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

const STEPS = [
  ["Checkout", "Кодты алу"],
  ["Installation", "Тәуелділіктер"],
  ["Lint", "ruff, ESLint"],
  ["Type checking", "mypy, tsc"],
  ["Unit testing", "Бизнес-ережелер"],
  ["Integration", "API, база, рөлдер"],
  ["Security", "Bandit, қорғаныс"],
  ["Build", "Vite, Playwright"],
  ["Test report", "Артефакт"],
];

export function Pipeline({ ci }: { ci: QaSummary["ci"] }) {
  const result = ci.last_run?.conclusion;
  return (
    <div>
      <p className="mb-5 font-medium">
        {!ci.connected && (
          <span className="text-warn">GitHub: қосылмаған. Workflow файлы дайын, бірақ әлі іске қосылған жоқ.</span>
        )}
        {ci.connected && !ci.last_run && <span className="text-warn">{ci.repository}: іске қосу нәтижесі табылмады.</span>}
        {ci.last_run && (
          <a
            href={ci.last_run.url}
            target="_blank"
            rel="noreferrer"
            className={cn("underline underline-offset-4", result === "success" ? "text-ok" : result ? "text-bad" : "text-warn")}
          >
            {ci.repository}: {result || ci.last_run.status}
          </a>
        )}
      </p>
      <ol className="grid gap-2 sm:grid-cols-3 xl:grid-cols-9">
        {STEPS.map(([title, text], index) => (
          <li key={title} className="bg-secondary relative rounded-md border p-3">
            <span className="text-muted-foreground font-display text-sm">{index + 1}</span>
            <span className="block text-sm font-semibold">{title}</span>
            <span className="text-muted-foreground block text-xs">{text}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
