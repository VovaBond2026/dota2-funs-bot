import React from "react";
import {
  AbsoluteFill,
  Img,
  interpolate,
  random,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import guide from "./guide.gen.json";
import clipCounts from "./clips.gen.json";

export const G: any = guide;
export const FPS = 30;
/** Theme = colour palette + style variants. Defaults are the approved Bex & Bogg look;
 *  a hero overrides any of them with "theme": {"colors": {...}, "title": ..., "wipe": ..., "itemIn": ...} in guide.json. */
const BASE = {
  bg: "#0c0718",
  panel: "rgba(30,18,56,0.92)",
  line: "rgba(166,120,245,0.35)",
  text: "#f5f0ff",
  dim: "#a99cc9",
  acid: "#b7f22b",
  teal: "#3fd6c0",
  violet: "#a678f5",
  gold: "#ffc94a",
  red: "#ff4d5e",
  ink: "#140b28",
  inkShadow: "#b9b0d0",
  deep: "#5b4390",
  goodA: "#c9ff3e",
  goodB: "#8fd10f",
  goodBorder: "#f2ffc9",
  tag: "#3b2a66",
  glow1: "#3a1c70",
  glow2: "#1d0f3d",
  bar: "rgba(70,48,120,.94)",
  bgRGB: "12,7,24",
  panelRGB: "20,11,40",
  panelRGB2: "14,8,28",
  acidRGB: "183,242,43",
  goodBRGB: "143,209,15",
};
export const THEME: { title: string; wipe: string; itemIn: string; backdrop: string; radius: number; head: string; body: string; mono: string } = {
  title: "pop", wipe: "slime", itemIn: "spin", backdrop: "auto", radius: 1,
  head: "Unbounded", body: "Montserrat", mono: "JetBrains Mono", ...((guide as any).theme || {}),
};
export const C = { ...BASE, ...(((guide as any).theme || {}).colors || {}) };
export const HEAD = THEME.head;
export const BODY = THEME.body;
export const MONO = THEME.mono;
/** Corner radius scaled by the theme (1 = rounded Bex look, ~0.1 = hard military corners). */
export const R = (n: number) => Math.round(n * THEME.radius);

export const asset = (p: string) => staticFile(`${G.hero}/${p}`);
export const hd = (id: string) => asset(`hd/${id}.png`);
export const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** Seconds since the video started (scenes are laid out in absolute time). */
export const useT = () => useCurrentFrame() / FPS;

/** Springy 0..1 that starts at an absolute second. */
export const usePop = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return (at: number, damping = 13, stiffness = 170) =>
    spring({ frame: frame - at * FPS, fps, config: { damping, stiffness, mass: 0.7 } });
};

export const ramp = (t: number, a: number, b: number, from = 0, to = 1) =>
  interpolate(t, [a, b], [from, to], clamp);
export const easeOut = (x: number) => 1 - Math.pow(1 - x, 3);

/** Corner brackets of a scope reticle around a box; k = 0..1 closes them in from `spread` px outside. */
export const Brackets: React.FC<{ w: number; h: number; k?: number; spread?: number; color?: string; len?: number; thick?: number }> = ({
  w, h, k = 1, spread = 120, color = C.acid, len = 46, thick = 6,
}) => {
  const o = (1 - k) * spread;
  const c = (x: number, y: number, sx: number, sy: number) => (
    <path key={`${sx}${sy}`} d={`M${x} ${y + sy * len} L${x} ${y} L${x + sx * len} ${y}`} fill="none" stroke={color} strokeWidth={thick} strokeLinecap="square" />
  );
  return (
    <svg width={w + 2 * spread} height={h + 2 * spread} style={{ position: "absolute", left: -spread, top: -spread, overflow: "visible", pointerEvents: "none" }}>
      {c(spread - o, spread - o, 1, 1)}{c(spread + w + o, spread - o, -1, 1)}
      {c(spread - o, spread + h + o, 1, -1)}{c(spread + w + o, spread + h + o, -1, -1)}
    </svg>
  );
};

