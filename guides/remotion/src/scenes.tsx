import React from "react";
import { AbsoluteFill, Img } from "remotion";
import clips from "./clips.gen.json";
import {
  asset, BODY, Brackets, Burst, C, dec, easeOut, fmt, FPS, G, hd, HEAD, Hero, Icon, MONO, R, ramp, shake, THEME, Title, usePop, useT,
} from "./lib";

const label: React.CSSProperties = { fontFamily: BODY, fontWeight: 800, color: C.text };

/** Gameplay clip placed at an absolute time, fading into the backdrop at the edges. */
const Clip: React.FC<{ name: string; at: number; dur: number; top: number; height: number; zoom?: number }> = ({ name, at, dur, top, height, zoom = 1 }) => {
  const t = useT();
  const p = ramp(t, at, at + dur);
  return (
    <div style={{
      position: "absolute", left: 0, top, width: 1080, height, overflow: "hidden",
      WebkitMaskImage: "linear-gradient(180deg, transparent 0, #000 12%, #000 82%, transparent 100%)",
      opacity: at === 0 ? 1 : ramp(t, at, at + 0.15),
    }}>
      <div style={{ width: "100%", height: "100%", transform: `scale(${zoom + 0.1 * p})` }}>
        <Img src={asset(`clips/${name}/${String(Math.min((clips as any)[name], Math.max(1, Math.round((t - at) * FPS) + 1))).padStart(3, "0")}.jpg`)} style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} />
      </div>
      {/* match footage ("m_" clips) is credited on screen */}
      {name.startsWith("m_") && G.credit && (
        <div style={{ position: "absolute", left: 40, bottom: height * 0.2, fontFamily: MONO, fontWeight: 700, fontSize: 24, color: "rgba(255,255,255,.75)", background: "rgba(0,0,0,.45)", padding: "4px 12px", letterSpacing: 1 }}>
          ● REC · {G.credit}
        </div>
      )}
    </div>
  );
};

/** Optional full-screen match footage behind a scene ("bgClip" in guide.json), dimmed so the infographic stays readable. */
export const MatchBg: React.FC<{ name: string; from: number; end: number; dim?: number }> = ({ name, from, end, dim = 0.74 }) => (
  <>
    <Clip name={name} at={from} dur={end - from} top={0} height={1920} />
    <AbsoluteFill style={{ background: `rgba(${C.bgRGB},${dim})` }} />
  </>
);

