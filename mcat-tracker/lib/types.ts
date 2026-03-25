export type Phase = 1 | 2 | 3 | 4 | 4.5 | 5;

export interface DailyTask {
  id: string;
  phase: Phase;
  date: string;
  carsTarget: number;
  carsCompleted: number;
  ankiTarget: number;
  ankiCompleted: number;
  uworldTarget: number;
  uworldCompleted: number;
  studyMinutes: number;
  notes: string;
  completed: boolean;
}

export interface FullLength {
  id: string;
  date: string;
  name: string;
  cp: number;
  cars: number;
  bb: number;
  ps: number;
  total: number;
  type: "diagnostic" | "third-party" | "aamc";
}

export interface ErrorEntry {
  id: string;
  date: string;
  section: "C/P" | "CARS" | "B/B" | "P/S";
  errorType: "C" | "I" | "F" | "R";
  source: string;
  topic: string;
  notes: string;
}

export interface Milestone {
  id: string;
  name: string;
  date: string;
  phase: Phase;
  completed: boolean;
}

export interface WeeklyStudyHours {
  week: string;
  hours: number;
}

export interface DailyCompletion {
  date: string;
  rate: number;
}

export interface ResourceClick {
  id: string;
  name: string;
  url: string;
  clicks: number;
  lastAccessed: string;
}

export interface AppState {
  dailyTasks: DailyTask[];
  fullLengths: FullLength[];
  errors: ErrorEntry[];
  milestones: Milestone[];
  resourceClicks: ResourceClick[];
  targetScores: {
    cp: number;
    cars: number;
    bb: number;
    ps: number;
    total: number;
  };
  examDate: string;
  currentPhase: Phase;
}