/** Title variant "hud": typed out like scope telemetry between closing brackets, with a mono tag line. */
const HudTitle: React.FC<{ text: string; from: number; color: string; top: number; size: number }> = ({ text, from, color, top, size }) => {
  const t = useT();
  const chars = [...text];
  const shown = Math.floor(ramp(t, from, from + 0.04 * chars.length + 0.05) * chars.length);
  const k = easeOut(ramp(t, from, from + 0.35));
  const blink = Math.floor(t * 4) % 2 === 0;
  const w = chars.length * size * 0.78 + 60, h = size * 1.35;
  return (
    <div style={{ position: "absolute", top, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
      <div style={{ position: "relative", width: w, height: h }}>
        <Brackets w={w} h={h} k={k} spread={90} len={34} thick={5} />
        <div style={{ position: "absolute", left: 0, right: 0, top: h + 6, textAlign: "center", fontFamily: MONO, fontWeight: 700, fontSize: 26, color: C.dim, letterSpacing: 4, opacity: k }}>
          {"// " + String(Math.round(ramp(t, from, from + 0.6) * 3000)).padStart(4, "0") + " M"}
        </div>
        <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: HEAD, fontSize: size, color, letterSpacing: 2, whiteSpace: "pre", textShadow: `0 0 26px rgba(${C.acidRGB},.35), 0 6px 0 rgba(0,0,0,.5)` }}>
          {chars.slice(0, shown).join("")}
          <span style={{ display: "inline-block", width: size * 0.45, height: size * 0.85, marginLeft: 6, background: color, opacity: shown < chars.length || (blink && t < from + 1.6) ? 0.9 : 0 }} />
        </div>
      </div>
    </div>
  );
};