/* ---------------------------------------------------------------- ranges */
/** Rangefinder: horizontal distance bars on one scale (e.g. attack 550 vs ult 3000), plus fact chips. */
const Ranges: React.FC<any> = ({ s, end }) => {
  const t = useT();
  const pop = usePop();
  const max = Math.max(...s.rows.map((r: any) => r.value));
  const X0 = 60, W = 960, Y0 = 1000;
  return (
    <AbsoluteFill>
      <Clip name={s.clip} at={s.from} dur={end - s.from} top={230} height={760} />
      <Title text={s.title} from={s.from} color={C.acid} />
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        {Array.from({ length: 7 }, (_, i) => {
          const x = X0 + (i / 6) * W;
          return <g key={i} opacity={ramp(t, s.from + 0.1, s.from + 0.4)}>
            <line x1={x} y1={Y0 - 20} x2={x} y2={Y0 + s.rows.length * 118} stroke={`rgba(${C.acidRGB},.18)`} strokeWidth={2} strokeDasharray="4 10" />
            <text x={x} y={Y0 - 30} textAnchor="middle" fill={C.dim} fontFamily={MONO} fontWeight={700} fontSize={24}>{Math.round((i / 6) * max)}</text>
          </g>;
        })}
      </svg>
      {s.rows.map((r: any, i: number) => {
        const g = easeOut(ramp(t, r.at, r.at + 0.7));
        const y = Y0 + i * 118;
        const big = i === s.rows.length - 1;
        const col = big ? C.red : i % 2 ? C.teal : C.acid;
        const base = r.base ? (r.base / max) * W : 0;
        return (
          <div key={i} style={{ position: "absolute", left: X0, top: y, width: W, height: 96, opacity: ramp(t, r.at - 0.1, r.at + 0.05) }}>
            <div style={{ position: "absolute", left: 0, top: 44, height: 30, width: base, background: `rgba(${C.acidRGB},.35)` }} />
            <div style={{ position: "absolute", left: base, top: 44, height: 30, width: ((r.value - (r.base || 0)) / max) * W * g, background: col, boxShadow: `0 0 26px ${col}` }} />
            <div style={{ position: "absolute", left: base + ((r.value - (r.base || 0)) / max) * W * g - 3, top: 30, width: 6, height: 58, background: "#fff" }} />
            <div style={{ position: "absolute", left: 0, top: 0, fontFamily: BODY, fontWeight: 700, fontSize: 34, color: C.text, letterSpacing: 2 }}>{r.label}</div>
            <div style={{ position: "absolute", right: 0, top: -6, fontFamily: MONO, fontWeight: 800, fontSize: big ? 50 : 38, color: col }}>{Math.round(r.value * g)}</div>
          </div>
        );
      })}
      <div style={{ position: "absolute", top: 1500, left: 60, right: 60, display: "flex", flexDirection: "column", gap: 16 }}>
        {s.chips.map((c: any, i: number) => (
          <div key={i} style={{ position: "relative", alignSelf: i % 2 ? "flex-end" : "flex-start", padding: "14px 26px", background: C.panel, border: `3px solid ${i % 2 ? C.red : C.acid}`,
            fontFamily: BODY, fontWeight: 700, fontSize: 36, color: C.text, transform: `translateX(${(1 - pop(c.at)) * (i % 2 ? 600 : -600)}px)`, letterSpacing: 1 }}>
            <span style={{ fontFamily: MONO, color: i % 2 ? C.red : C.acid, marginRight: 14 }}>{c.tag}</span>{c.text}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------------ hook */
const Hook: React.FC<any> = ({ s, end }) => {
  const t = useT();
  const pop = usePop();
  const named = pop(s.nameAt, 14);
  const share = pop(s.share.at);
  const tr = s.trend;
  const draw = ramp(t, tr.at, tr.at + 0.9);
  const W = 500, H = 190;
  const mn = Math.min(...tr.values), mx = Math.max(...tr.values), pad = Math.max(0.35, (mx - mn) * 0.3);
  const lo = mn - pad * 2, hi = mx + pad * 0.4;
  const pts = tr.values.map((v: number, i: number) => [(i / (tr.values.length - 1)) * W, H - ((v - lo) / (hi - lo)) * H]);
  const at = draw * (pts.length - 1);
  const i0 = Math.min(Math.floor(at), pts.length - 2);
  const hx = pts[i0][0] + (pts[i0 + 1][0] - pts[i0][0]) * (at - i0);
  const hy = pts[i0][1] + (pts[i0 + 1][1] - pts[i0][1]) * (at - i0);
  const shareVal = s.share.value * easeOut(ramp(t, s.share.at, s.share.at + 0.8));
  return (
    <AbsoluteFill style={{ transform: shake(t, 0.05, 14) + shake(t, s.nameAt, 18) }}>
      <Clip name={s.clip} at={0} dur={end} top={0} height={1250} />
      <AbsoluteFill style={{ background: `linear-gradient(180deg, rgba(${C.bgRGB},.82) 0%, rgba(${C.bgRGB},.1) 34%, rgba(${C.bgRGB},.15) 45%, rgba(${C.bgRGB},.9) 66%)` }} />
      <Hero width={1000 - 60 * named} left={60 - 20 * named} top={470 + 20 * Math.sin(t)} />
      <AbsoluteFill style={{ background: `linear-gradient(180deg, transparent 50%, rgba(${C.bgRGB},.94) 72%)` }} />
      <div style={{ position: "absolute", top: 180, width: "100%", textAlign: "center", opacity: 1 - named }}>
        <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 118, color: C.text, lineHeight: 1.04, textShadow: "0 8px 0 rgba(0,0,0,.5), 0 0 60px #000" }}>{s.line1}</div>
        <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 104, color: C.acid, lineHeight: 1.1, textShadow: "0 8px 0 rgba(0,0,0,.5), 0 0 60px #000", transform: `scale(${1 + 0.03 * Math.sin(t * 9)}) rotate(-2deg)` }}>{s.line2}</div>
      </div>
      {t >= s.nameAt && (
        <div style={{ position: "absolute", top: 180, width: "100%", textAlign: "center", transform: `scale(${2 - named})`, opacity: named }}>
          <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 112, color: C.acid, textShadow: `0 8px 0 rgba(0,0,0,.5), 0 0 70px rgba(${C.acidRGB},.45)` }}>{G.name}</div>
          <div style={{ ...label, fontSize: 40, marginTop: 6, letterSpacing: 2 }}>{s.kicker}</div>
        </div>
      )}
      <Burst at={s.nameAt} x={540} y={260} color={C.acid} reach={620} />
      <div style={{ position: "absolute", left: 60, top: 1300, display: "flex", gap: 26 }}>
        <div style={{ width: 330, height: 330, transform: `scale(${share})`, position: "relative" }}>
          <svg width={330} height={330}>
            <circle cx={165} cy={165} r={138} fill={`rgba(${C.panelRGB},.94)`} stroke="rgba(255,255,255,.12)" strokeWidth={30} />
            <circle cx={165} cy={165} r={138} fill="none" stroke={C.acid} strokeWidth={30} strokeLinecap="round"
              strokeDasharray={`${(shareVal / 100) * 867} 867`} transform="rotate(-90 165 165)" />
          </svg>
          <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
            <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 70, color: C.text }}>{Math.round(shareVal)}%</div>
            <div style={{ ...label, fontSize: 27, color: C.dim, textAlign: "center", lineHeight: 1.1, width: 180 }}>{s.share.label}</div>
          </div>
        </div>
        <div style={{ width: 596, height: 330, background: `rgba(${C.panelRGB},.94)`, border: `3px solid ${C.line}`, borderRadius: R(34), position: "relative", opacity: ramp(t, tr.at - 0.25, tr.at), transform: `translateX(${ramp(t, tr.at - 0.25, tr.at, 80, 0)}px)` }}>
          <div style={{ ...label, fontSize: 32, color: C.dim, position: "absolute", left: 32, top: 22 }}>{tr.label}</div>
          <svg width={590} height={330} style={{ position: "absolute", overflow: "visible" }}>
            <g transform="translate(40,98)">
              <polyline points={[...pts.slice(0, i0 + 1), [hx, hy]].map((p: number[]) => p.join(",")).join(" ")} fill="none" stroke={C.acid} strokeWidth={11} strokeLinecap="round" strokeLinejoin="round" />
              <circle cx={hx} cy={hy} r={17} fill={C.text} stroke={C.acid} strokeWidth={8} />
              <text x={62} y={pts[0][1] + 12} fill={C.dim} fontFamily={BODY} fontWeight={800} fontSize={36}>{dec(tr.values[0])}%</text>
              {draw >= 1 && <text x={W - 4} y={pts[6][1] + 92} textAnchor="end" fill={C.acid} fontFamily={HEAD} fontWeight={900} fontSize={58}>{dec(tr.values[6])}%</text>}
            </g>
          </svg>
        </div>
      </div>
    </AbsoluteFill>
  );
};

