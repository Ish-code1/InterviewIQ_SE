export type Role = 'CANDIDATE' | 'ADMIN';
export type ExperienceLevel = 'FRESHER' | 'JUNIOR' | 'MID' | 'SENIOR';
export type InterviewType = 'TECHNICAL' | 'HR' | 'BEHAVIORAL' | 'RESUME_BASED' | 'MIXED';
export type Difficulty = 'EASY' | 'MEDIUM' | 'HARD';
export type RoleTrack = 'DEVELOPER' | 'ANALYST' | 'TESTER';
export type ResumeStatus = 'UPLOADED' | 'PROCESSING' | 'ANALYZED' | 'FAILED';
export type SessionStatus = 'IN_PROGRESS' | 'COMPLETED' | 'INCOMPLETE' | 'EXPIRED';
export type EvaluationStatus = 'PENDING' | 'COMPLETED';

export interface User {
  id: string;
  email: string;
  role: Role;
  is_active: boolean;
  is_email_verified: boolean;
  created_at: string;
}

export interface Profile {
  id: string;
  user_id: string;
  name: string;
  target_role: string;
  experience_level: ExperienceLevel;
  skills: string[];
  interests: string[];
  preferred_interview_types: InterviewType[];
  updated_at: string;
}

export interface Resume {
  id: string;
  user_id: string;
  status: ResumeStatus;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  analysis: Record<string, unknown>;
  advisory_feedback: {
    strengths?: string[];
    gaps?: string[];
    recommendations?: string[];
    is_advisory?: boolean;
  } | null;
  ai_use_consent: boolean;
  created_at: string;
  updated_at: string;
}

export interface Question {
  id: string;
  category_id: string;
  topic: string;
  difficulty: Difficulty;
  interview_type: InterviewType;
  text: string;
  answer_guidance: string | null;
  is_active: boolean;
  is_flagged: boolean;
}

export interface Category {
  id: string;
  name: string;
  role_track: RoleTrack;
  is_active: boolean;
}

export interface InterviewSession {
  id: string;
  interview_type: InterviewType;
  difficulty: Difficulty;
  status: SessionStatus;
  overall_score: number | null;
  has_pending_evaluations: boolean;
  last_activity_at: string;
  completed_at: string | null;
  created_at: string;
}

export interface NextQuestionResponse {
  session_id: string;
  status: SessionStatus;
  total_questions: number;
  answered_count: number;
  question: {
    id: string;
    position: number;
    question_text: string;
    topic: string;
    origin: 'BANK' | 'AI';
  } | null;
}

export interface InterviewResult {
  session: InterviewSession;
  is_partial: boolean;
  is_advisory: boolean;
  items: {
    position: number;
    question_text: string;
    topic: string;
    answer_text: string | null;
    evaluation_status: EvaluationStatus | null;
    score: number | null;
    rationale: string | null;
    criteria_scores: Record<string, number>;
    is_advisory: boolean;
  }[];
  topic_breakdown: { topic: string; average_score: number; question_count: number }[];
  strong_topics: string[];
  weak_topics: string[];
  recommendations: { topic: string; text: string; priority: number }[];
}

export interface DashboardSummary {
  has_data: boolean;
  total_sessions: number;
  completed_sessions: number;
  average_score: number | null;
}

export interface DashboardTopic {
  topic: string;
  average_score: number;
  question_count: number;
}

export interface DashboardTrendPoint {
  session_id: string;
  interview_type: InterviewType;
  score: number;
  created_at: string;
}

export interface DashboardRecommendation {
  session_id: string;
  topic: string;
  text: string;
  priority: number;
}

export interface AdminStats {
  total_users: number;
  total_questions: number;
  total_sessions: number;
  open_reports: number;
  total_ai_calls: number;
}
