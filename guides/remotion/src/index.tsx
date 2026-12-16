import React from "react";
import { AbsoluteFill, Composition, registerRoot, staticFile } from "remotion";
import { loadFont } from "@remotion/fonts";
import { Backdrop, BODY, C, easeOut, FPS, G, HEAD, ramp, useT } from "./lib";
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
      {[C.violet, C.acid, "#1d0f3d"].map((col, i) => {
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
      {scenes.slice(1).map((s, i) => <Wipe key={i} at={s.from} />)}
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
