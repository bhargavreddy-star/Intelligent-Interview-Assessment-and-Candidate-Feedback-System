export interface User {
  name: string;
  email: string;
  phone: string;
  profilePic: string;
}

export interface CareerDetails {
  role: string;
  description: string;
  skills: string[];
  interviewTimeLeft: number; // Days remaining
  level?: SkillLevel;
  completedTopics?: string[];
  assessmentScored?: boolean;
}

export interface QuizQuestion {
  id: number;
  question: string;
  options: string[];
  correctAnswer: number; // Index of the correct option
}

export interface Topic {
  id: string;
  title: string;
  description: string;
  content: string;
  examples: string[];
  notes: string[];
  quiz: QuizQuestion[];
  videoUrl: string; // Simulated AI video url/id
}

export interface CourseModule {
  id: string;
  title: string;
  description: string;
  topics: Topic[];
}

export type SkillLevel = 'Beginner' | 'Intermediate' | 'Advanced';

export interface AssessmentQuestion {
  id: number;
  question: string;
  options: string[];
  correctAnswer: number;
  type: 'technical' | 'logical' | 'aptitude' | 'communication';
}

export interface InterviewQuestion {
  id: number;
  question: string;
  type: 'technical' | 'communication' | 'confidence' | 'problemSolving';
}

export interface InterviewScores {
  technical: number;
  communication: number;
  confidence: number;
  problemSolving: number;
  overall: number;
}

export interface InterviewAttempt {
  id: string;
  date: string;
  role: string;
  scores: InterviewScores;
  answers: { questionId: number; transcript: string }[];
}

export interface Badge {
  id: string;
  name: string;
  description: string;
  icon: string;
  unlocked: boolean;
}

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  type:
    | 'info'
    | 'success'
    | 'warning'
    | 'achievement'
    | 'error';
  time: string;
}