/* ----------------------------------------------------------------- gauge */
const Gauge: React.FC<any> = ({ s, end }) => {
  const t = useT();
  const pop = usePop();
  const raw = ramp(t, s.fillFrom, s.fullAt);
  const val = Math.min(1, Math.floor(raw * 12) / 12 + ((raw * 12) % 1) ** 3 / 12);
  const full = t >= s.fullAt;
  const b = pop(s.burst.at - 0.35);
  const RR = 235, len = 2 * Math.PI * RR * 0.75;
  const hue = full ? C.red : C.acid;
  return (
    <AbsoluteFill style={{ transform: shake(t, s.fullAt, 26) }}>
      <Clip name={s.clip} at={s.from} dur={end - s.from} top={300} height={960} />
      <Title text={s.title} from={s.from} color={C.acid} />
      <div style={{ position: "absolute", left: 540 - 290, top: 900, width: 580, height: 580, transform: `scale(${pop(s.from + 0.1) * (full ? 1 + 0.03 * Math.sin(t * 26) : 1)})` }}>
        <svg width={580} height={580}>
          <circle cx={290} cy={290} r={282} fill={`rgba(${C.panelRGB2},.92)`} />
          <g transform="rotate(135 290 290)">
            <circle cx={290} cy={290} r={RR} fill="none" stroke="rgba(255,255,255,.13)" strokeWidth={46} strokeDasharray={`${len} 9999`} strokeLinecap="round" />
            <circle cx={290} cy={290} r={RR} fill="none" stroke={hue} strokeWidth={46} strokeDasharray={`${len * val} 9999`} strokeLinecap="round" />
          </g>
          {Array.from({ length: 11 }, (_, i) => {
            const a = ((135 + 27 * i) * Math.PI) / 180;
            return <line key={i} x1={290 + Math.cos(a) * 190} y1={290 + Math.sin(a) * 190} x2={290 + Math.cos(a) * 172} y2={290 + Math.sin(a) * 172} stroke={C.dim} strokeWidth={5} />;
          })}
        </svg>
        <Img src={hd(s.icon)} style={{ position: "absolute", left: 190, top: 130, width: 200, height: 200, borderRadius: R(100), border: `5px solid ${hue}` }} />
        <div style={{ position: "absolute", top: 335, width: "100%", textAlign: "center", fontFamily: HEAD, fontWeight: 900, fontSize: 108, color: hue, lineHeight: 1 }}>{s.dec ? (val * s.max).toFixed(s.dec).replace(".", ",") : Math.round(val * s.max)}</div>
        <div style={{ position: "absolute", top: 452, width: "100%", textAlign: "center", ...label, fontSize: 38 }}>{s.unit}</div>
      </div>
      <Burst at={s.fullAt} x={540} y={1190} color={C.red} n={24} reach={620} />
      {t > s.burst.at - 0.35 && (
        <div style={{ position: "absolute", top: 330, left: 60, right: 60, textAlign: "center", transform: `scale(${0.5 + 0.5 * b}) rotate(-2deg)`, opacity: b }}>
          <div style={{ display: "inline-block", background: C.red, borderRadius: R(32), padding: "14px 40px 20px", boxShadow: "0 20px 50px rgba(0,0,0,.6)" }}>
            <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 120, color: "#fff", lineHeight: 1.05 }}>{s.burst.big}</div>
            <div style={{ ...label, fontWeight: 900, fontSize: 46, color: "#fff" }}>{s.burst.text}</div>
          </div>
        </div>
      )}
      <div style={{ position: "absolute", top: 1505, left: 60, right: 60, display: "flex", gap: 20, justifyContent: "center" }}>
        {s.chips.map((c: string, i: number) => (
          <div key={c} style={{ ...label, fontSize: 32, padding: "16px 22px", borderRadius: R(22), background: C.panel, border: `3px solid ${C.red}`, transform: `scale(${pop(s.chipsAt + i * 0.2)})`, whiteSpace: "nowrap" }}>{c}</div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

/* ----------------------------------------------------------------- combo */
const Combo: React.FC<any> = ({ s, end }) => {
  const t = useT();
  const pop = usePop();
  const steps = s.steps;
  const total = steps.reduce((a: number, x: any) => a + x.add, 0);
  const colors = [C.teal, C.violet, C.acid];
  const W = 960;
  const now = steps.reduce((a: number, x: any) => a + x.add * easeOut(ramp(t, x.at + 0.1, x.at + 0.75)), 0);
  const over = t >= s.totalAt;
  const tp = pop(s.totalAt);
  let acc = 0;
  return (
    <AbsoluteFill style={{ transform: shake(t, s.totalAt, 22) }}>
      {steps.map((x: any, i: number) => {
        const a = i ? x.at - 0.1 : s.from;
        const b = i < steps.length - 1 ? steps[i + 1].at - 0.1 : end;
        return t >= a - 0.05 && t < b + 0.2 ? <Clip key={i} name={x.clip} at={a} dur={b - a + 0.2} top={290} height={760} /> : null;
      })}
      <Title text={s.title} from={s.from} color={C.acid} />
      <div style={{ position: "absolute", top: 1010, left: 60, width: W, display: "flex", justifyContent: "space-between" }}>
        {steps.map((x: any, i: number) => {
          const p = pop(x.at);
          const on = t >= x.at;
          const cur = on && (i === steps.length - 1 || t < steps[i + 1].at);
          return (
            <div key={i} style={{ width: 300, textAlign: "center", opacity: on ? 1 : 0.35, transform: `scale(${on ? 0.8 + 0.2 * p + (cur ? 0.03 * Math.sin(t * 10) : 0) : 0.8})` }}>
              <div style={{ position: "relative", display: "inline-block" }}>
                <Icon id={x.icon} size={236} glow={on ? colors[i] : "#555"} />
                <div style={{ position: "absolute", left: -18, top: -18, width: 78, height: 78, borderRadius: R(18), background: "#fff", color: C.ink, fontFamily: HEAD, fontWeight: 900, fontSize: 46, lineHeight: "76px", boxShadow: `0 7px 0 ${C.inkShadow}` }}>{x.key}</div>
              </div>
              <div style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 38, color: C.text, marginTop: 12 }}>{x.name}</div>
              <div style={{ ...label, fontSize: 30, color: C.dim, fontWeight: 700 }}>{x.note}</div>
            </div>
          );
        })}
      </div>
      {!s.noBar && <>
      <div style={{ position: "absolute", top: 1440, left: 60, width: W, height: 92, borderRadius: R(46), background: `rgba(${C.panelRGB2},.94)`, border: "4px solid rgba(255,255,255,.2)", overflow: "hidden" }}>
        {steps.map((x: any, i: number) => {
          const left = (acc / total) * W;
          acc += x.add;
          const w = (x.add / total) * W * easeOut(ramp(t, x.at + 0.1, x.at + 0.75));
          return (
            <div key={i} style={{ position: "absolute", left, width: w, height: "100%", background: colors[i], overflow: "hidden", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: HEAD, fontWeight: 900, fontSize: 38, color: C.ink }}>
              {w > 60 ? `+${x.add}` : ""}
            </div>
          );
        })}
      </div>
      <div style={{ position: "absolute", left: 60 + (s.threshold / total) * W - 4, top: 1418, width: 8, height: 136, background: C.red, borderRadius: R(4) }} />
      <div style={{ position: "absolute", left: 60 + (s.threshold / total) * W - 80, top: 1556, width: 160, textAlign: "center", fontFamily: HEAD, fontWeight: 900, fontSize: 40, color: C.red }}>{s.threshold}</div>
      <div style={{ position: "absolute", top: 1556, left: 60, fontFamily: HEAD, fontWeight: 900, fontSize: 44, color: C.text }}>{Math.round(now)} {s.unit}</div>
      </>}
      {over && (
        <div style={{ position: "absolute", top: 440, width: "100%", textAlign: "center", transform: `scale(${2.2 - 1.2 * tp}) rotate(-4deg)`, opacity: tp, fontFamily: HEAD, fontWeight: 900, color: C.acid, textShadow: "0 12px 0 rgba(0,0,0,.6), 0 0 80px #000" }}>
          <div style={{ fontSize: s.totalBig ? 200 : 270, lineHeight: 1 }}>{s.totalBig ?? total}</div>
          <div style={{ fontSize: 62, color: "#fff" }}>{s.totalText ?? `${s.unit} ЗА ПРОКАСТ`}</div>
        </div>
      )}
      <Burst at={s.totalAt} x={540} y={620} color={C.acid} n={26} reach={700} />
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------------- ult */
const Ult: React.FC<any> = ({ s, end }) => {
  const t = useT();
  const pop = usePop();
  const top = s.shield[s.shield.length - 1];
  const v = easeOut(ramp(t, s.shieldAt, s.shieldAt + 1.5));
  const p2 = pop(s.second.at);
  return (
    <AbsoluteFill style={{ transform: shake(t, s.second.at, 20) }}>
      <Clip name={s.clip} at={s.from} dur={end - s.from} top={290} height={1000} />
      <Title text={s.title} from={s.from} color={C.acid} />
      <div style={{ position: "absolute", left: 60, top: 1120, width: 960, background: C.panel, border: `4px solid ${C.teal}`, borderRadius: R(40), padding: 30, boxSizing: "border-box", display: "flex", gap: 30, transform: `translateY(${(1 - pop(s.from + 0.15)) * 300}px)` }}>
        <Icon id={s.icon} size={220} glow={C.teal} />
        <div style={{ flex: 1 }}>
          <div style={{ ...label, fontSize: 36, color: C.dim }}>{s.shieldLabel}</div>
          <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 112, color: C.teal, lineHeight: 1.05 }}>{fmt(v * top)}</div>
          <div style={{ display: "flex", gap: 12, marginTop: 8 }}>
            {s.shield.map((x: number, i: number) => {
              const f = ramp(v * top, i ? s.shield[i - 1] : 0, x);
              return <div key={i} style={{ flex: 1, height: 26, borderRadius: R(13), background: "rgba(255,255,255,.14)", overflow: "hidden" }}><div style={{ width: `${f * 100}%`, height: "100%", background: C.teal }} /></div>;
            })}
          </div>
        </div>
      </div>
      <div style={{ position: "absolute", left: 60, top: 1430, width: 960, background: C.acid, borderRadius: R(40), padding: 24, boxSizing: "border-box", display: "flex", gap: 28, alignItems: "center", transform: `scale(${p2})` }}>
        <Icon id={s.second.icon} size={160} glow={C.ink} />
        <div style={{ color: C.ink }}>
          <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 64, lineHeight: 1.1 }}>{s.second.name}</div>
          <div style={{ ...label, color: C.ink, fontSize: 41, fontWeight: 900 }}>{s.second.text}</div>
        </div>
      </div>
      <Burst at={s.second.at} x={540} y={760} color={C.acid} n={22} reach={600} />
    </AbsoluteFill>
  );
};

