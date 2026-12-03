import { useMutation, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { interviewApi } from '../api/endpoints';
import { ErrorState, LoadingState } from '../components/Shared';
import type { Difficulty, InterviewType } from '../types/api';

export function InterviewsPage() {
  const navigate = useNavigate();
  const [interviewType, setInterviewType] = useState<InterviewType>('MIXED');
  const [difficulty, setDifficulty] = useState<Difficulty>('MEDIUM');
  const [topic, setTopic] = useState('');
  const [startError, setStartError] = useState<string | null>(null);

  const listQ = useQuery({ queryKey: ['interviews'], queryFn: interviewApi.list });

  const startMut = useMutation({
    mutationFn: () =>
      interviewApi.start({
        interview_type: interviewType,
        difficulty,
        topic: topic.trim() || undefined,
      }),
    onSuccess: (session) => navigate(`/interviews/${session.id}/run`),
    onError: (err: unknown) => {
      const msg =
        (err as { response?: { data?: { error?: { message?: string } } } })?.response?.data?.error
          ?.message || 'Unable to start interview';
      setStartError(msg);
    },
  });

  return (
    <div className="space-y-6">
      <div className="rounded-xl border bg-white p-6">
        <h1 className="text-xl font-bold">Start Mock Interview</h1>
        {startError && (
          <div className="mt-3">
            <ErrorState message={startError} />
          </div>
        )}
        <div className="mt-4 flex flex-wrap gap-3">
          <select
            value={interviewType}
            onChange={(e) => setInterviewType(e.target.value as InterviewType)}
            className="rounded-md border px-3 py-2 text-sm"
          >
            <option value="MIXED">Mixed</option>
            <option value="TECHNICAL">Technical</option>
            <option value="BEHAVIORAL">Behavioral</option>
            <option value="HR">HR</option>
            <option value="RESUME_BASED">Resume-based</option>
          </select>
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value as Difficulty)}
            className="rounded-md border px-3 py-2 text-sm"
          >
            <option value="EASY">Easy</option>
            <option value="MEDIUM">Medium</option>
            <option value="HARD">Hard</option>
          </select>
          <input
            placeholder="Optional focus topic"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            className="rounded-md border px-3 py-2 text-sm"
          />
          <button
            type="button"
            disabled={startMut.isPending}
            onClick={() => {
              setStartError(null);
              startMut.mutate();
            }}
            className="rounded-md bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {startMut.isPending ? 'Starting...' : 'Start Session'}
          </button>
        </div>
      </div>

      <div className="rounded-xl border bg-white p-6">
        <h2 className="text-lg font-semibold">Past & Active Sessions</h2>
        {listQ.isLoading && <LoadingState />}
        <div className="mt-4 space-y-3">
          {(listQ.data?.items ?? []).map((s) => (
            <div
              key={s.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-4"
            >
              <div>
                <p className="font-medium">
                  {s.interview_type} · {s.difficulty}
                </p>
                <p className="text-xs text-slate-500">
                  Status: {s.status} · Score:{' '}
                  {s.overall_score !== null ? `${s.overall_score}/10` : 'N/A'}
                </p>
              </div>
              <div className="flex gap-2">
                {s.status === 'IN_PROGRESS' ? (
                  <Link
                    to={`/interviews/${s.id}/run`}
                    className="rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white"
                  >
                    Resume
                  </Link>
                ) : (
                  <Link
                    to={`/interviews/${s.id}/result`}
                    className="rounded-md border px-3 py-1.5 text-xs font-medium"
                  >
                    View Result
                  </Link>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
