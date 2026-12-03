import { Navigate, Outlet } from 'react-router-dom';
import { LoadingState } from '../components/Shared';
import { useAuth } from '../hooks/useAuth';
import type { Role } from '../types/api';

export function ProtectedRoute({ requiredRole }: { requiredRole?: Role }) {
  const { user, loading } = useAuth();
  if (loading) return <LoadingState label="Checking session..." />;
  if (!user) return <Navigate to="/login" replace />;
  if (requiredRole && user.role !== requiredRole) return <Navigate to="/dashboard" replace />;
  return <Outlet />;
}