/* ---------------------------------------------------------------- skills */
const Skills: React.FC<any> = ({ s }) => {
  const t = useT();
  const pop = usePop();
  const x0 = 196, cell = 68, y0 = 400, rowH = 196;
  const colors: Record<string, string> = { Q: C.teal, W: C.violet, E: C.acid, R: C.gold };
  const pts: { x: number; y: number; at: number; lv: number; key: string }[] = [];
  s.rows.forEach((r: any, ri: number) => r.levels.forEach((lv: number) => pts.push({ x: x0 + (lv - 1) * cell + cell / 2, y: y0 + ri * rowH + 80, at: s.cues[lv], lv, key: r.key })));
  pts.sort((a, b) => a.lv - b.lv);
  return (
    <AbsoluteFill>
      <Title text={s.title} from={s.from} color={C.acid} />
      {s.rows.map((r: any, ri: number) => {
        const p = pop(s.from + 0.15 + ri * 0.08);
        return (
          <div key={r.key} style={{ position: "absolute", left: 40, top: y0 + ri * rowH, width: 1000, height: 160, transform: `translateX(${(1 - p) * -500}px)` }}>
            <div style={{ position: "absolute", left: 156, top: 8, width: 12 * cell, height: 144, borderRadius: R(20), background: "rgba(255,255,255,.05)", border: `2px solid ${C.line}`, boxSizing: "border-box" }} />
            <Icon id={r.icon} size={142} glow={colors[r.key]} style={{ position: "absolute", top: 9 }} radius={R(22)} />
            <div style={{ position: "absolute", left: -8, top: -2, width: 52, height: 52, borderRadius: R(13), background: "#fff", color: C.ink, fontFamily: HEAD, fontWeight: 900, fontSize: 31, textAlign: "center", lineHeight: "50px" }}>{r.key}</div>
            {Array.from({ length: s.columns - 1 }, (_, i) => <div key={i} style={{ position: "absolute", left: 156 + (i + 1) * cell, top: 20, width: 2, height: 120, background: "rgba(255,255,255,.07)" }} />)}
          </div>
        );
      })}
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        {pts.slice(1).map((p, i) => {
          const a = pts[i];
          const k = ramp(t, p.at - 0.14, p.at);
          return k > 0 ? <line key={i} x1={a.x} y1={a.y} x2={a.x + (p.x - a.x) * k} y2={a.y + (p.y - a.y) * k} stroke="#fff" strokeOpacity={0.55} strokeWidth={7} strokeLinecap="round" /> : null;
        })}
      </svg>
      {pts.map((p) => {
        const k = pop(p.at, 10, 260);
        return (
          <div key={p.lv} style={{ position: "absolute", left: p.x - 32, top: p.y - 46, width: 64, height: 92, borderRadius: R(16), background: colors[p.key], boxShadow: `0 0 34px ${colors[p.key]}`, color: C.ink, fontFamily: HEAD, fontWeight: 900, fontSize: p.lv > 9 ? 34 : 44, textAlign: "center", lineHeight: "90px", transform: `scale(${k})`, letterSpacing: -2 }}>{p.lv}</div>
        );
      })}
      <div style={{ position: "absolute", top: 1200, left: 0, width: "100%", display: "flex", justifyContent: "center", alignItems: "center", gap: 24 }}>
        {s.order.map((k: string, i: number) => {
          const row = s.rows.find((r: any) => r.key === k);
          const p = pop(s.orderAt[i]);
          return (
            <React.Fragment key={k}>
              {i > 0 && <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 70, color: C.dim, opacity: p }}>›</div>}
              <div style={{ textAlign: "center", transform: `scale(${p})` }}>
                <Icon id={row.icon} size={230 - i * 22} glow={colors[k]} />
                <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 38, color: colors[k], marginTop: 8 }}>{["МАКС", "ДРУГЕ", "ОСТАННЄ"][i]}</div>
              </div>
            </React.Fragment>
          );
        })}
      </div>
      <div style={{ position: "absolute", top: 1535, width: "100%", textAlign: "center", ...label, fontSize: 40, color: C.gold, opacity: ramp(t, s.from + 0.9, s.from + 1.2) }}>{s.note}</div>
    </AbsoluteFill>
  );
};

