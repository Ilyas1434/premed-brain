"use client";

import { AppState, DailyTask, FullLength, ErrorEntry, Milestone, ResourceClick } from "./types";
import { generateId } from "./utils";

const STORAGE_KEY = "mcat-tracker-data";

const defaultResources: ResourceClick[] = [
  { id: "jw", name: "Jack Westin", url: "https://www.jackwestin.com", clicks: 0, lastAccessed: "" },
  { id: "ka", name: "Khan Academy", url: "https://www.khanacademy.org/test-prep/mcat", clicks: 0, lastAccessed: "" },
  { id: "uw", name: "UWorld", url: "https://www.uworld.com", clicks: 0, lastAccessed: "" },
  { id: "anki", name: "AnkiWeb", url: "https://ankiweb.net", clicks: 0, lastAccessed: "" },
  { id: "aamc", name: "AAMC", url: "https://students-residents.aamc.org", clicks: 0, lastAccessed: "" },
];

const defaultMilestones: Milestone[] = [
  { id: "m1", name: "Diagnostic FL", date: "2026-04-05", phase: 1, completed: false },
  { id: "m2", name: "Content Review Complete", date: "2026-05-15", phase: 2, completed: false },
  { id: "m3", name: "Dedicated Prep Starts", date: "2026-06-01", phase: 3, completed: false },
  { id: "m4", name: "AAMC Material Starts", date: "2026-07-01", phase: 4, completed: false },
  { id: "m5", name: "Final Review Week", date: "2026-07-20", phase: 4.5, completed: false },
  { id: "m6", name: "MCAT Exam Day", date: "2026-07-28", phase: 5, completed: false },
];

function getDefaultState(): AppState {
  return {
    dailyTasks: generateSampleDailyTasks(),
    fullLengths: generateSampleFLs(),
    errors: generateSampleErrors(),
    milestones: defaultMilestones,
    resourceClicks: defaultResources,
    targetScores: { cp: 129, cars: 128, bb: 129, ps: 129, total: 515 },
    examDate: "2026-07-28",
    currentPhase: 1,
  };
}

function generateSampleDailyTasks(): DailyTask[] {
  const tasks: DailyTask[] = [];
  const today = new Date();
  for (let i = 6; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(d.getDate() - i);
    const dateStr = d.toISOString().split("T")[0];
    const isToday = i === 0;
    tasks.push({
      id: generateId(),
      phase: 1,
      date: dateStr,
      carsTarget: 3,
      carsCompleted: isToday ? 1 : Math.floor(Math.random() * 3) + 1,
      ankiTarget: 150,
      ankiCompleted: isToday ? 45 : Math.floor(Math.random() * 100) + 50,
      uworldTarget: 40,
      uworldCompleted: isToday ? 12 : Math.floor(Math.random() * 30) + 10,
      studyMinutes: isToday ? 95 : Math.floor(Math.random() * 240) + 120,
      notes: isToday ? "" : "",
      completed: !isToday && Math.random() > 0.3,
    });
  }
  return tasks;
}

function generateSampleFLs(): FullLength[] {
  return [
    { id: generateId(), date: "2026-03-01", name: "Blueprint FL1", cp: 124, cars: 123, bb: 125, ps: 124, total: 496, type: "third-party" },
    { id: generateId(), date: "2026-03-10", name: "Blueprint FL2", cp: 125, cars: 124, bb: 126, ps: 126, total: 501, type: "third-party" },
    { id: generateId(), date: "2026-03-18", name: "Blueprint FL3", cp: 127, cars: 125, bb: 127, ps: 127, total: 506, type: "third-party" },
  ];
}

function generateSampleErrors(): ErrorEntry[] {
  return [
    { id: generateId(), date: "2026-03-22", section: "C/P", errorType: "C", source: "UWorld Q234", topic: "Organic Chemistry - Stereoisomers", notes: "Mixed up R/S configuration rules" },
    { id: generateId(), date: "2026-03-22", section: "CARS", errorType: "I", source: "JW Passage 12", topic: "Main Idea", notes: "Chose too narrow of an answer" },
    { id: generateId(), date: "2026-03-21", section: "B/B", errorType: "R", source: "UWorld Q189", topic: "Amino Acid Properties", notes: "Didn't connect pKa to charge state" },
    { id: generateId(), date: "2026-03-21", section: "P/S", errorType: "C", source: "UWorld Q412", topic: "Social Stratification", notes: "Confused Weber and Marx theories" },
    { id: generateId(), date: "2026-03-20", section: "C/P", errorType: "F", source: "Blueprint FL3 Q15", topic: "Kinematics", notes: "Misread the units in the passage" },
    { id: generateId(), date: "2026-03-20", section: "B/B", errorType: "C", source: "UWorld Q301", topic: "Enzyme Kinetics", notes: "Forgot competitive vs uncompetitive inhibitor graphs" },
    { id: generateId(), date: "2026-03-19", section: "CARS", errorType: "R", source: "JW Passage 8", topic: "Author Tone", notes: "Missed sarcastic undertone" },
    { id: generateId(), date: "2026-03-19", section: "P/S", errorType: "I", source: "UWorld Q455", topic: "Cognitive Biases", notes: "Anchoring vs framing effect" },
  ];
}

export function loadState(): AppState {
  if (typeof window === "undefined") return getDefaultState();
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      return JSON.parse(raw) as AppState;
    }
  } catch {
    // ignore
  }
  const defaultState = getDefaultState();
  saveState(defaultState);
  return defaultState;
}

export function saveState(state: AppState): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // ignore
  }
}

export function addDailyTask(state: AppState, task: Omit<DailyTask, "id">): AppState {
  const newState = { ...state, dailyTasks: [...state.dailyTasks, { ...task, id: generateId() }] };
  saveState(newState);
  return newState;
}

export function updateDailyTask(state: AppState, id: string, updates: Partial<DailyTask>): AppState {
  const newState = {
    ...state,
    dailyTasks: state.dailyTasks.map((t) => (t.id === id ? { ...t, ...updates } : t)),
  };
  saveState(newState);
  return newState;
}

export function addFullLength(state: AppState, fl: Omit<FullLength, "id">): AppState {
  const newState = { ...state, fullLengths: [...state.fullLengths, { ...fl, id: generateId() }] };
  saveState(newState);
  return newState;
}

export function addError(state: AppState, error: Omit<ErrorEntry, "id">): AppState {
  const newState = { ...state, errors: [...state.errors, { ...error, id: generateId() }] };
  saveState(newState);
  return newState;
}

export function addMilestone(state: AppState, milestone: Omit<Milestone, "id">): AppState {
  const newState = { ...state, milestones: [...state.milestones, { ...milestone, id: generateId() }] };
  saveState(newState);
  return newState;
}

export function toggleMilestone(state: AppState, id: string): AppState {
  const newState = {
    ...state,
    milestones: state.milestones.map((m) => (m.id === id ? { ...m, completed: !m.completed } : m)),
  };
  saveState(newState);
  return newState;
}

export function trackResourceClick(state: AppState, resourceId: string): AppState {
  const newState = {
    ...state,
    resourceClicks: state.resourceClicks.map((r) =>
      r.id === resourceId ? { ...r, clicks: r.clicks + 1, lastAccessed: new Date().toISOString() } : r
    ),
  };
  saveState(newState);
  return newState;
}

export function resetState(): AppState {
  const defaultState = getDefaultState();
  saveState(defaultState);
  return defaultState;
}
