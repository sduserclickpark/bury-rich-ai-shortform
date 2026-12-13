import React from "react";
import { AbsoluteFill, Easing, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

export type Bar = { label: string; value: number };
export type StatCardProps = {
  title: string;
  value: number | null; // null 이면 큰 숫자를 표시하지 않는다(확인 불가 값을 지어내지 않음)
  prefix?: string;
  suffix?: string;
  decimals?: number;
  bars?: Bar[];
  note?: string;
  duration?: number;
};

export const defaultCard: StatCardProps = {
  title: "예시 제목",
  value: 1234,
  suffix: "명",
  bars: [
    { label: "A", value: 30 },
    { label: "B", value: 70 },
  ],
  note: "예시 데이터",
  duration: 5,
};

const fmt = (v: number, p: StatCardProps) => {
  const d = p.decimals ?? 0;
  return (
    (p.prefix ?? "") +
    v.toLocaleString("ko-KR", { minimumFractionDigits: d, maximumFractionDigits: d }) +
    (p.suffix ?? "")
  );
};

const FONT = new FontFace("StudioFont", `url(${staticFile("font.ttf")})`);
if (typeof document !== "undefined") {
  FONT.load().then((f) => document.fonts.add(f)).catch(() => undefined);
}

export const StatCard: React.FC<StatCardProps> = (p) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const ease = Easing.out(Easing.cubic);
  const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

  const titleIn = interpolate(t, [0, 0.5], [0, 1], { ...clamp, easing: ease });
  const count = interpolate(t, [0.3, 1.9], [0, p.value ?? 0], { ...clamp, easing: Easing.out(Easing.quad) });
  const noteIn = interpolate(t, [1.4, 1.9], [0, 1], clamp);
  const bars = p.bars ?? [];
  const maxV = Math.max(1, ...bars.map((b) => b.value || 0));

  return (
    <AbsoluteFill
      style={{
        background: "#0f0f12",
        color: "#fff",
        fontFamily: "StudioFont, NanumSquareRound, NanumGothic, sans-serif",
        padding: "0 96px",
        justifyContent: "center",
        gap: 56,
      }}
    >
      <h1 style={{ fontSize: 76, fontWeight: 800, lineHeight: 1.25, wordBreak: "keep-all", margin: 0,
                   opacity: titleIn, transform: `translateY(${(1 - titleIn) * 40}px)` }}>
        {p.title}
      </h1>
      {p.value !== null && p.value !== undefined ? (
        <div style={{ fontSize: 220, fontWeight: 800, color: "#c9a24b", lineHeight: 1 }}>{fmt(count, p)}</div>
      ) : null}
      <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
        {bars.map((b, i) => {
          const grow = interpolate(t, [0.8 + i * 0.25, 1.8 + i * 0.25], [0, 1], { ...clamp, easing: ease });
          return (
            <div key={i} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div style={{ fontSize: 44, display: "flex", justifyContent: "space-between" }}>
                <span>{b.label}</span>
                <span>{fmt(b.value, p)}</span>
              </div>
              <div style={{ height: 44, background: "#26262d", borderRadius: 22, overflow: "hidden" }}>
                <div style={{ height: "100%", width: `${((b.value || 0) / maxV) * 100 * grow}%`,
                              background: "#c9a24b", borderRadius: 22 }} />
              </div>
            </div>
          );
        })}
      </div>
      <p style={{ fontSize: 34, color: "#9a9aa5", opacity: noteIn, margin: 0, wordBreak: "keep-all" }}>{p.note}</p>
    </AbsoluteFill>
  );
};
