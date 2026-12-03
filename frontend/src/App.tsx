import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { AuthProvider } from './hooks/useAuth';
import { AdminPage } from './pages/AdminPage';
import { DashboardPage } from './pages/DashboardPage';
import { InterviewResultPage } from './pages/InterviewResultPage';
import { InterviewSessionPage } from './pages/InterviewSessionPage';
import { InterviewsPage } from './pages/InterviewsPage';
import { LoginPage } from './pages/LoginPage';
import { ProfilePage } from './pages/ProfilePage';
import { QuestionBankPage } from './pages/QuestionBankPage';
import { ProtectedRoute } from './routes/ProtectedRoute';

const queryClient = new QueryClient();

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<ProtectedRoute />}>
              <Route element={<Layout />}>
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/profile" element={<ProfilePage />} />
                <Route path="/questions" element={<QuestionBankPage />} />
                <Route path="/interviews" element={<InterviewsPage />} />
                <Route path="/interviews/:id/run" element={<InterviewSessionPage />} />
                <Route path="/interviews/:id/result" element={<InterviewResultPage />} />
              </Route>
            </Route>
            <Route element={<ProtectedRoute requiredRole="ADMIN" />}>
              <Route element={<Layout />}>
                <Route path="/admin" element={<AdminPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
