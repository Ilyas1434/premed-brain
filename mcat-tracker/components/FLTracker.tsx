"use client";

import React, { useState } from "react";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogDescription } from "@/components/ui/dialog";
import { AppState, FullLength } from "@/lib/types";
import { formatDate, todayStr } from "@/lib/utils";
import { addFullLength } from "@/lib/storage";

interface FLTrackerProps {
  state: AppState;
  setState: (s: AppState) => void;
}

export default function FLTracker({ state, setState }: FLTrackerProps) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({
    date: todayStr(),
    name: "",
    cp: "",
    cars: "",
    bb: "",
    ps: "",
    type: "third-party" as FullLength["type"],
  });

  const handleSubmit = () => {
    const cp = parseInt(form.cp) || 0;
    const cars = parseInt(form.cars) || 0;
    const bb = parseInt(form.bb) || 0;
    const ps = parseInt(form.ps) || 0;
    const newFL: Omit<FullLength, "id"> = {
      date: form.date,
      name: form.name,
      cp,
      cars,
      bb,
      ps,
      total: cp + cars + bb + ps,
      type: form.type,
    };
    const updated = addFullLength(state, newFL);
    setState(updated);
    setForm({ date: todayStr(), name: "", cp: "", cars: "", bb: "", ps: "", type: "third-party" });
    setOpen(false);
  };

  const scoreColor = (score: number, target: number) =>
    score >= target ? "text-success" : score >= target - 2 ? "text-warning" : "text-error";

  return (
    <Card className="h-full">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle>Full-Length Tracker</CardTitle>
          <div className="flex items-center gap-2">
            <span className="font-mono text-[10px] text-text-dim">
              Target: {state.targetScores.total}
            </span>
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild>
                <Button size="sm" className="h-6 text-[10px] px-2">+ Add FL</Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Add Full-Length Score</DialogTitle>
                  <DialogDescription>Enter your FL exam scores below.</DialogDescription>
                </DialogHeader>
                <div className="grid gap-3">
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <Label>Date</Label>
                      <Input type="date" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
                    </div>
                    <div>
                      <Label>Type</Label>
                      <Select value={form.type} onValueChange={(v) => setForm({ ...form, type: v as FullLength["type"] })}>
                        <SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent>
                          <SelectItem value="diagnostic">Diagnostic</SelectItem>
                          <SelectItem value="third-party">Third-Party</SelectItem>
                          <SelectItem value="aamc">AAMC</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                  <div>
                    <Label>FL Name</Label>
                    <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Blueprint FL4" />
                  </div>
                  <div className="grid grid-cols-4 gap-2">
                    <div>
                      <Label>C/P</Label>
                      <Input type="number" value={form.cp} onChange={(e) => setForm({ ...form, cp: e.target.value })} placeholder="128" />
                    </div>
                    <div>
                      <Label>CARS</Label>
                      <Input type="number" value={form.cars} onChange={(e) => setForm({ ...form, cars: e.target.value })} placeholder="127" />
                    </div>
                    <div>
                      <Label>B/B</Label>
                      <Input type="number" value={form.bb} onChange={(e) => setForm({ ...form, bb: e.target.value })} placeholder="129" />
                    </div>
                    <div>
                      <Label>P/S</Label>
                      <Input type="number" value={form.ps} onChange={(e) => setForm({ ...form, ps: e.target.value })} placeholder="128" />
                    </div>
                  </div>
                  <Button onClick={handleSubmit}>Save Score</Button>
                </div>
              </DialogContent>
            </Dialog>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="overflow-auto max-h-[220px]">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border">
                <th className="font-mono text-[10px] text-text-dim text-left py-1 pr-2">Date</th>
                <th className="font-mono text-[10px] text-text-dim text-left py-1 pr-2">Name</th>
                <th className="font-mono text-[10px] text-text-dim text-center py-1 px-1">C/P</th>
                <th className="font-mono text-[10px] text-text-dim text-center py-1 px-1">CARS</th>
                <th className="font-mono text-[10px] text-text-dim text-center py-1 px-1">B/B</th>
                <th className="font-mono text-[10px] text-text-dim text-center py-1 px-1">P/S</th>
                <th className="font-mono text-[10px] text-text-dim text-center py-1 pl-1">Total</th>
              </tr>
            </thead>
            <tbody>
              {state.fullLengths.map((fl) => (
                <tr key={fl.id} className="border-b border-border/50 hover:bg-bg-hover/30">
                  <td className="font-mono text-[10px] text-text-muted py-1.5 pr-2">{formatDate(fl.date)}</td>
                  <td className="font-mono text-xs text-text-primary py-1.5 pr-2">
                    {fl.name}
                    <span className="ml-1 text-[9px] text-text-dim">({fl.type})</span>
                  </td>
                  <td className={`font-mono text-xs text-center py-1.5 px-1 ${scoreColor(fl.cp, state.targetScores.cp)}`}>{fl.cp}</td>
                  <td className={`font-mono text-xs text-center py-1.5 px-1 ${scoreColor(fl.cars, state.targetScores.cars)}`}>{fl.cars}</td>
                  <td className={`font-mono text-xs text-center py-1.5 px-1 ${scoreColor(fl.bb, state.targetScores.bb)}`}>{fl.bb}</td>
                  <td className={`font-mono text-xs text-center py-1.5 px-1 ${scoreColor(fl.ps, state.targetScores.ps)}`}>{fl.ps}</td>
                  <td className={`font-mono text-xs font-bold text-center py-1.5 pl-1 ${scoreColor(fl.total, state.targetScores.total)}`}>{fl.total}</td>
                </tr>
              ))}
              {state.fullLengths.length === 0 && (
                <tr>
                  <td colSpan={7} className="font-mono text-xs text-text-dim text-center py-4">
                    No FLs recorded yet
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        {state.fullLengths.length > 0 && (
          <div className="mt-2 pt-2 border-t border-border flex justify-between">
            <span className="font-mono text-[10px] text-text-dim">
              Latest: {state.fullLengths[state.fullLengths.length - 1].total}
            </span>
            <span className="font-mono text-[10px] text-text-dim">
              Trend: {state.fullLengths.length >= 2
                ? (state.fullLengths[state.fullLengths.length - 1].total - state.fullLengths[state.fullLengths.length - 2].total > 0 ? "+" : "")
                  + (state.fullLengths[state.fullLengths.length - 1].total - state.fullLengths[state.fullLengths.length - 2].total)
                : "N/A"}
            </span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
