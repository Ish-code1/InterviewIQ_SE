import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { adminApi } from '../api/endpoints';
import { ErrorState, LoadingState } from '../components/Shared';
import type { RoleTrack } from '../types/api';

export function AdminPage() {
  const qc = useQueryClient();
  const statsQ = useQuery({ queryKey: ['admin-stats'], queryFn: adminApi.stats });
  const usersQ = useQuery({ queryKey: ['admin-users'], queryFn: adminApi.users });
  const reportsQ = useQuery({ queryKey: ['admin-reports'], queryFn: adminApi.reports });

  const [catName, setCatName] = useState('');
  const [catTrack, setCatTrack] = useState<RoleTrack>('DEVELOPER');

  const toggleUser = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      adminApi.setUserActive(id, active),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['admin-users'] }),
  });

  const createCat = useMutation({
    mutationFn: () => adminApi.createCategory({ name: catName, role_track: catTrack }),
    onSuccess: () => {
      setCatName('');
      void qc.invalidateQueries({ queryKey: ['admin-stats'] });
    },
  });

  const resolveRep = useMutation({
    mutationFn: ({ id, deactivate }: { id: string; deactivate: boolean }) =>
      adminApi.resolveReport(id, 'RESOLVED', deactivate),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['admin-reports'] });
      void qc.invalidateQueries({ queryKey: ['admin-stats'] });
    },
  });

  if (statsQ.isLoading) return <LoadingState label="Loading admin console..." />;
  if (statsQ.isError) return <ErrorState message="Failed to load admin console." />;

  const stats = statsQ.data!;
  const onAddCat = (e: FormEvent) => {
    e.preventDefault();
    if (catName.trim()) createCat.mutate();
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Admin Console</h1>
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        <div className="rounded-lg border bg-white p-4">
          <p className="text-xs text-slate-500">Users</p>
          <p className="text-xl font-bold">{stats.total_users}</p>
        </div>
        <div className="rounded-lg border bg-white p-4">
          <p className="text-xs text-slate-500">Questions</p>
          <p className="text-xl font-bold">{stats.total_questions}</p>
        </div>
        <div className="rounded-lg border bg-white p-4">
          <p className="text-xs text-slate-500">Sessions</p>
          <p className="text-xl font-bold">{stats.total_sessions}</p>
        </div>
        <div className="rounded-lg border bg-white p-4">
          <p className="text-xs text-slate-500">Open Reports</p>
          <p className="text-xl font-bold">{stats.open_reports}</p>
        </div>
        <div className="rounded-lg border bg-white p-4">
          <p className="text-xs text-slate-500">AI Calls</p>
          <p className="text-xl font-bold">{stats.total_ai_calls}</p>
        </div>
      </div>

      <form onSubmit={onAddCat} className="flex flex-wrap gap-3 rounded-lg border bg-white p-4">
        <input
          placeholder="New category name"
          value={catName}
          onChange={(e) => setCatName(e.target.value)}
          className="rounded-md border px-3 py-1.5 text-sm"
        />
        <select
          value={catTrack}
          onChange={(e) => setCatTrack(e.target.value as RoleTrack)}
          className="rounded-md border px-3 py-1.5 text-sm"
        >
          <option value="DEVELOPER">Developer</option>
          <option value="ANALYST">Analyst</option>
          <option value="TESTER">Tester</option>
        </select>
        <button
          type="submit"
          className="rounded-md bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white"
        >
          Add Category
        </button>
      </form>

      <div className="rounded-lg border bg-white p-4">
        <h2 className="mb-3 font-semibold">Users</h2>
        <div className="space-y-2 text-sm">
          {(usersQ.data?.items ?? []).map((u) => (
            <div key={u.id} className="flex items-center justify-between border-b pb-2">
              <span>
                {u.email} ({u.role})
              </span>
              <button
                type="button"
                onClick={() => toggleUser.mutate({ id: u.id, active: !u.is_active })}
                className="rounded border px-2.5 py-1 text-xs"
              >
                {u.is_active ? 'Deactivate' : 'Activate'}
              </button>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-lg border bg-white p-4">
        <h2 className="mb-3 font-semibold">Question Reports</h2>
        <div className="space-y-2 text-sm">
          {(reportsQ.data?.items ?? []).map((r) => (
            <div key={r.id} className="flex items-center justify-between border-b pb-2">
              <span>
                [{r.status}] {r.reason}
              </span>
              {r.status === 'OPEN' && (
                <button
                  type="button"
                  onClick={() => resolveRep.mutate({ id: r.id, deactivate: true })}
                  className="rounded bg-rose-600 px-2.5 py-1 text-xs text-white"
                >
                  Resolve & Deactivate
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