/* --------------------------------------------------------------- talents */
const Talents: React.FC<any> = ({ s }) => {
  const t = useT();
  const pop = usePop();
  const n = s.tiers.length;
  const yOf = (i: number) => 1335 - i * 285; // level 10 at the bottom, 25 on top, as in the game
  const cx = 540;
  const grown = s.tiers.reduce((a: number, x: any) => a + easeOut(ramp(t, x.at - 0.45, x.at)), 0);
  const trunkTop = 1560 - grown * 285;
  const fin = pop(s.final.at);
  const branch = (y: number, side: number) => `M${cx} ${y + 120} C ${cx + side * 10} ${y + 40}, ${cx + side * 60} ${y + 6}, ${cx + side * 130} ${y}`;
  return (
    <AbsoluteFill>
      <Title text={s.title} from={s.from} color={C.acid} top={170} />
      <svg width={1080} height={1920} style={{ position: "absolute" }}>
        {[-1, 1].map((k) => <path key={k} d={`M${cx} 1560 q ${k * 60} 30 ${k * 120} 90 M${cx} 1560 q ${k * 20} 50 ${k * 40} 110`} stroke={C.deep} strokeWidth={14} fill="none" strokeLinecap="round" />)}
        <line x1={cx} y1={1570} x2={cx} y2={yOf(n - 1) + 20} stroke={C.deep} strokeOpacity={0.35 * ramp(t, s.from + 0.2, s.from + 0.6)} strokeWidth={30} strokeLinecap="round" />
        <line x1={cx} y1={1570} x2={cx} y2={Math.max(trunkTop, yOf(n - 1) + 20)} stroke={C.deep} strokeWidth={30} strokeLinecap="round" />
        <line x1={cx} y1={1570} x2={cx} y2={Math.max(trunkTop, yOf(n - 1) + 20)} stroke={C.acid} strokeOpacity={0.55 + 0.25 * Math.sin(t * 5)} strokeWidth={9} strokeLinecap="round" />
        {s.tiers.map((x: any, i: number) => [-1, 1].map((k) => <path key={`g${i}${k}`} d={branch(yOf(i), k)} stroke={C.deep} strokeOpacity={0.35 * ramp(t, s.from + 0.2, s.from + 0.6)} strokeWidth={13} fill="none" strokeLinecap="round" />))}
        {s.tiers.map((x: any, i: number) => {
          const g = easeOut(ramp(t, x.at - 0.1, x.at + 0.35));
          const chosen = t >= (x.pickAt ?? x.at + 0.9);
          return ["left", "right"].map((side) => {
            const good = chosen && x.pick === side;
            return <path key={side + i} d={branch(yOf(i), side === "left" ? -1 : 1)} stroke={good ? C.acid : C.deep} strokeWidth={good ? 20 : 13} fill="none" strokeLinecap="round" strokeDasharray={240} strokeDashoffset={240 * (1 - g)} />;
          });
        })}
      </svg>
      {s.tiers.map((x: any, i: number) => {
        const y = yOf(i);
        const pk = x.pickAt ?? x.at + 0.9;
        const chosen = t >= pk;
        const node = pop(x.at - 0.05);
        return (
          <React.Fragment key={i}>
            {["left", "right"].map((side) => {
              const d = x[side];
              const p = pop(x.at + (side === "left" ? 0.1 : 0.2));
              const good = chosen && x.pick === side;
              const bad = chosen && x.pick !== side;
              const flash = side === "left" && x.flashLeftAt && t >= x.flashLeftAt && !chosen;
              const gp = pop(pk);
              return (
                <div key={side} style={{
                  position: "absolute", top: y - 108, left: side === "left" ? 24 : 628, width: 428, height: 216, boxSizing: "border-box", padding: "14px 24px",
                  borderRadius: R(32), background: good ? `linear-gradient(135deg,${C.goodA},${C.goodB})` : C.panel, border: `4px solid ${good ? C.goodBorder : flash ? C.gold : C.line}`,
                  boxShadow: good ? `0 0 70px rgba(${C.acidRGB},.65)` : "none", color: good ? C.ink : C.text, opacity: p * (bad ? 0.62 : 1),
                  transform: `translateX(${(1 - p) * (side === "left" ? -200 : 200)}px) scale(${good ? 0.94 + 0.09 * gp : bad ? 0.94 : 1})`,
                }}>
                  <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 60, lineHeight: 1.1, whiteSpace: "nowrap" }}>{d.big}</div>
                  <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: d.text.length > 16 ? 33 : 36, lineHeight: 1.1, whiteSpace: "nowrap" }}>{d.text}</div>
                  <div style={{ position: "absolute", left: 24, right: 24, bottom: 20, display: "flex", alignItems: "center", gap: 14 }}>
                    <div style={{ flex: 1, height: 20, borderRadius: R(10), background: good ? `rgba(${C.panelRGB},.22)` : "rgba(255,255,255,.14)", overflow: "hidden" }}>
                      <div style={{ width: `${d.pick * easeOut(ramp(t, x.at + 0.2, x.at + 0.9))}%`, height: "100%", background: good ? C.ink : C.violet, borderRadius: R(10) }} />
                    </div>
                    <div style={{ fontFamily: BODY, fontWeight: 900, fontSize: 34 }}>{d.pick}%</div>
                  </div>
                  {d.wr && t > x.at + 0.5 && (
                    <div style={{ position: "absolute", right: 14, top: -36, background: good ? C.ink : C.tag, color: C.acid, borderRadius: R(18), padding: "5px 16px", fontFamily: BODY, fontWeight: 900, fontSize: 31, transform: `scale(${pop(x.at + 0.5)})`, whiteSpace: "nowrap" }}>▲ {dec(d.wr)}% ВР</div>
                  )}
                  {side === "left" && x.leftTag && t > (x.flashLeftAt ?? x.at) && (
                    <div style={{ position: "absolute", left: 18, top: -36, background: C.gold, color: C.ink, borderRadius: R(18), padding: "5px 16px", fontFamily: BODY, fontWeight: 900, fontSize: 31, transform: `scale(${pop(x.flashLeftAt ?? x.at)})` }}>{x.leftTag}</div>
                  )}
                </div>
              );
            })}
            <div style={{ position: "absolute", left: cx - 66, top: y - 22, width: 132, height: 132, borderRadius: R(66), background: C.ink, border: `7px solid ${chosen ? C.acid : C.gold}`, boxSizing: "border-box", textAlign: "center", lineHeight: "116px", fontFamily: HEAD, fontWeight: 900, fontSize: 54, color: C.gold, opacity: 0.35 + 0.65 * Math.min(1, node), transform: `scale(${pop(s.from + 0.2 + i * 0.1) * (0.72 + 0.28 * node)})` }}>{x.level}</div>
            <Burst at={pk} x={842} y={y} color={C.acid} n={14} reach={300} />
          </React.Fragment>
        );
      })}
      <div style={{ position: "absolute", top: 1470, left: 24, width: 420, ...label, fontWeight: 700, fontSize: 29, color: C.dim, lineHeight: 1.35, opacity: ramp(t, s.tiers[0].at + 0.5, s.tiers[0].at + 0.9) * (1 - Math.min(1, fin)) }}>
        % — як часто беруть<br />▲ ВР — вищий вінрейт
      </div>
      {t > s.final.at && (
        <div style={{ position: "absolute", top: 1495, left: 60, right: 60, textAlign: "center", transform: `scale(${fin})` }}>
          <span style={{ display: "inline-block", background: C.gold, color: C.ink, borderRadius: R(28), padding: "18px 34px", fontFamily: HEAD, fontWeight: 900, fontSize: 48 }}>{s.final.text} <span style={{ display: "inline-block", transform: `translateX(${8 * Math.sin(t * 14)}px)` }}>→</span></span>
        </div>
      )}
    </AbsoluteFill>
  );
};

