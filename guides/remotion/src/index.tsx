import React from "react";
import { AbsoluteFill, Composition, registerRoot, staticFile } from "remotion";
import { loadFont } from "@remotion/fonts";
import { Backdrop, BODY, C, easeOut, FPS, G, HEAD, ramp, THEME, useT } from "./lib";
import { SCENES } from "./scenes";

loadFont({ family: HEAD, url: staticFile("fonts/Unbounded.ttf"), weight: "200 900" });
loadFont({ family: BODY, url: staticFile("fonts/Montserrat.ttf"), weight: "100 900" });

const TOTAL = Math.round(G.duration * FPS);

/** Slimy three-band wipe hiding every cut. */
const Wipe: React.FC<{ at: number }> = ({ at }) => {
  const t = useT() - at;
  if (t < -0.27 || t > 0.3) return null;
  return (
    <svg width={1080} height={1920} style={{ position: "absolute" }}>
      {[C.violet, C.acid, C.glow2].map((col, i) => {
        const inn = easeOut(ramp(t, -0.27 + i * 0.05, 0.0));
        const out = easeOut(ramp(t, 0.02 + (2 - i) * 0.03, 0.3));
        const bottom = 2100 - 2400 * inn; // leading edge rises
        const top = 2100 - 2400 * out; // trailing edge follows
        const wave = (y: number, ph: number) =>
          Array.from({ length: 55 }, (_, k) => `${k * 20},${y + Math.sin(k * 0.278 + ph + i) * 70}`);
        return <polygon key={i} points={[...wave(bottom, t * 9), ...wave(top, t * 9 + 2).reverse()].join(" ")} fill={col} />;
      })}
    </svg>
  );
};

/** Wipe variant "blade": two dark halves slam shut along a diagonal cut, a white-hot slash flashes, then they slide apart. */
const BladeWipe: React.FC<{ at: number }> = ({ at }) => {
  const t = useT() - at;
  if (t < -0.27 || t > 0.32) return null;
  const cx = 540, cy = 960;
  const d = [0.6, -0.8], n = [0.8, 0.6]; // cut direction and its normal
  const inn = easeOut(ramp(t, -0.27, -0.02));
  const out = easeOut(ramp(t, 0.06, 0.32));
  const half = (side: number) => {
    const off = side * (1 - inn) * 1500; // closing along the normal
    const slide = side * out * 2600; // opening along the cut
    const P = (a: number, b: number) => `${cx + d[0] * a + n[0] * b},${cy + d[1] * a + n[1] * b}`;
    const base = side * 4;
    return [P(-2600 + slide, off + base), P(2600 + slide, off + base), P(2600 + slide, off + side * 3000), P(-2600 + slide, off + side * 3000)].join(" ");
  };
  const flash = ramp(t, -0.06, 0.02) * (1 - ramp(t, 0.05, 0.2));
  const L = (a: number) => [cx + d[0] * a, cy + d[1] * a];
  const [x1, y1] = L(-1400), [x2, y2] = L(-1400 + 2800 * ramp(t, -0.08, 0.04));
  return (
    <svg width={1080} height={1920} style={{ position: "absolute" }}>
      {[-1, 1].map((side) => <polygon key={side} points={half(side)} fill={C.glow2} stroke={C.acid} strokeWidth={6} />)}
      {flash > 0 && <>
        <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={C.red} strokeWidth={34 * flash} strokeLinecap="round" opacity={0.7} />
        <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#fff" strokeWidth={12 * flash} strokeLinecap="round" />
      </>}
    </svg>
  );
};

const Video: React.FC = () => {
  const t = useT();
  const scenes: any[] = G.scenes;
  return (
    <AbsoluteFill style={{ background: C.bg }}>
      <Backdrop />
      {scenes.map((s, i) => {
        const end = scenes[i + 1]?.from ?? G.duration;
        if (t < s.from || t >= end) return null;
        const S = SCENES[s.type];
        return <AbsoluteFill key={i} style={{ isolation: "isolate" }}><S s={s} end={end} /></AbsoluteFill>;
      })}
      {scenes.slice(1).map((s, i) => THEME.wipe === "blade" ? <BladeWipe key={i} at={s.from} /> : <Wipe key={i} at={s.from} />)}
      <div style={{ position: "absolute", top: 66, left: 60, right: 60, display: "flex", gap: 8 }}>
        {scenes.map((s, i) => {
          const end = scenes[i + 1]?.from ?? G.duration;
          return (
            <div key={i} style={{ flex: end - s.from, height: 10, borderRadius: 5, background: "rgba(255,255,255,.2)", overflow: "hidden" }}>
              <div style={{ width: `${ramp(t, s.from, end) * 100}%`, height: "100%", background: C.acid }} />
            </div>
          );
        })}
      </div>
      <div style={{ position: "absolute", top: 90, left: 60, right: 60, display: "flex", justifyContent: "space-between", fontFamily: BODY, fontWeight: 800, fontSize: 30, color: "rgba(245,240,255,.72)" }}>
        <span>@dota2_funs</span><span>{G.name} · {G.patch}</span>
      </div>
    </AbsoluteFill>
  );
};

registerRoot(() => (
  <Composition id="Guide" component={Video} durationInFrames={TOTAL} fps={FPS} width={1080} height={1920} />
));
