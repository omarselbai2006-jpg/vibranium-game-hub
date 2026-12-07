import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";

/** Хладни фигурасы: дірілдеген металл пластинаның қозғалмайтын сызықтары. */
function drawFigure(canvas: HTMLCanvasElement, modes: [number, number], color: string, sharp: number) {
  const context = canvas.getContext("2d");
  if (!context) return;
  const { width, height } = canvas;
  const [n, m] = modes;
  const size = Math.max(width, height);
  const wave = (k: number, length: number) =>
    Float32Array.from({ length }, (_, i) => Math.cos((k * Math.PI * (i + (size - length) / 2)) / size));
  const nx = wave(n, width);
  const mx = wave(m, width);
  const ny = wave(n, height);
  const my = wave(m, height);
  const rgb = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
  const image = context.createImageData(width, height);
  for (let y = 0, i = 0; y < height; y++) {
    for (let x = 0; x < width; x++, i += 4) {
      const field = Math.abs(nx[x] * my[y] - mx[x] * ny[y]);
      const line = Math.exp(-field * sharp);
      const core = line * line * line;
      for (let c = 0; c < 3; c++) image.data[i + c] = rgb[c] + (255 - rgb[c]) * core * 0.7;
      image.data[i + 3] = 255 * Math.min(1, line * 0.95 + 0.04);
    }
  }
  context.putImageData(image, 0, 0);
}

