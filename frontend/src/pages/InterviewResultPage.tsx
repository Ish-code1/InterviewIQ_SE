import { useQuery } from '@tanstack/react-query';
import { useParams } from 'react-router-dom';
import { interviewApi } from '../api/endpoints';
import { AdvisoryBadge, ErrorState, LoadingState } from '../components/Shared';

export function InterviewResultPage() {
  const { id } = useParams<{ id: string }>();

  const resQ = useQuery({
    queryKey: ['interview-result', id],
    queryFn: () => interviewApi.result(id!),
    enabled: Boolean(id),
    refetchInterval: (query) => (query.state.data?.is_partial ? 3000 : false),
  });

  if (resQ.isLoading) return <LoadingState label="Loading evaluation results..." />;
  if (resQ.isError || !resQ.data) return <ErrorState message="Unable to load results." />;

  const data = resQ.data;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-white p-6">
        <div>
          <h1 className="text-2xl font-bold">Interview Result</h1>
          <p className="text-sm text-slate-500">
            Status: {data.session.status} · Overall Score:{' '}
            {data.session.overall_score !== null ? `${data.session.overall_score}/10` : 'Pending'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {data.is_partial && (
            <span className="rounded-full bg-blue-100 px-3 py-1 text-xs font-medium text-blue-800">
              Evaluating pending answers...
            </span>
          )}
          <AdvisoryBadge />
        </div>
      </div>

      {data.recommendations.length > 0 && (
        <div className="rounded-xl border bg-white p-6">
          <h2 className="mb-3 text-lg font-semibold">Recommendations</h2>
          <ul className="space-y-2 text-sm">
            {data.recommendations.map((r, i) => (
              <li key={i} className="rounded-md bg-slate-50 p-3">
                <strong>{r.topic}:</strong> {r.text}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="space-y-4">
        {data.items.map((item) => (
          <div key={item.position} className="rounded-xl border bg-white p-5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">
                Q{item.position} · {item.topic}
              </span>
              <div className="flex items-center gap-2">
                <AdvisoryBadge />
                <span className="text-sm font-bold">
                  {item.evaluation_status === 'COMPLETED' && item.score !== null
                    ? `${item.score}/10`
                    : item.evaluation_status ?? 'Not Answered'}
                </span>
              </div>
            </div>
            <p className="font-medium">{item.question_text}</p>
            {item.answer_text && (
              <p className="rounded bg-slate-50 p-3 text-sm text-slate-700">{item.answer_text}</p>
            )}
            {item.rationale && <p className="text-sm text-slate-600">{item.rationale}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
