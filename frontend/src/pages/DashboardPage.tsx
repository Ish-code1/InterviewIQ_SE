import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { dashboardApi } from '../api/endpoints';
import { AdvisoryBadge, ErrorState, LoadingState } from '../components/Shared';

export function DashboardPage() {
  const summaryQ = useQuery({ queryKey: ['dash-summary'], queryFn: dashboardApi.summary });
  const topicsQ = useQuery({ queryKey: ['dash-topics'], queryFn: dashboardApi.topics });
  const trendQ = useQuery({ queryKey: ['dash-trend'], queryFn: dashboardApi.trend });
  const recsQ = useQuery({ queryKey: ['dash-recs'], queryFn: dashboardApi.recommendations });

  if (summaryQ.isLoading) return <LoadingState label="Loading dashboard..." />;
  if (summaryQ.isError) return <ErrorState message="Failed to load dashboard." />;

  const summary = summaryQ.data;
  if (!summary?.has_data) {
    return (
      <div className="rounded-xl border bg-white p-10 text-center">
        <h2 className="text-xl font-semibold">Welcome to InterviewIQ</h2>
        <p className="mt-2 text-sm text-slate-600">
          Complete your profile and start your first mock interview to unlock analytics.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link
            to="/profile"
            className="rounded-md border px-4 py-2 text-sm font-medium hover:bg-slate-50"
          >
            Setup Profile
          </Link>
          <Link
            to="/interviews"
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Start First Interview
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Performance Dashboard</h1>
        <AdvisoryBadge />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border bg-white p-4">
          <p className="text-xs text-slate-500">Total Sessions</p>
          <p className="mt-1 text-2xl font-bold">{summary.total_sessions}</p>
        </div>
        <div className="rounded-lg border bg-white p-4">
          <p className="text-xs text-slate-500">Completed</p>
          <p className="mt-1 text-2xl font-bold">{summary.completed_sessions}</p>
        </div>
        <div className="rounded-lg border bg-white p-4">
          <p className="text-xs text-slate-500">Average Score</p>
          <p className="mt-1 text-2xl font-bold">
            {summary.average_score !== null ? `${summary.average_score}/10` : 'Pending'}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-lg border bg-white p-4">
          <h2 className="mb-4 text-sm font-semibold">Score Trend</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendQ.data ?? []}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="interview_type" />
                <YAxis domain={[0, 10]} />
                <Tooltip />
                <Line type="monotone" dataKey="score" stroke="#4f46e5" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border bg-white p-4">
          <h2 className="mb-4 text-sm font-semibold">Topic Breakdown</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={topicsQ.data ?? []}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="topic" />
                <YAxis domain={[0, 10]} />
                <Tooltip />
                <Bar dataKey="average_score" fill="#4f46e5" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="rounded-lg border bg-white p-4">
        <h2 className="mb-3 text-sm font-semibold">Top Recommendations</h2>
        <ul className="space-y-2 text-sm">
          {(recsQ.data ?? []).map((r, i) => (
            <li key={`${r.session_id}-${i}`} className="rounded-md bg-slate-50 p-3">
              <span className="font-semibold text-indigo-700">{r.topic}: </span>
              {r.text}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
