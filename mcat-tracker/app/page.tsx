"use client";

import React, { useState, useEffect } from "react";
import StatsBar from "@/components/StatsBar";
import TodayPanel from "@/components/TodayPanel";
import ProgressCharts from "@/components/ProgressCharts";
import FLTracker from "@/components/FLTracker";
import ErrorLog from "@/components/ErrorLog";
import ResourcesPanel from "@/components/ResourcesPanel";
import MilestonesPanel from "@/components/MilestonesPanel";
import { AppState } from "@/lib/types";
import { loadState } from "@/lib/storage";

export default function Home() {
  const [state, setState] = useState<AppState | null>(null);

  useEffect(() => {
    setState(loadState());
  }, []);

  if (!state) {
    return (
      <div className="flex h-screen items-center justify-center bg-bg-primary">
        <div className="flex flex-col items-center gap-3">
          <div className="h-3 w-3 rounded-full bg-accent-cyan animate-pulse" />
          <span className="font-mono text-xs text-text-dim uppercase tracking-widest">
            Loading MCAT Command Center...
          </span>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-screen bg-bg-primary overflow-hidden">
      <StatsBar state={state} />

      <div className="flex-1 overflow-auto p-3">
        <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-3 h-full" style={{ gridAutoRows: "minmax(0, 1fr)" }}>
          {/* Row 1 */}
          <div className="panel-glow">
            <TodayPanel state={state} setState={setState} />
          </div>
          <div className="panel-glow xl:col-span-2">
            <ProgressCharts state={state} />
          </div>

          {/* Row 2 */}
          <div className="panel-glow xl:col-span-1">
            <FLTracker state={state} setState={setState} />
          </div>
          <div className="panel-glow xl:col-span-2">
            <ErrorLog state={state} setState={setState} />
          </div>

          {/* Row 3 */}
          <div className="panel-glow">
            <ResourcesPanel state={state} setState={setState} />
          </div>
          <div className="panel-glow xl:col-span-2">
            <MilestonesPanel state={state} setState={setState} />
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="border-t border-border bg-bg-panel px-4 py-1.5 flex items-center justify-between">
        <span className="font-mono text-[9px] text-text-dim">
          MCAT Command Center v1.0 | Data stored locally
        </span>
        <div className="flex items-center gap-3">
          <button
            onClick={() => {
              if (window.confirm("Reset all data? This cannot be undone.")) {
                const { resetState } = require("@/lib/storage");
                setState(resetState());
              }
            }}
            className="font-mono text-[9px] text-text-dim hover:text-error transition-colors"
          >
            Reset Data
          </button>
          <span className="font-mono text-[9px] text-text-dim">
            {new Date().toLocaleTimeString()}
          </span>
        </div>
      </div>
    </div>
  );
}
