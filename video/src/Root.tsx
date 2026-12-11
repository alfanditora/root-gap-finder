import React from "react";
import { Composition } from "remotion";
import { RootGapDemo, TOTAL } from "./Video";

export const RemotionRoot: React.FC = () => (
  <Composition id="RootGapDemo" component={RootGapDemo} durationInFrames={TOTAL} fps={30} width={1920} height={1080} />
);
