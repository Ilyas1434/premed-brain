"use client";

import React from "react";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { AppState } from "@/lib/types";
import { trackResourceClick } from "@/lib/storage";

interface ResourcesPanelProps {
  state: AppState;
  setState: (s: AppState) => void;
}

const resourceIcons: Record<string, string> = {
  jw: "JW",
  ka: "KA",
  uw: "UW",
  anki: "AK",
  aamc: "AA",
};

const resourceColors: Record<string, string> = {
  jw: "#00d4ff",
  ka: "#00ff88",
  uw: "#ffaa00",
  anki: "#a855f7",
  aamc: "#ff4466",
};

export default function ResourcesPanel({ state, setState }: ResourcesPanelProps) {
  const handleClick = (resourceId: string, url: string) => {
    const updated = trackResourceClick(state, resourceId);
    setState(updated);
    window.open(url, "_blank");
  };

  const totalClicks = state.resourceClicks.reduce((sum, r) => sum + r.clicks, 0);

  return (
    <Card className="h-full">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle>Resources</CardTitle>
          <span className="font-mono text-[10px] text-text-dim">{totalClicks} clicks</span>
        </div>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 gap-1.5">
          {state.resourceClicks.map((resource) => (
            <button
              key={resource.id}
              onClick={() => handleClick(resource.id, resource.url)}
              className="flex items-center gap-3 rounded border border-border/50 bg-bg-elevated/30 px-3 py-2 text-left transition-all hover:bg-bg-hover hover:border-border-bright group"
            >
              <div
                className="w-8 h-8 rounded flex items-center justify-center font-mono text-xs font-bold"
                style={{ backgroundColor: resourceColors[resource.id] + "20", color: resourceColors[resource.id] }}
              >
                {resourceIcons[resource.id]}
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-mono text-xs text-text-primary group-hover:text-accent-cyan transition-colors">
                  {resource.name}
                </p>
                <p className="font-mono text-[9px] text-text-dim truncate">{resource.url}</p>
              </div>
              <div className="text-right">
                <p className="font-mono text-xs text-text-muted">{resource.clicks}</p>
                <p className="font-mono text-[8px] text-text-dim">clicks</p>
              </div>
            </button>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
