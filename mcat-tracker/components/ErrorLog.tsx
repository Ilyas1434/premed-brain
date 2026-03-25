"use client";

import React, { useState } from "react";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogDescription } from "@/components/ui/dialog";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import { AppState, ErrorEntry } from "@/lib/types";
import { errorTypeLabel, todayStr } from "@/lib/utils";
import { addError } from "@/lib/storage";

interface ErrorLogProps {
  state: AppState;
  setState: (s: AppState) => void;
}

const ERROR_COLORS: Record<string, string> = {
  C: "#ff4466",
  I: "#ffaa00",
  F: "#a855f7",
  R: "#3b82f6",
};

const SECTION_OPTIONS = ["C/P", "CARS", "B/B", "P/S"] as const;
const ERROR_TYPES = ["C", "I", "F", "R"] as const;

export default function ErrorLog({ state, setState }: ErrorLogProps) {
  const [open, setOpen] = useState(false);
  const [filterSection, setFilterSection] = useState<string>("all");
  const [filterType, setFilterType] = useState<string>("all");
  const [form, setForm] = useState({
    date: todayStr(),
    section: "C/P" as ErrorEntry["section"],
    errorType: "C" as ErrorEntry["errorType"],
    source: "",
    topic: "",
    notes: "",
  });

  const handleSubmit = () => {
    const updated = addError(state, form);
    setState(updated);
    setForm({ date: todayStr(), section: "C/P", errorType: "C", source: "", topic: "", notes: "" });
    setOpen(false);
  };

  const filtered = state.errors.filter((e) => {
    if (filterSection !== "all" && e.section !== filterSection) return false;
    if (filterType !== "all" && e.errorType !== filterType) return false;
    return true;
  });

  // Pie chart data
  const errorDist = ERROR_TYPES.map((type) => ({
    name: errorTypeLabel(type),
    value: state.errors.filter((e) => e.errorType === type).length,
    color: ERROR_COLORS[type],
  })).filter((d) => d.value > 0);

  return (
    <Card className="h-full">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle>Error Log</CardTitle>
          <div className="flex items-center gap-1">
            <span className="font-mono text-[10px] text-text-dim">{state.errors.length} total</span>
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild>
                <Button size="sm" className="h-6 text-[10px] px-2">+ Log Error</Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Log Error</DialogTitle>
                  <DialogDescription>Track a wrong answer to identify patterns.</DialogDescription>
                </DialogHeader>
                <div className="grid gap-3">
                  <div className="grid grid-cols-3 gap-2">
                    <div>
                      <Label>Date</Label>
                      <Input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
                    </div>
                    <div>
                      <Label>Section</Label>
                      <Select value={form.section} onValueChange={(v) => setForm({ ...form, section: v as ErrorEntry["section"] })}>
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          {SECTION_OPTIONS.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                        </SelectContent>
                      </Select>
                    </div>
                    <div>
                      <Label>Type</Label>
                      <Select value={form.errorType} onValueChange={(v) => setForm({ ...form, errorType: v as ErrorEntry["errorType"] })}>
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          {ERROR_TYPES.map((t) => <SelectItem key={t} value={t}>{t} - {errorTypeLabel(t)}</SelectItem>)}
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                  <div>
                    <Label>Source</Label>
                    <Input value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} placeholder="e.g. UWorld Q234" />
                  </div>
                  <div>
                    <Label>Topic</Label>
                    <Input value={form.topic} onChange={(e) => setForm({ ...form, topic: e.target.value })} placeholder="e.g. Organic Chemistry" />
                  </div>
                  <div>
                    <Label>Notes</Label>
                    <Input value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="What went wrong?" />
                  </div>
                  <Button onClick={handleSubmit}>Log Error</Button>
                </div>
              </DialogContent>
            </Dialog>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="flex gap-4">
          {/* Error list */}
          <div className="flex-1 min-w-0">
            <div className="flex gap-1 mb-2">
              <Select value={filterSection} onValueChange={setFilterSection}>
                <SelectTrigger className="h-6 text-[10px] w-20"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All</SelectItem>
                  {SECTION_OPTIONS.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                </SelectContent>
              </Select>
              <Select value={filterType} onValueChange={setFilterType}>
                <SelectTrigger className="h-6 text-[10px] w-20"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All</SelectItem>
                  {ERROR_TYPES.map((t) => <SelectItem key={t} value={t}>{errorTypeLabel(t)}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="overflow-auto max-h-[180px] space-y-1.5">
              {filtered.slice(0, 10).map((err) => (
                <div key={err.id} className="rounded border border-border/50 bg-bg-elevated/50 p-1.5">
                  <div className="flex items-center gap-1.5">
                    <span
                      className="inline-block w-4 h-4 rounded text-[9px] font-bold text-center leading-4"
                      style={{ backgroundColor: ERROR_COLORS[err.errorType] + "30", color: ERROR_COLORS[err.errorType] }}
                    >
                      {err.errorType}
                    </span>
                    <span className="font-mono text-[10px] text-accent-cyan">{err.section}</span>
                    <span className="font-mono text-[10px] text-text-primary truncate">{err.topic}</span>
                  </div>
                  <p className="font-mono text-[9px] text-text-dim mt-0.5 truncate">{err.source} - {err.notes}</p>
                </div>
              ))}
              {filtered.length === 0 && (
                <p className="font-mono text-xs text-text-dim text-center py-4">No errors matching filters</p>
              )}
            </div>
          </div>

          {/* Pie chart */}
          {errorDist.length > 0 && (
            <div className="w-[120px] flex-shrink-0">
              <ResponsiveContainer width="100%" height={120}>
                <PieChart>
                  <Pie data={errorDist} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={45} innerRadius={20}>
                    {errorDist.map((entry, index) => (
                      <Cell key={index} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: "#131823", border: "1px solid #1e2a3a", fontSize: 10, fontFamily: "monospace" }}
                    itemStyle={{ color: "#e0e6ed" }}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="space-y-0.5">
                {errorDist.map((d) => (
                  <div key={d.name} className="flex items-center gap-1">
                    <div className="w-2 h-2 rounded-full" style={{ backgroundColor: d.color }} />
                    <span className="font-mono text-[8px] text-text-dim">{d.name}: {d.value}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
