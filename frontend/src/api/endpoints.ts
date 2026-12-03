import { apiClient } from './client';
import type {
  AdminStats,
  Category,
  DashboardRecommendation,
  DashboardSummary,
  DashboardTopic,
  DashboardTrendPoint,
  Difficulty,
  ExperienceLevel,
  InterviewResult,
  InterviewSession,
  InterviewType,
  NextQuestionResponse,
  Profile,
  Question,
  Resume,
  RoleTrack,
  User,
} from '../types/api';

export const authApi = {
  register: (body: { email: string; password: string; name: string }) =>
    apiClient.post<User>('/auth/register', body).then((r) => r.data),
  login: (body: { email: string; password: string }) =>
    apiClient.post<{ access_token: string }>('/auth/login', body).then((r) => r.data),
  logout: () => apiClient.post('/auth/logout').then((r) => r.data),
  me: () => apiClient.get<User>('/auth/me').then((r) => r.data),
};

export const profileApi = {
  get: () => apiClient.get<Profile>('/profile').then((r) => r.data),
  update: (body: {
    name: string;
    target_role: string;
    experience_level: ExperienceLevel;
    skills: string[];
    interests: string[];
    preferred_interview_types: InterviewType[];
  }) => apiClient.put<Profile>('/profile', body).then((r) => r.data),
  deleteAccount: () => apiClient.delete('/account'),
};

export const resumeApi = {
  get: () => apiClient.get<Resume>('/resume').then((r) => r.data),
  upload: (file: File, aiUseConsent: boolean) => {
    const form = new FormData();
    form.append('file', file);
    form.append('ai_use_consent', String(aiUseConsent));
    return apiClient
      .post<Resume>('/resume', form)
      .then((r) => r.data);
  },
  updateConsent: (ai_use_consent: boolean) =>
    apiClient.patch<Resume>('/resume/consent', { ai_use_consent }).then((r) => r.data),
  remove: () => apiClient.delete('/resume'),
};

export const questionApi = {
  list: (params: {
    role_track?: RoleTrack;
    difficulty?: Difficulty;
    interview_type?: InterviewType;
    topic?: string;
    page?: number;
  }) =>
    apiClient
      .get<{ items: Question[]; total: number }>('/questions', { params })
      .then((r) => r.data),
  categories: () => apiClient.get<Category[]>('/questions/categories').then((r) => r.data),
  report: (id: string, reason: string) =>
    apiClient.post(`/questions/${id}/report`, { reason }).then((r) => r.data),
};

export const interviewApi = {
  start: (body: { interview_type: InterviewType; difficulty: Difficulty; topic?: string }) =>
    apiClient.post<InterviewSession>('/interviews', body).then((r) => r.data),
  list: () =>
    apiClient.get<{ items: InterviewSession[]; total: number }>('/interviews').then((r) => r.data),
  nextQuestion: (id: string) =>
    apiClient.get<NextQuestionResponse>(`/interviews/${id}/next-question`).then((r) => r.data),
  submitAnswer: (id: string, body: { session_question_id: string; text: string }) =>
    apiClient.post(`/interviews/${id}/answers`, body).then((r) => r.data),
  end: (id: string) => apiClient.post<InterviewSession>(`/interviews/${id}/end`).then((r) => r.data),
  result: (id: string) => apiClient.get<InterviewResult>(`/interviews/${id}/result`).then((r) => r.data),
};

export const speechApi = {
  transcribe: (blob: Blob) => {
    const form = new FormData();
    form.append('file', blob, 'answer.webm');
    return apiClient
      .post<{ text: string }>('/speech/transcribe', form)
      .then((r) => r.data);
  },
};

export const dashboardApi = {
  summary: () => apiClient.get<DashboardSummary>('/dashboard/summary').then((r) => r.data),
  topics: () => apiClient.get<DashboardTopic[]>('/dashboard/topics').then((r) => r.data),
  trend: () => apiClient.get<DashboardTrendPoint[]>('/dashboard/trend').then((r) => r.data),
  recommendations: () =>
    apiClient.get<DashboardRecommendation[]>('/dashboard/recommendations').then((r) => r.data),
};

export const adminApi = {
  stats: () => apiClient.get<AdminStats>('/admin/stats').then((r) => r.data),
  users: () => apiClient.get<{ items: User[]; total: number }>('/admin/users').then((r) => r.data),
  setUserActive: (id: string, is_active: boolean) =>
    apiClient.patch<User>(`/admin/users/${id}`, { is_active }).then((r) => r.data),
  categories: () => apiClient.get<Category[]>('/admin/categories').then((r) => r.data),
  createCategory: (body: { name: string; role_track: RoleTrack }) =>
    apiClient.post<Category>('/admin/categories', body).then((r) => r.data),
  questions: () =>
    apiClient.get<{ items: Question[]; total: number }>('/admin/questions').then((r) => r.data),
  createQuestion: (body: {
    category_id: string;
    topic: string;
    difficulty: Difficulty;
    interview_type: InterviewType;
    text: string;
  }) => apiClient.post<Question>('/admin/questions', body).then((r) => r.data),
  reports: () =>
    apiClient
      .get<{
        items: { id: string; question_id: string; reason: string; status: string }[];
        total: number;
      }>('/admin/reports')
      .then((r) => r.data),
  resolveReport: (id: string, status: 'RESOLVED' | 'DISMISSED', deactivate_question: boolean) =>
    apiClient.patch(`/admin/reports/${id}`, { status, deactivate_question }).then((r) => r.data),
};
