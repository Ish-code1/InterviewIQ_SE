import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState, type FormEvent } from 'react';
import { profileApi, resumeApi } from '../api/endpoints';
import { AdvisoryBadge, ErrorState, LoadingState } from '../components/Shared';
import type { ExperienceLevel } from '../types/api';

export function ProfilePage() {
  const qc = useQueryClient();
  const profileQ = useQuery({ queryKey: ['profile'], queryFn: profileApi.get });
  const resumeQ = useQuery({
    queryKey: ['resume'],
    queryFn: resumeApi.get,
    retry: false,
  });

  const [name, setName] = useState('');
  const [targetRole, setTargetRole] = useState('');
  const [level, setLevel] = useState<ExperienceLevel>('JUNIOR');
  const [skills, setSkills] = useState('');
  const [consent, setConsent] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (profileQ.data) {
      setName(profileQ.data.name);
      setTargetRole(profileQ.data.target_role);
      setLevel(profileQ.data.experience_level);
      setSkills(profileQ.data.skills.join(', '));
    }
  }, [profileQ.data]);

  const saveProfile = useMutation({
    mutationFn: () =>
      profileApi.update({
        name,
        target_role: targetRole,
        experience_level: level,
        skills: skills.split(',').map((s) => s.trim()).filter(Boolean),
        interests: [],
        preferred_interview_types: ['TECHNICAL', 'MIXED'],
      }),
    onSuccess: () => {
      setNotice('Profile saved.');
      void qc.invalidateQueries({ queryKey: ['profile'] });
    },
  });

  const uploadResume = useMutation({
    mutationFn: () => {
      if (!file) throw new Error('Select a PDF or DOCX file');
      return resumeApi.upload(file, consent);
    },
    onSuccess: () => {
      setNotice('Resume uploaded and queued for analysis.');
      void qc.invalidateQueries({ queryKey: ['resume'] });
    },
  });

  if (profileQ.isLoading) return <LoadingState label="Loading profile..." />;
  if (profileQ.isError) return <ErrorState message="Failed to load profile." />;

  const onSave = (e: FormEvent) => {
    e.preventDefault();
    saveProfile.mutate();
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <form onSubmit={onSave} className="space-y-4 rounded-xl border bg-white p-6">
        <h2 className="text-lg font-semibold">Candidate Profile</h2>
        {notice && <p className="text-sm text-emerald-700">{notice}</p>}
        <div>
          <label className="block text-sm font-medium">Name</label>
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="mt-1 w-full rounded-md border px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium">Target Role</label>
          <input
            required
            placeholder="e.g. Backend Engineer"
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value)}
            className="mt-1 w-full rounded-md border px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-sm font-medium">Experience Level</label>
          <select
            value={level}
            onChange={(e) => setLevel(e.target.value as ExperienceLevel)}
            className="mt-1 w-full rounded-md border px-3 py-2 text-sm"
          >
            <option value="FRESHER">Fresher</option>
            <option value="JUNIOR">Junior</option>
            <option value="MID">Mid</option>
            <option value="SENIOR">Senior</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium">Skills (comma-separated)</label>
          <input
            value={skills}
            onChange={(e) => setSkills(e.target.value)}
            className="mt-1 w-full rounded-md border px-3 py-2 text-sm"
          />
        </div>
        <button
          type="submit"
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Save Profile
        </button>
      </form>

      <div className="space-y-4 rounded-xl border bg-white p-6">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Resume & AI Analysis</h2>
          <AdvisoryBadge />
        </div>
        <input
          type="file"
          accept=".pdf,.docx"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="block w-full text-sm"
        />
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
          />
          Allow AI to use my resume for personalized interview questions
        </label>
        <button
          type="button"
          disabled={!file || uploadResume.isPending}
          onClick={() => uploadResume.mutate()}
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          {uploadResume.isPending ? 'Uploading...' : 'Upload Resume'}
        </button>

        {resumeQ.data && (
          <div className="mt-4 rounded-lg bg-slate-50 p-4 text-sm space-y-2">
            <p>
              <strong>File:</strong> {resumeQ.data.original_filename} ({resumeQ.data.status})
            </p>
            {resumeQ.data.advisory_feedback?.strengths && (
              <div>
                <strong>Advisory Strengths:</strong>
                <ul className="list-disc pl-5">
                  {resumeQ.data.advisory_feedback.strengths.map((s, idx) => (
                    <li key={idx}>{s}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