export function ChladniFigure({
  modes,
  color,
  width = 160,
  height = 160,
  sharp = 9,
  className,
}: {
  modes: [number, number];
  color: string;
  width?: number;
  height?: number;
  sharp?: number;
  className?: string;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [n, m] = modes;
  useEffect(() => {
    if (ref.current) drawFigure(ref.current, [n, m], color, sharp);
  }, [n, m, color, width, height, sharp]);
  return <canvas ref={ref} width={width} height={height} aria-hidden className={cn("block", className)} />;
}

const VERTEX = "attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}";
const FRAGMENT = `
precision highp float;
uniform vec2 res; uniform float time; uniform vec2 from; uniform vec2 to; uniform float mixv;
uniform vec2 ptr; uniform float hit; uniform vec3 tint;
const float PI = 3.14159265;
float plate(vec2 u, vec2 k){ return cos(k.x*PI*u.x)*cos(k.y*PI*u.y) - cos(k.y*PI*u.x)*cos(k.x*PI*u.y); }
float hash(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main(){
  vec2 uv = gl_FragCoord.xy / res;
  float aspect = res.x / res.y;
  // Пластина көрерменге қарай еңкейтілген
  vec2 s = vec2((uv.x - 0.5) * aspect, uv.y);
  if (aspect > 1.1) s.x -= 0.36 * (aspect - 0.6);
  float depth = 1.0 / (1.28 - s.y * 0.62);
  vec2 q = vec2(s.x * depth * 0.95, (s.y * depth) * 0.95 - 0.02);
  float ang = 0.42; q = mat2(cos(ang), -sin(ang), sin(ang), cos(ang)) * (q - vec2(0.0, 0.45)) + 0.5;
  vec2 pr = vec2((ptr.x - 0.5) * aspect, ptr.y);
  if (aspect > 1.1) pr.x -= 0.36 * (aspect - 0.6);
  float d = distance(s, pr);
  // Соққы толқыны сыртқа тарап, бірте-бірте сөнеді
  float ring = sin(d * 42.0 - hit * 16.0) * exp(-hit * 1.7) * exp(-abs(d - hit * 0.75) * 5.0);
  q += ring * 0.02;
  float breathe = 0.5 + 0.5 * sin(time * 0.35);
  float f = mix(plate(q, from), plate(q, to), mixv) + 0.06 * breathe * sin(q.x * 9.0 + time * 0.5);
  float a = abs(f);
  float lines = exp(-a * 15.0);
  float halo = exp(-a * 4.2);
  // Қылқаламмен тегістелген металл
  float brush = hash(vec2(floor(q.y * 520.0), floor(q.x * 5.0))) * 0.5 + hash(vec2(floor(q.y * 1100.0), 1.0)) * 0.5;
  float sheen = pow(max(0.0, 1.0 - abs(q.x * 0.75 + q.y * 0.45 - 0.62 - 0.12 * sin(time * 0.2))), 5.0);
  vec2 e = smoothstep(vec2(0.0), vec2(0.004), q) * smoothstep(vec2(0.0), vec2(0.004), 1.0 - q);
  float inside = e.x * e.y;
  float edge = inside * (1.0 - smoothstep(0.0, 0.012, min(min(q.x, 1.0 - q.x), min(q.y, 1.0 - q.y))));
  vec3 base = vec3(0.031, 0.035, 0.059);
  vec3 metal = vec3(0.062, 0.066, 0.102) + (brush - 0.5) * 0.026 + sheen * vec3(0.12, 0.12, 0.17);
  vec3 cool = mix(tint, vec3(0.0, 0.83, 1.0), 0.35 + 0.35 * sin(q.x * 3.0 + q.y * 2.0 + time * 0.25));
  vec3 col = metal + cool * halo * 0.2 + mix(cool, vec3(1.0), 0.45) * lines * 0.85 + abs(ring) * cool * 0.5;
  col += edge * vec3(0.5, 0.5, 0.65);
  vec2 o = max(abs(q - 0.5) - 0.5, 0.0);
  vec3 outer = base + tint * 0.16 * exp(-length(o) * 5.0);
  col = mix(outer, col, inside);
  float fade = aspect > 1.1 ? smoothstep(0.22, 0.62, uv.x) : 0.5 * smoothstep(0.15, 0.6, uv.y);
  col = mix(base, col, fade * smoothstep(0.0, 0.16, uv.y));
  gl_FragColor = vec4(col, 1.0);
}`;

const TINTS: Record<string, [number, number, number]> = {
  standard: [0.05, 0.65, 0.85],
  pro: [0.55, 0.36, 0.96],
  vip: [0.84, 0.33, 0.61],
};

/** Hero пластинасы: жиілік ауысқанда өрнек өзгереді, басқанда соққы толқыны тарайды. */
export function ChladniPlate({ modes, tint, className }: { modes: [number, number]; tint: string; className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const target = useRef({ modes, tint });
  const wake = useRef<() => void>(() => {});

  useEffect(() => {
    target.current = { modes, tint };
    wake.current();
  }, [modes, tint]);

  useEffect(() => {
    const canvas = ref.current;
    const gl = canvas?.getContext("webgl", { antialias: false, powerPreference: "low-power" });
    if (!canvas || !gl) return; // WebGL жоқ болса, фон түсі қалады
    const compile = (type: number, source: string) => {
      const shader = gl.createShader(type)!;
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      return shader;
    };
    const program = gl.createProgram();
    gl.attachShader(program, compile(gl.VERTEX_SHADER, VERTEX));
    gl.attachShader(program, compile(gl.FRAGMENT_SHADER, FRAGMENT));
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;
    gl.useProgram(program);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.bindAttribLocation(program, 0, "p");
    gl.vertexAttribPointer(gl.getAttribLocation(program, "p"), 2, gl.FLOAT, false, 0, 0);
    const uniform = (name: string) => gl.getUniformLocation(program, name);
    const u = Object.fromEntries(
      ["res", "time", "from", "to", "mixv", "ptr", "hit", "tint"].map((name) => [name, uniform(name)]),
    );

    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let from = target.current.modes;
    let to = target.current.modes;
    let changed = -10;
    let struck = -10;
    let pointer = [0.7, 0.5];
    let color = [...TINTS[target.current.tint]];
    let frame = 0;
    let visible = true;

    const draw = (ms: number) => {
      const time = ms / 1000;
      if (target.current.modes !== to) {
        from = to;
        to = target.current.modes;
        changed = time;
        struck = time;
      }
      const progress = still ? 1 : Math.min(1, (time - changed) / 1.1);
      const goal = TINTS[target.current.tint];
      color = color.map((c, i) => c + (goal[i] - c) * (still ? 1 : 0.06));
      const scale = Math.min(devicePixelRatio, 1.5);
      const width = Math.round(canvas.clientWidth * scale);
      const height = Math.round(canvas.clientHeight * scale);
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width;
        canvas.height = height;
        gl.viewport(0, 0, width, height);
      }
      gl.uniform2f(u.res, width, height);
      gl.uniform1f(u.time, still ? 0 : time);
      gl.uniform2f(u.from, from[0], from[1]);
      gl.uniform2f(u.to, to[0], to[1]);
      gl.uniform1f(u.mixv, progress * progress * (3 - 2 * progress));
      gl.uniform2f(u.ptr, pointer[0], pointer[1]);
      gl.uniform1f(u.hit, still ? 10 : time - struck);
      gl.uniform3f(u.tint, color[0], color[1], color[2]);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (!still && visible) frame = requestAnimationFrame(draw);
    };
    const restart = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(draw);
    };
    wake.current = () => {
      if (still) restart();
    };
    const strike = (event: PointerEvent) => {
      const box = canvas.getBoundingClientRect();
      pointer = [(event.clientX - box.left) / box.width, 1 - (event.clientY - box.top) / box.height];
      struck = performance.now() / 1000;
    };
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible) restart();
    });
    observer.observe(canvas);
    const host = canvas.parentElement!;
    host.addEventListener("pointerdown", strike);
    window.addEventListener("resize", restart);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      host.removeEventListener("pointerdown", strike);
      window.removeEventListener("resize", restart);
    };
  }, []);

  return <canvas ref={ref} aria-hidden className={cn("block size-full", className)} />;
}

const AVATARS: { modes: [number, number]; color: string }[] = [
  { modes: [1, 2], color: "#8b5cf6" },
  { modes: [2, 3], color: "#00d4ff" },
  { modes: [1, 4], color: "#d6539b" },
  { modes: [3, 4], color: "#22c55e" },
  { modes: [2, 5], color: "#f5b82e" },
  { modes: [1, 3], color: "#f97316" },
  { modes: [3, 5], color: "#8b5cf6" },
  { modes: [4, 5], color: "#00d4ff" },
  { modes: [2, 4], color: "#ef4444" },
  { modes: [1, 5], color: "#a5b4fc" },
  { modes: [3, 7], color: "#d6539b" },
  { modes: [4, 7], color: "#2dd4bf" },
];
export const AVATAR_COUNT = AVATARS.length;

export function Avatar({ index, className }: { index: number; className?: string }) {
  return (
    <span className={cn("bg-surface ring-border inline-block size-9 shrink-0 overflow-hidden rounded-full ring-1", className)}>
      <ChladniFigure {...AVATARS[index % AVATARS.length]} width={96} height={96} sharp={5} className="size-full" />
    </span>
  );
}