/* ----------------------------------------------------------------- roles */
const Roles: React.FC<any> = ({ s }) => {
  const t = useT();
  return (
    <AbsoluteFill>
      <Hero width={900} left={330} top={760} opacity={ramp(t, s.from, s.from + 0.3) * 0.9} />
      <AbsoluteFill style={{ background: `linear-gradient(180deg, transparent 45%, rgba(${C.bgRGB},.35) 100%)` }} />
      <Title text={s.title} from={s.from} color={C.acid} size={92} />
      <div style={{ position: "absolute", top: 350, left: 60, ...label, fontSize: 34, color: C.dim }}>ВІНРЕЙТ НА ПОЗИЦІЯХ</div>
      {s.rows.map(([k, name, wr, pick]: any, i: number) => {
        const on = s.focus.includes(k);
        const g = easeOut(ramp(t, s.from + 0.2 + i * 0.1, s.from + 0.8 + i * 0.1));
        const w = (wr / Math.max(...s.rows.map((r: any) => r[2]))) * 900;
        return (
          <div key={k} style={{ position: "absolute", left: 60, top: 410 + i * 128, width: w * g, height: 110, borderRadius: R(26), overflow: "hidden", background: on ? `linear-gradient(90deg,${C.goodB},${C.goodA})` : C.bar, color: on ? C.ink : C.text, boxShadow: on ? `0 0 ${40 + 16 * Math.sin(t * 8)}px rgba(${C.acidRGB},.5)` : "none" }}>
            <div style={{ position: "absolute", left: 22, top: 18, fontFamily: HEAD, fontWeight: 900, fontSize: 56 }}>{k}</div>
            <div style={{ position: "absolute", left: 100, top: 18, fontFamily: BODY, fontWeight: 900, fontSize: 36, whiteSpace: "nowrap" }}>{name}</div>
            <div style={{ position: "absolute", left: 100, top: 62, fontFamily: BODY, fontWeight: 700, fontSize: 28, opacity: 0.8, whiteSpace: "nowrap" }}>{pick}% ігор</div>
            <div style={{ position: "absolute", right: 24, top: 20, fontFamily: HEAD, fontWeight: 900, fontSize: 50 }}>{wr > 45 || g > 0.9 ? `${dec(wr)}%` : ""}</div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

/** Two-bar comparison shown in a build's spotlight area, e.g. item timing vs win rate. */
const Stat: React.FC<{ st: any; accent: string }> = ({ st, accent }) => {
  const t = useT();
  const pop = usePop();
  const p = pop(st.at, 13, 190);
  const H = 330;
  return (
    <div style={{ position: "absolute", left: 90, top: 440, width: 900, height: 560, background: C.panel, border: `4px solid ${accent}`, borderRadius: R(40),
      boxSizing: "border-box", padding: "26px 40px", transform: `scale(${0.6 + 0.4 * p})`, opacity: Math.min(1, p * 1.4), zIndex: 6 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
        <Img src={hd(st.icon)} style={{ width: 130, height: 95, borderRadius: R(16), border: `4px solid ${accent}`, objectFit: "cover" }} />
        <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 46, color: C.text, lineHeight: 1.1 }}>{st.title}</div>
      </div>
      <div style={{ display: "flex", justifyContent: "space-around", alignItems: "flex-end", height: H, marginTop: 24 }}>
        {st.bars.map((b: any, i: number) => {
          const at = st.at + 0.25 + (b.delay ?? i * 0.9);
          const g = easeOut(ramp(t, at, at + 0.7));
          const col = b.good ? C.acid : C.red;
          return (
            <div key={i} style={{ width: 300, textAlign: "center" }}>
              <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 76, color: col, opacity: g }}>{Math.round(b.value * g)}%</div>
              <div style={{ height: 175 * (b.value / Math.max(...st.bars.map((x: any) => x.value))) * g, background: col, borderRadius: `${R(18)}px ${R(18)}px ${R(6)}px ${R(6)}px`, margin: "8px auto 0", width: 190, boxShadow: `0 0 36px ${col}88` }} />
              <div style={{ fontFamily: BODY, fontWeight: 900, fontSize: 36, color: C.text, marginTop: 12, opacity: ramp(t, at - 0.2, at) }}>{b.label}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/* ----------------------------------------------------------------- build */
const Build: React.FC<any> = ({ s }) => {
  const t = useT();
  const pop = usePop();
  const items = s.items;
  let cur = -1;
  items.forEach((x: any, i: number) => { if (t >= x.at) cur = i; });
  const n = items.length;
  const slotW = n > 3 ? 226 : 290, slotH = slotW * 0.727, gap = n > 3 ? 18 : 30;
  const rowW = n * slotW + (n - 1) * gap;
  const slotX = (i: number) => 540 - rowW / 2 + i * (slotW + gap);
  const SY = 1230;
  const BW = 700, BH = 509, BX = 190, BY = 455;
  const gold = items.reduce((a: number, x: any) => a + x.gold * easeOut(ramp(t, x.at, x.at + 0.4)), 0);
  const it = items[Math.max(cur, 0)];
  const ip = cur >= 0 ? pop(it.at, 12, 210) : 0;
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", top: 160, width: "100%", display: "flex", gap: 18, justifyContent: "center", transform: `translateY(${(1 - pop(s.from)) * -120}px)` }}>
        <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 36, background: C.text, color: C.ink, borderRadius: R(16), padding: "8px 22px" }}>{s.role}</span>
        <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 36, border: `3px solid ${s.accent}`, color: s.accent, borderRadius: R(16), padding: "5px 22px" }}>ЗБІРКА {s.n}</span>
        {s.roleStat && <span style={{ fontFamily: BODY, fontWeight: 900, fontSize: 36, border: `3px solid ${C.line}`, color: C.text, borderRadius: R(16), padding: "5px 22px" }}>{s.roleStat}</span>}
      </div>
      <Title text={s.title} from={s.from + 0.05} color={s.accent} top={240} size={100} />

      {/* rays behind the spotlight item */}
      <svg width={1080} height={1920} style={{ position: "absolute", opacity: cur >= 0 ? 0.5 : 0.18 }}>
        <g transform={`translate(540 ${BY + BH / 2}) rotate(${t * 22})`}>
          {Array.from({ length: 14 }, (_, i) => <path key={i} d="M0 0 L-52 -640 L52 -640 Z" transform={`rotate(${(i * 360) / 14})`} fill={`url(#ray${s.from})`} />)}
        </g>
        <defs><linearGradient id={`ray${s.from}`} x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor={s.accent} stopOpacity={0.7} /><stop offset="1" stopColor={s.accent} stopOpacity={0} /></linearGradient></defs>
      </svg>
      {cur < 0 && <Hero width={760} left={150} top={400} opacity={ramp(t, s.from, s.from + 0.2)} />}

      {/* empty inventory slots */}
      {items.map((x: any, i: number) => (
        <div key={i} style={{ position: "absolute", left: slotX(i), top: SY, width: slotW, height: slotH, borderRadius: R(24), border: `4px dashed ${C.line}`, background: `rgba(${C.panelRGB2},.75)`, boxSizing: "border-box", transform: `scale(${pop(s.from + 0.1 + i * 0.06)})` }} />
      ))}

      {/* every item: huge spotlight, then it flies into its slot */}
      {items.map((x: any, i: number) => {
        if (t < x.at) return null;
        const inn = pop(x.at, 12, 210);
        const next = items[i + 1];
        const leaveAt = next ? next.at - 0.06 : s.stat ? s.stat.at - 0.06 : Infinity;
        const out = leaveAt < Infinity ? easeOut(ramp(t, leaveAt, leaveAt + 0.3)) : 0;
        const w = BW + (slotW - BW) * out, h = BH + (slotH - BH) * out;
        const left = BX + (slotX(i) - BX) * out;
        const top = BY + (SY - BY) * out - Math.sin(out * Math.PI) * 60;
        const bob = out ? 0 : 8 * Math.sin(t * 4);
        const blink = THEME.itemIn === "blink";
        const lock = THEME.itemIn === "lockon";
        const zoom = easeOut(ramp(t, x.at, x.at + 0.32));
        const enter = blink
          ? `translateX(${(1 - inn) * -300}px) skewX(${(1 - inn) * -14}deg) scale(${0.86 + 0.14 * inn})`
          : lock ? `scale(${1.5 - 0.5 * zoom})`
          : `scale(${0.3 + 0.7 * inn}) rotate(${(1 - inn) * 14}deg)`;
        const ghosts = blink && !out && t - x.at < 0.5;
        return (
          <React.Fragment key={i}>
          {ghosts && [3, 2, 1].map((g) => (
            <Img key={g} src={hd(x.id)} style={{ position: "absolute", left: left - g * 95 * (1 - ramp(t, x.at, x.at + 0.5)), top: top + bob, width: w, height: h, borderRadius: R(44),
              objectFit: "cover", opacity: (0.42 - g * 0.11) * (1 - ramp(t, x.at + 0.1, x.at + 0.5)), filter: `drop-shadow(0 0 30px ${s.accent})`, zIndex: 3 }} />
          ))}
          <div style={{ position: "absolute", left, top: top + bob, width: w, height: h, zIndex: i === cur ? 5 : 4, transform: out ? `rotate(${Math.sin(out * Math.PI) * -10}deg)` : enter }}>
            <div style={{ position: "absolute", inset: 0, borderRadius: R(24) + 20 * (1 - out), overflow: "hidden", border: `${5 + 3 * (1 - out)}px solid ${s.accent}`, boxShadow: `0 0 ${40 + 60 * (1 - out)}px ${s.accent}99, 0 24px 50px rgba(0,0,0,.65)`, boxSizing: "border-box" }}>
              <Img src={hd(x.id)} style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} />
              <div style={{ position: "absolute", top: 0, bottom: 0, width: "45%", left: `${ramp(t, x.at + 0.1, x.at + 0.6, -60, 140)}%`, background: "linear-gradient(100deg, transparent, rgba(255,255,255,.55), transparent)" }} />
            </div>
            {x.count && <div style={{ position: "absolute", right: -10, bottom: -14, background: C.gold, color: C.ink, fontFamily: HEAD, fontWeight: 900, fontSize: 40 + 34 * (1 - out), borderRadius: R(18), padding: "2px 16px" }}>×{x.count}</div>}
            {lock && out < 0.2 && <>
              <Brackets w={w} h={h} k={zoom} spread={260} len={70} thick={9} color={C.red} />
              <svg width={w} height={h} style={{ position: "absolute", left: 0, top: 0, opacity: 0.8 * (1 - zoom) + 0.25 }}>
                <line x1={w / 2} y1={0} x2={w / 2} y2={h} stroke={C.red} strokeWidth={3} /><line x1={0} y1={h / 2} x2={w} y2={h / 2} stroke={C.red} strokeWidth={3} />
                <circle cx={w / 2} cy={h / 2} r={60 + 140 * (1 - zoom)} fill="none" stroke={C.red} strokeWidth={4} />
              </svg>
              <div style={{ position: "absolute", left: 0, top: -50, fontFamily: MONO, fontWeight: 800, fontSize: 30, color: zoom >= 1 ? C.acid : C.red, letterSpacing: 3, background: `rgba(${C.bgRGB},.8)`, padding: "2px 10px" }}>
                {zoom >= 1 ? "■ LOCKED" : "◎ ACQUIRING"} · {String(Math.round(3000 * (1 - zoom) + 550)).padStart(4, "0")} M
              </div>
            </>}
            {x.time && out < 0.4 && <div style={{ position: "absolute", right: -22, top: -30, background: C.text, color: C.ink, fontFamily: HEAD, fontWeight: 900, fontSize: 48, borderRadius: R(22), padding: "8px 24px", transform: "rotate(4deg)" }}>{x.time}</div>}
          </div>
          </React.Fragment>
        );
      })}
      {/* the last item also gets a copy in its slot, so the full build reads at once */}
      {cur === n - 1 && !s.stat && (
        <Img src={hd(items[n - 1].id)} style={{ position: "absolute", left: slotX(n - 1), top: SY, width: slotW, height: slotH, borderRadius: R(24), border: `5px solid ${s.accent}`, boxSizing: "border-box", objectFit: "cover", transform: `scale(${pop(items[n - 1].at + 0.25)})` }} />
      )}
      {items.map((x: any, i: number) => t >= x.at && (
        <div key={i} style={{ position: "absolute", left: slotX(i) - 10, width: slotW + 20, top: SY + slotH + 12, textAlign: "center", fontFamily: BODY, fontWeight: 900, fontSize: n > 3 ? 31 : 36, color: i === cur ? s.accent : C.text, opacity: ramp(t, x.at, x.at + 0.2), whiteSpace: "nowrap" }}>{x.name}</div>
      ))}
      {cur >= 0 && <Burst at={it.at} x={540} y={BY + BH / 2} color={s.accent} n={18} reach={620} />}
      {s.stat && t >= s.stat.at && <Stat st={s.stat} accent={s.accent} />}
      {cur >= 0 && !(s.stat && t >= s.stat.at) && (
        <div style={{ position: "absolute", top: 1000, width: "100%", textAlign: "center", transform: `translateY(${(1 - ip) * 40}px)`, opacity: ip }}>
          <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 84, color: C.text, lineHeight: 1.1, textShadow: "0 6px 0 rgba(0,0,0,.5)" }}>{it.name}</div>
          <div style={{ fontFamily: BODY, fontWeight: 800, fontSize: 46, color: s.accent }}>{it.why}</div>
        </div>
      )}
      <div style={{ position: "absolute", top: 1500, width: "100%", display: "flex", justifyContent: "center", alignItems: "center", gap: 16, opacity: cur >= 0 ? 1 : 0 }}>
        <div style={{ width: 54, height: 54, borderRadius: R(27), background: "radial-gradient(circle at 35% 30%, #fff3b8, #ffc94a 45%, #b77a12)", transform: `rotateY(${t * 300}deg)` }} />
        <span style={{ fontFamily: HEAD, fontWeight: 900, fontSize: 56, color: C.gold }}>{fmt(gold)}</span>
      </div>
    </AbsoluteFill>
  );
};

/* -------------------------------------------------------------- counters */
const Counters: React.FC<any> = ({ s }) => {
  const t = useT();
  const pop = usePop();
  const row = (x: any, y: number, h: number, good: boolean) => {
    const p = pop(x.at - 0.1);
    const col = good ? C.acid : C.red;
    const g = easeOut(ramp(t, x.at, x.at + 0.6));
    const w = (h * 16) / 9;
    return (
      <div key={x.id} style={{ position: "absolute", left: 60, top: y, width: 960, height: h, opacity: Math.min(1, p), transform: `translateX(${(1 - p) * (good ? 400 : -400)}px)` }}>
        <div style={{ position: "absolute", left: w - 30, top: h * 0.12, width: (960 - w + 30) * g, height: h * 0.76, background: good ? `linear-gradient(90deg,rgba(${C.goodBRGB},.2),rgba(${C.acidRGB},.85))` : "linear-gradient(90deg,rgba(160,20,40,.3),rgba(255,77,94,.95))", borderRadius: R(26) }} />
        <Icon id={x.id} size={w} h={h} glow={col} radius={R(26)} style={{ position: "absolute" }} />
        <div style={{ position: "absolute", left: w + 26, top: h / 2 - (h > 200 ? 84 : h < 150 ? 48 : 58), color: C.text, textShadow: "0 3px 10px rgba(0,0,0,.6)" }}>
          <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: h > 200 ? 58 : h < 150 ? 32 : 37, whiteSpace: "nowrap" }}>{x.name}</div>
          <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: h > 200 ? 84 : h < 150 ? 50 : 60, lineHeight: 1 }}>{x.d > 0 ? "+" : "−"}{dec(Math.abs(x.d) * g)}%</div>
        </div>
      </div>
    );
  };
  return (
    <AbsoluteFill style={{ transform: shake(t, s.bad[0].at, 20) }}>
      <Title text={s.title} from={s.from} color={C.red} />
      <div style={{ position: "absolute", top: 318, width: "100%", textAlign: "center", ...label, fontSize: 36, color: C.dim }}>ЯК ЗМІНЮЄТЬСЯ ТВІЙ ВІНРЕЙТ</div>
      <Hero width={760} left={160} top={690} opacity={0.85 * ramp(t, s.bad[1].at - 0.35, s.bad[1].at - 0.1, 1, 0)} />
      {row(s.bad[0], 400, 270, false)}
      {row(s.bad[1], 694, 168, false)}
      {row(s.bad[2], 886, 168, false)}
      <div style={{ position: "absolute", top: 1086, width: "100%", textAlign: "center", fontFamily: HEAD, fontWeight: 900, fontSize: 62, color: C.acid, transform: `scale(${pop(s.goodAt)})` }}>{s.goodTitle}</div>
      {s.good.length > 2 ? <>
        {row(s.good[0], 1176, 136, true)}
        {row(s.good[1], 1328, 136, true)}
        {row(s.good[2], 1480, 136, true)}
      </> : <>
        {row(s.good[0], 1190, 182, true)}
        {row(s.good[1], 1396, 182, true)}
      </>}
    </AbsoluteFill>
  );
};

