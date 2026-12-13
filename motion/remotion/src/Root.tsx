import React from "react";
import { Composition } from "remotion";
import { StatCard, StatCardProps, defaultCard } from "./StatCard";

// 1080x1920 세로 숏폼. 길이(초)는 렌더 때 넘기는 props.duration 으로 정한다.
export const RemotionRoot: React.FC = () => (
  <Composition
    id="StatCard"
    component={StatCard}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={150}
    defaultProps={defaultCard}
    calculateMetadata={({ props }: { props: StatCardProps }) => ({
      durationInFrames: Math.max(1, Math.round((props.duration || 5) * 30)),
    })}
  />
);