/** Title variant "slash": a blade cuts left to right and reveals slanted text, with a crimson underline. */
const SlashTitle: React.FC<{ text: string; from: number; color: string; top: number; size: number }> = ({ text, from, color, top, size }) => {
  const t = useT();
  const k = easeOut(ramp(t, from, from + 0.38));
  const line = easeOut(ramp(t, from + 0.12, from + 0.5));
  const glint = ramp(t, from + 0.3, from + 0.75);
  return (
    <div style={{ position: "absolute", top, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
      <div style={{ position: "relative", transform: "skewX(-9deg)" }}>
        <div style={{
          fontFamily: HEAD, fontWeight: 900, fontSize: size, color, letterSpacing: -1, whiteSpace: "pre",
          clipPath: `inset(-20% ${100 - k * 100}% -20% -5%)`, textShadow: `-4px 0 0 rgba(${C.acidRGB},.35), 4px 0 0 rgba(255,59,92,.35), 0 8px 0 rgba(0,0,0,.5)`,
          transform: `translateX(${(1 - k) * -30}px)`,
        }}>{text}</div>
        <div style={{ position: "absolute", left: `${k * 100}%`, top: "-10%", height: "120%", width: 6, background: "#fff", boxShadow: `0 0 26px ${C.acid}`, opacity: k < 1 ? 1 : 0, transform: "skewX(-14deg)" }} />
        <div style={{ position: "absolute", left: -10, bottom: -14, height: 9, width: `${line * 104}%`, borderRadius: 5, background: `linear-gradient(90deg, ${C.red}, ${C.red}00)` }} />
        <div style={{ position: "absolute", top: 0, bottom: 0, left: `${-20 + glint * 140}%`, width: "18%", background: "linear-gradient(100deg, transparent, rgba(255,255,255,.45), transparent)", opacity: glint > 0 && glint < 1 ? 1 : 0, mixBlendMode: "overlay" }} />
      </div>
    </div>
  );
};

export const Title: React.FC<{ text: string; from: number; color?: string; top?: number; size?: number }> = ({
  text, from, color = C.text, top = 190, size = 84,
}) => {
  const pop = usePop();
  const chars = [...text];
  if (THEME.title === "slash") return <SlashTitle text={text} from={from} color={color} top={top} size={size} />;
  if (THEME.title === "hud") return <HudTitle text={text} from={from} color={color} top={top} size={Math.round(size * 0.92)} />;
  return (
    <div style={{
      position: "absolute", top, left: 0, right: 0, textAlign: "center", whiteSpace: "pre",
      fontFamily: HEAD, fontWeight: 900, fontSize: size, color, letterSpacing: -1,
      textShadow: "0 6px 0 rgba(0,0,0,.45), 0 0 44px rgba(0,0,0,.8)",
    }}>
      {chars.map((c, i) => {
        const p = pop(from + i * 0.022, 12, 220);
        return (
          <span key={i} style={{ display: "inline-block", transform: `translateY(${(1 - p) * 70}px) scale(${0.6 + 0.4 * p})`, opacity: Math.min(1, p * 1.5) }}>
            {c === " " ? " " : c}
          </span>
        );
      })}
    </div>
  );
};

/** Living tentacles that breathe at the bottom and sides: Bogg is always watching. */
const Tentacle: React.FC<{ x: number; y: number; len: number; ang: number; w: number; seed: number; color: string }> = ({
  x, y, len, ang, w, seed, color,
}) => {
  const t = useT();
  const n = 16;
  let px = x, py = y, a = ang;
  const L: [number, number][] = [];
  const R: [number, number][] = [];
  const dots: React.ReactNode[] = [];
  for (let i = 0; i <= n; i++) {
    const k = i / n;
    a += Math.sin(t * 1.5 + seed + k * 4.2) * 0.1 * (0.3 + k) + Math.sin(seed * 3) * 0.045;
    const r = (w * Math.pow(1 - k, 0.8)) / 2 + 2;
    L.push([px + Math.cos(a + Math.PI / 2) * r, py + Math.sin(a + Math.PI / 2) * r]);
    R.push([px + Math.cos(a - Math.PI / 2) * r, py + Math.sin(a - Math.PI / 2) * r]);
    if (i % 2 === 1 && i < n - 2)
      dots.push(<circle key={i} cx={px + Math.cos(a + Math.PI / 2) * r * 0.45} cy={py + Math.sin(a + Math.PI / 2) * r * 0.45} r={r * 0.26} fill={C.acid} opacity={0.5} />);
    px += Math.cos(a) * (len / n);
    py += Math.sin(a) * (len / n);
  }
  const d = "M" + [...L, ...R.reverse()].map((p) => p.map((v) => v.toFixed(1)).join(" ")).join("L") + "Z";
  return <g><path d={d} fill={color} stroke={`rgba(${C.acidRGB},.35)`} strokeWidth={3} strokeLinejoin="round" />{dots}</g>;
};

/** Gusts and leaves blowing across the screen (Windranger and other non-Bex heroes). */
const Wind: React.FC = () => {
  const t = useT();
  const gusts = Array.from({ length: 9 }, (_, i) => {
    const sp = 260 + random(`gs${i}`) * 240;
    const len = 380 + random(`gl${i}`) * 420;
    const y = 1180 + random(`gy${i}`) * 700;
    const x = ((random(`gx${i}`) * 2400 + t * sp) % 2400) - len - 200;
    const amp = 18 + random(`ga${i}`) * 30;
    const d = `M${x} ${y} C ${x + len * 0.33} ${y - amp}, ${x + len * 0.66} ${y + amp}, ${x + len} ${y - amp * 0.4}`;
    return <path key={`g${i}`} d={d} fill="none" stroke={i % 3 ? `rgba(${C.acidRGB},.32)` : "rgba(63,214,192,.34)"} strokeWidth={4 + random(`gw${i}`) * 7} strokeLinecap="round" />;
  });
  const leaves = Array.from({ length: 14 }, (_, i) => {
    const sp = 150 + random(`ls${i}`) * 200;
    const x = ((random(`lx${i}`) * 1500 + t * sp) % 1500) - 200;
    const y = 1150 + random(`ly${i}`) * 760 + Math.sin(t * 2 + i) * 40;
    const s = 16 + random(`lz${i}`) * 22;
    const rot = (t * 160 + i * 47) % 360;
    return (
      <g key={`l${i}`} transform={`translate(${x} ${y}) rotate(${rot}) scale(${s / 20})`}>
        <path d="M-20 0 Q 0 -11 20 0 Q 0 11 -20 0 Z" fill={i % 2 ? "#4d8f2f" : "#2f6b3a"} stroke={`rgba(${C.acidRGB},.45)`} strokeWidth={2} />
        <line x1={-18} y1={0} x2={18} y2={0} stroke={`rgba(${C.acidRGB},.5)`} strokeWidth={1.5} />
      </g>
    );
  });
  return <g>{gusts}{leaves}</g>;
};

/** Phantom Assassin: daggers drift up the bottom of the screen, red crit slashes flash now and then. */
const Daggers: React.FC = () => {
  const t = useT();
  const blades = Array.from({ length: 11 }, (_, i) => {
    const sp = 70 + random(`ds${i}`) * 90;
    const x = 40 + random(`dx${i}`) * 1000 + Math.sin(t * 0.8 + i) * 30;
    const y = 2000 - ((random(`dy${i}`) * 900 + t * sp) % 900);
    const s = 0.8 + random(`dz${i}`) * 0.9;
    const rot = -35 + random(`dr${i}`) * 70 + Math.sin(t * 1.3 + i) * 8;
    return (
      <g key={`d${i}`} transform={`translate(${x} ${y}) rotate(${rot}) scale(${s})`} opacity={0.55}>
        <path d="M0 -70 L11 -14 L0 0 L-11 -14 Z" fill="#9fd8ff" stroke="rgba(255,255,255,.6)" strokeWidth={2} />
        <rect x={-15} y={-2} width={30} height={6} rx={3} fill={C.deep} />
        <rect x={-4} y={4} width={8} height={24} rx={3} fill="#2a1d4a" />
      </g>
    );
  });
  const slashes = Array.from({ length: 4 }, (_, i) => {
    const period = 3.4 + i * 0.7;
    const ph = ((t + i * 1.9) % period) / 0.45;
    if (ph > 1) return null;
    const cx = 160 + random(`sx${i}`) * 760, cy = 1300 + random(`sy${i}`) * 520;
    const len = 260 + random(`sl${i}`) * 200;
    const k = Math.min(1, ph * 3);
    return (
      <line key={`s${i}`} x1={cx - len / 2} y1={cy + len / 4} x2={cx - len / 2 + len * k} y2={cy + len / 4 - (len / 2) * k}
        stroke={C.red} strokeWidth={10 * (1 - ph) + 2} strokeLinecap="round" opacity={0.75 * (1 - ph)} />
    );
  });
  return <g>{blades}{slashes}</g>;
};

/** "scope" backdrop: tactical grid, rangefinder scale at the bottom, a reticle drifting over the field. */
const ScopeField: React.FC = () => {
  const t = useT();
  const cx = 540 + Math.sin(t * 0.37) * 260, cy = 1500 + Math.sin(t * 0.53 + 1) * 150;
  const grid = [];
  for (let x = 0; x <= 1080; x += 90) grid.push(<line key={`gx${x}`} x1={x} y1={0} x2={x} y2={1920} stroke={`rgba(${C.acidRGB},.06)`} strokeWidth={2} />);
  for (let y = 30; y <= 1920; y += 90) grid.push(<line key={`gy${y}`} x1={0} y1={y} x2={1080} y2={y} stroke={`rgba(${C.acidRGB},.06)`} strokeWidth={2} />);
  const off = (t * 120) % 60;
  const ticks = Array.from({ length: 20 }, (_, i) => {
    const x = i * 60 - off;
    const big = Math.round((i * 60 - off + t * 120) / 60) % 5 === 0;
    return <line key={`t${i}`} x1={x} y1={1890} x2={x} y2={big ? 1850 : 1872} stroke={`rgba(${C.acidRGB},.45)`} strokeWidth={3} />;
  });
  return (
    <g>
      {grid}
      {ticks}
      <g opacity={0.45}>
        <circle cx={cx} cy={cy} r={210} fill="none" stroke={`rgba(${C.acidRGB},.55)`} strokeWidth={3} />
        <circle cx={cx} cy={cy} r={6} fill={C.red} />
        {[[-1, 0], [1, 0], [0, -1], [0, 1]].map(([a, b], i) => (
          <line key={i} x1={cx + a * 40} y1={cy + b * 40} x2={cx + a * 260} y2={cy + b * 260} stroke={`rgba(${C.acidRGB},.7)`} strokeWidth={3} />
        ))}
        {Array.from({ length: 7 }, (_, i) => <line key={`m${i}`} x1={cx - 14} y1={cy + 60 + i * 26} x2={cx + 14} y2={cy + 60 + i * 26} stroke={`rgba(${C.acidRGB},.6)`} strokeWidth={2} />)}
      </g>
    </g>
  );
};

export const Backdrop: React.FC = () => {
  const t = useT();
  const scope = THEME.backdrop === "scope";
  return (
    <AbsoluteFill style={{ background: `radial-gradient(900px 900px at ${50 + 8 * Math.sin(t * 0.5)}% 34%, ${C.glow1} 0%, ${C.glow2} 45%, ${C.bg} 100%)` }}>
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        {scope ? <ScopeField /> : Array.from({ length: 34 }, (_, i) => {
          const sp = 40 + random(`s${i}`) * 90;
          const y = 1960 - ((random(`y${i}`) * 2000 + t * sp) % 2000);
          const x = random(`x${i}`) * 1080 + Math.sin(t * 1.1 + i) * 26;
          const r = 2 + random(`r${i}`) * 7;
          return <circle key={i} cx={x} cy={y} r={r} fill={i % 3 ? C.acid : C.violet} opacity={0.15 + 0.4 * random(`o${i}`) * (0.6 + 0.4 * Math.sin(t * 3 + i))} />;
        })}
        {scope ? null : guide.hero === "bex" ? <>
        <Tentacle x={60} y={1990} len={620} ang={-1.75} w={150} seed={1} color="#2c5a56" />
        <Tentacle x={300} y={2000} len={430} ang={-1.4} w={120} seed={2.4} color="#234a4c" />
        <Tentacle x={1030} y={1990} len={640} ang={-1.35} w={150} seed={4} color="#2c5a56" />
        <Tentacle x={800} y={2000} len={400} ang={-1.75} w={110} seed={5.3} color="#234a4c" />
              </> : guide.hero === "phantom_assassin" ? <Daggers /> : <Wind />}
      </svg>
    </AbsoluteFill>
  );
};

/** Valve's animated render: a short loop stored as 15 fps webp frames (count from prep_assets). */
export const Hero: React.FC<{ width: number; left: number; top: number; opacity?: number; flip?: boolean }> = ({ width, left, top, opacity = 1, flip }) => {
  const f = Math.floor(useCurrentFrame() / 2) % ((clipCounts as any).__render || 120);
  return (
    <Img src={asset(`render/f_${String(f + 1).padStart(3, "0")}.webp`)}
      style={{ position: "absolute", width, left, top, opacity, transform: flip ? "scaleX(-1)" : undefined }} />
  );
};

export const Icon: React.FC<{ id: string; size: number; h?: number; glow?: string; radius?: number; style?: React.CSSProperties }> = ({
  id, size, h, glow = C.violet, radius = 26, style,
}) => (
  <div style={{
    width: size, height: h ?? size, borderRadius: R(radius), overflow: "hidden", border: `5px solid ${glow}`,
    boxShadow: `0 0 46px ${glow}88, 0 16px 34px rgba(0,0,0,.6)`, background: "#000", flexShrink: 0, boxSizing: "border-box", ...style,
  }}>
    <Img src={hd(id)} style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} />
  </div>
);

export const Burst: React.FC<{ at: number; x: number; y: number; color: string; n?: number; reach?: number }> = ({ at, x, y, color, n = 16, reach = 420 }) => {
  const t = useT() - at;
  if (t < 0 || t > 0.7) return null;
  const p = easeOut(t / 0.7);
  return (
    <svg width={1080} height={1920} style={{ position: "absolute", left: 0, top: 0 }}>
      <circle cx={x} cy={y} r={reach * 0.8 * p} fill="none" stroke={color} strokeWidth={22 * (1 - p)} />
      {Array.from({ length: n }, (_, i) => {
        const a = (i / n) * Math.PI * 2 + random(`b${i}`) * 0.3;
        const r = reach * (0.5 + 0.6 * random(`c${i}`)) * p;
        return <circle key={i} cx={x + Math.cos(a) * r} cy={y + Math.sin(a) * r} r={14 * (1 - p) + 1} fill={color} />;
      })}
    </svg>
  );
};

export const shake = (t: number, at: number, amp = 16) => {
  const d = t - at;
  if (d < 0 || d > 0.4) return "";
  const k = amp * (1 - d / 0.4);
  return `translate(${Math.sin(d * 90) * k}px, ${Math.cos(d * 77) * k}px)`;
};

export const fmt = (n: number) => Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, " ");
export const dec = (n: number) => n.toFixed(1).replace(".", ",");
