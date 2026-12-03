import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Mic, MicOff, Volume2, VolumeX } from 'lucide-react';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { interviewApi } from '../api/endpoints';
import { ErrorState, LoadingState } from '../components/Shared';
import { useVoiceInterview } from '../hooks/useVoiceInterview';

export function InterviewSessionPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [answer, setAnswer] = useState('');

  const appendTranscript = useCallback((chunk: string) => {
    setAnswer((prev) => (prev.trim() ? `${prev.trim()} ${chunk}` : chunk));
  }, []);

  const voice = useVoiceInterview(appendTranscript);

  const nqQuery = useQuery({
    queryKey: ['next-question', id],
    queryFn: () => interviewApi.nextQuestion(id!),
    enabled: Boolean(id),
  });

  const currentQuestion = nqQuery.data?.question;

  useEffect(() => {
    if (currentQuestion?.question_text && voice.autoRead) {
      voice.speak(currentQuestion.question_text);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentQuestion?.id]);

  const submitMut = useMutation({
    mutationFn: (sqId: string) =>
      interviewApi.submitAnswer(id!, { session_question_id: sqId, text: answer }),
    onSuccess: (res) => {
      voice.stopListening();
      voice.stopSpeaking();
      setAnswer('');
      if (res.session_status !== 'IN_PROGRESS') {
        navigate(`/interviews/${id}/result`);
      } else {
        void qc.invalidateQueries({ queryKey: ['next-question', id] });
      }
    },
  });

  const endMut = useMutation({
    mutationFn: () => interviewApi.end(id!),
    onSuccess: () => {
      voice.stopListening();
      voice.stopSpeaking();
      navigate(`/interviews/${id}/result`);
    },
  });

  if (nqQuery.isLoading) return <LoadingState label="Loading question..." />;
  if (nqQuery.isError || !nqQuery.data) return <ErrorState message="Session unavailable." />;

  const { question, total_questions, answered_count, status } = nqQuery.data;
  if (status !== 'IN_PROGRESS' || !question) {
    navigate(`/interviews/${id}/result`, { replace: true });
    return null;
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (answer.trim()) {
      submitMut.mutate(question.id);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6 rounded-xl border bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-slate-500">
        <span>
          Question {answered_count + 1} of {total_questions} · Topic: {question.topic}
        </span>
        <div className="flex items-center gap-4">
          <label className="flex items-center gap-1.5 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={voice.autoRead}
              onChange={(e) => voice.setAutoRead(e.target.checked)}
            />
            Auto-read questions
          </label>
          <button
            type="button"
            onClick={() => endMut.mutate()}
            className="text-rose-600 hover:underline"
          >
            End Interview Early
          </button>
        </div>
      </div>

      <div className="space-y-3 rounded-lg bg-slate-50 p-4">
        <h2 className="text-lg font-semibold">{question.question_text}</h2>
        {voice.ttsSupported && (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() =>
                voice.speaking ? voice.stopSpeaking() : voice.speak(question.question_text)
              }
              className="inline-flex items-center gap-1.5 rounded-md border bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              {voice.speaking ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
              {voice.speaking ? 'Stop Reading' : 'Read Question Aloud'}
            </button>
          </div>
        )}
      </div>

      <div className="rounded-lg border border-indigo-100 bg-indigo-50/60 p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm font-semibold text-indigo-950">Voice Answer (Primary)</p>
            <p className="text-xs text-indigo-700">
              {voice.listening
                ? 'Recording... click Stop Recording when finished.'
                : voice.transcribing
                  ? 'Transcribing your voice...'
                  : 'Click Start Speaking to record your answer, or type/edit below.'}
            </p>
          </div>
          <button
            type="button"
            disabled={voice.transcribing}
            onClick={() => (voice.listening ? voice.stopListening() : void voice.startListening())}
            className={`inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold text-white shadow-sm disabled:opacity-50 ${
              voice.listening
                ? 'bg-rose-600 hover:bg-rose-700 animate-pulse'
                : 'bg-indigo-600 hover:bg-indigo-700'
            }`}
          >
            {voice.listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            {voice.listening
              ? 'Stop Recording'
              : voice.transcribing
                ? 'Transcribing...'
                : 'Start Speaking'}
          </button>
        </div>
        {voice.voiceError && <p className="text-xs text-rose-600">{voice.voiceError}</p>}
      </div>

      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-500">
            Answer Transcript (editable via voice or keyboard)
          </label>
          <textarea
            rows={5}
            required
            placeholder="Your spoken answer appears here, or type directly..."
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            className="w-full rounded-md border p-3 text-sm"
          />
        </div>
        <div className="flex items-center justify-between">
          <button
            type="button"
            onClick={() => setAnswer('')}
            className="text-xs text-slate-500 hover:underline"
          >
            Clear Answer
          </button>
          <button
            type="submit"
            disabled={submitMut.isPending || !answer.trim()}
            className="rounded-md bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitMut.isPending ? 'Submitting...' : 'Submit Answer'}
          </button>
        </div>
      </form>
    </div>
  );
}
