import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { number } from "@/lib/format";

const AXIS = { stroke: "#34384f", tick: { fill: "#a5a8c0", fontSize: 12 }, tickLine: false };
const MARGIN = { top: 20, right: 12, left: 0, bottom: 0 };

interface TipItem {
  name?: string | number;
  value?: unknown;
  color?: string;
  payload?: { fill?: string };
}

function Tip({
  active,
  payload,
  label,
  format,
  title,
}: {
  active?: boolean;
  payload?: readonly TipItem[];
  label?: ReactNode;
  format: (value: number) => string;
  title?: (label: ReactNode) => ReactNode;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-popover rounded-md border px-3 py-2 text-sm shadow-xl">
      <div className="text-muted-foreground mb-1">{title ? title(label) : label}</div>
      {payload.map((item) => (
        <div key={String(item.name)} className="flex items-center gap-2">
          <span className="size-2 rounded-full" style={{ background: item.payload?.fill ?? item.color }} />
          {item.name}: <strong>{format(Number(item.value))}</strong>
        </div>
      ))}
    </div>
  );
}

export function Bars<T extends object>({
  data,
  x,
  y,
  name,
  color = "#8b5cf6",
  colorOf,
  format = (v) => number(v, 1),
  labels,
  height = 240,
}: {
  data: T[];
  x: keyof T & string;
  y: keyof T & string;
  name: string;
  color?: string;
  colorOf?: (row: T) => string;
  format?: (value: number) => string;
  labels?: boolean;
  height?: number;
}) {
  return (
    <div role="img" aria-label={`${name}: ${data.map((d) => `${d[x]} ${format(Number(d[y]))}`).join(", ")}`}>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={data} margin={MARGIN} barCategoryGap="28%">
          <CartesianGrid vertical={false} stroke="#262a3c" />
          <XAxis dataKey={(row: T) => row[x]} {...AXIS} interval="preserveStartEnd" />
          <YAxis {...AXIS} axisLine={false} width={52} tickFormatter={(v: number) => number(v)} />
          <Tooltip cursor={{ fill: "#ffffff0a" }} content={(props) => <Tip {...(props as object)} format={format} />} />
          <Bar dataKey={(row: T) => row[y]} name={name} fill={color} radius={[4, 4, 0, 0]} maxBarSize={44} isAnimationActive={false}>
            {colorOf && data.map((row, i) => <Cell key={i} fill={colorOf(row)} />)}
            {labels && (
              <LabelList
                position="top"
                fill="#f5f5ff"
                fontSize={12}
                formatter={(v) => format(Number(v))}
              />
            )}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Lines<T extends object>({
  data,
  x,
  series,
  format = (v) => number(v, 1),
  title,
  xFormat,
  height = 240,
}: {
  data: T[];
  x: keyof T & string;
  series: { key: keyof T & string; name: string; color: string }[];
  format?: (value: number) => string;
  title?: (label: ReactNode) => ReactNode;
  xFormat?: (value: string) => string;
  height?: number;
}) {
  return (
    <div role="img" aria-label={series.map((s) => s.name).join(", ")}>
      {series.length > 1 && (
        <ul className="text-muted-foreground mb-1 flex gap-4 text-sm">
          {series.map((s) => (
            <li key={s.key} className="flex items-center gap-2">
              <span className="h-0.5 w-4" style={{ background: s.color }} /> {s.name}
            </li>
          ))}
        </ul>
      )}
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={MARGIN}>
          <CartesianGrid vertical={false} stroke="#262a3c" />
          <XAxis dataKey={(row: T) => row[x]} {...AXIS} minTickGap={28} tickFormatter={xFormat} />
          <YAxis {...AXIS} axisLine={false} width={52} tickFormatter={(v: number) => number(v)} />
          <Tooltip
            cursor={{ stroke: "#6b7090" }}
            content={(props) => <Tip {...(props as object)} format={format} title={title} />}
          />
          {series.map((s) => (
            <Line
              key={s.key}
              dataKey={(row: T) => row[s.key]}
              name={s.name}
              stroke={s.color}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
              connectNulls
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Donut({ parts, center }: { parts: { name: string; value: number; color: string }[]; center: ReactNode }) {
  const data = parts.filter((p) => p.value > 0).map((p) => ({ ...p, fill: p.color }));
  return (
    <div className="flex flex-wrap items-center justify-center gap-6">
      <div className="relative size-44" role="img" aria-label={parts.map((p) => `${p.name}: ${p.value}`).join(", ")}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              innerRadius="76%"
              outerRadius="100%"
              startAngle={90}
              endAngle={-270}
              stroke="#171925"
              strokeWidth={data.length > 1 ? 3 : 0}
              isAnimationActive={false}
            />
            <Tooltip content={(props) => <Tip {...(props as object)} format={(v) => number(v)} />} />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 grid place-content-center text-center">{center}</div>
      </div>
      <ul className="space-y-2 text-sm">
        {parts.map((p) => (
          <li key={p.name} className="flex items-center gap-2">
            <span className="size-2.5 rounded-full" style={{ background: p.color }} /> {p.name}
            <strong className="ml-auto pl-4 tabular-nums">{p.value}</strong>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Көлденең үлес жолағы: тақырыбы мен мәні мәтінмен берілген. */
export function Meter({ label, value, text, color }: { label: ReactNode; value: number; text: string; color: string }) {
  return (
    <div>
      <div className="mb-1.5 flex justify-between gap-4 text-sm">
        <span className="min-w-0 truncate">{label}</span>
        <span className="font-medium whitespace-nowrap tabular-nums">{text}</span>
      </div>
      <div className="bg-secondary h-2 overflow-hidden rounded-full">
        <div className="h-full rounded-full" style={{ width: `${Math.min(100, value)}%`, background: color }} />
      </div>
    </div>
  );
}
