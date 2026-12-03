import { useMutation, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { questionApi } from '../api/endpoints';
import { ErrorState, LoadingState } from '../components/Shared';
import type { Difficulty, InterviewType, RoleTrack } from '../types/api';

export function QuestionBankPage() {
  const [track, setTrack] = useState<RoleTrack | ''>('');
  const [difficulty, setDifficulty] = useState<Difficulty | ''>('');
  const [interviewType, setInterviewType] = useState<InterviewType | ''>('');
  const [reportMsg, setReportMsg] = useState<string | null>(null);

  const qQuery = useQuery({
    queryKey: ['questions', track, difficulty, interviewType],
    queryFn: () =>
      questionApi.list({
        role_track: track || undefined,
        difficulty: difficulty || undefined,
        interview_type: interviewType || undefined,
      }),
  });

  const reportMut = useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) => questionApi.report(id, reason),
    onSuccess: () => setReportMsg('Question reported for admin review.'),
  });

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Question Bank</h1>
      <div className="flex flex-wrap gap-3 rounded-lg border bg-white p-4">
        <select
          value={track}
          onChange={(e) => setTrack(e.target.value as RoleTrack | '')}
          className="rounded-md border px-3 py-1.5 text-sm"
        >
          <option value="">All Tracks</option>
          <option value="DEVELOPER">Developer</option>
          <option value="ANALYST">Analyst</option>
          <option value="TESTER">Tester</option>
        </select>
        <select
          value={difficulty}
          onChange={(e) => setDifficulty(e.target.value as Difficulty | '')}
          className="rounded-md border px-3 py-1.5 text-sm"
        >
          <option value="">All Difficulties</option>
          <option value="EASY">Easy</option>
          <option value="MEDIUM">Medium</option>
          <option value="HARD">Hard</option>
        </select>
        <select
          value={interviewType}
          onChange={(e) => setInterviewType(e.target.value as InterviewType | '')}
          className="rounded-md border px-3 py-1.5 text-sm"
        >
          <option value="">All Types</option>
          <option value="TECHNICAL">Technical</option>
          <option value="BEHAVIORAL">Behavioral</option>
          <option value="HR">HR</option>
          <option value="RESUME_BASED">Resume-based</option>
        </select>
      </div>

      {reportMsg && <p className="text-sm text-emerald-700">{reportMsg}</p>}
      {qQuery.isLoading && <LoadingState label="Loading questions..." />}
      {qQuery.isError && <ErrorState message="Failed to load questions." />}

      <div className="space-y-3">
        {(qQuery.data?.items ?? []).map((q) => (
          <div key={q.id} className="rounded-lg border bg-white p-4">
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>
                {q.topic} · {q.difficulty} · {q.interview_type}
              </span>
              <button
                type="button"
                onClick={() => reportMut.mutate({ id: q.id, reason: 'Flagged by candidate' })}
                className="text-rose-600 hover:underline"
              >
                Report
              </button>
            </div>
            <p className="mt-2 font-medium">{q.text}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