/* ------------------------------------------------------------------- cta */
const Cta: React.FC<any> = ({ s }) => {
  const t = useT();
  const pop = usePop();
  const side = (name: string, item: string, at: number, left: number, col: string, rot: number) => {
    const p = pop(at);
    return (
      <div style={{ position: "absolute", left, top: 190, width: 470, textAlign: "center", transform: `scale(${p}) rotate(${rot + Math.sin(t * 3 + left) * 1.2}deg)` }}>
        <Icon id={item} size={430} h={312} glow={col} radius={R(40)} style={{ margin: "0 auto" }} />
        <div style={{ fontFamily: HEAD, fontWeight: 900, fontSize: name.length > 8 ? 52 : 66, color: col, marginTop: 14, textShadow: "0 6px 0 rgba(0,0,0,.5)", whiteSpace: "nowrap" }}>{name}</div>
      </div>
    );
  };
  return (
    <AbsoluteFill>
      <Hero width={940} left={90} top={530} />
      <AbsoluteFill style={{ background: `linear-gradient(180deg, transparent 52%, rgba(${C.bgRGB},.93) 76%)` }} />
      {side(s.left, s.leftItem, s.from + 0.1, 50, C.acid, -4)}
      {side(s.right, s.rightItem, s.rightAt, 560, C.gold, 4)}
      <div style={{ position: "absolute", left: 540 - 75, top: 270, width: 150, height: 150, borderRadius: R(75), background: C.red, fontFamily: HEAD, fontWeight: 900, fontSize: 56, color: "#fff", textAlign: "center", lineHeight: "146px", transform: `scale(${pop(s.rightAt + 0.1) * (1 + 0.05 * Math.sin(t * 9))})`, boxShadow: "0 0 60px rgba(255,77,94,.7)" }}>VS</div>
      {s.lines.map((l: any, i: number) => (
        <div key={i} style={{ position: "absolute", top: 1340 + i * 135, width: "100%", textAlign: "center", transform: `scale(${pop(l.at) * (1 + 0.02 * Math.sin(t * 7 + i))})` }}>
          <span style={{ display: "inline-block", fontFamily: HEAD, fontWeight: 900, fontSize: 52, padding: "18px 38px", borderRadius: R(30), background: i ? C.acid : C.text, color: C.ink }}>{l.text}</span>
        </div>
      ))}
    </AbsoluteFill>
  );
};

export const SCENES: Record<string, React.FC<any>> = {
  hook: Hook, gauge: Gauge, combo: Combo, ult: Ult, skills: Skills, talents: Talents, roles: Roles, build: Build, counters: Counters, cta: Cta, ranges: Ranges,
};
