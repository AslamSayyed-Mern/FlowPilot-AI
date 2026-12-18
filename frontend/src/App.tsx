import { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Layout } from '@/components/Layout';
import { ProtectedRoute } from '@/components/ProtectedRoute';
import { AICreatorPage } from '@/pages/AICreatorPage';
import { ApprovalsPage } from '@/pages/ApprovalsPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { ExecutionsPage } from '@/pages/ExecutionsPage';
import { IntegrationsPage } from '@/pages/IntegrationsPage';
import { LoginPage } from '@/pages/LoginPage';
import { RegisterPage } from '@/pages/RegisterPage';
import { SettingsPage } from '@/pages/SettingsPage';
import { WorkflowEditorPage } from '@/pages/WorkflowEditorPage';
import { WorkflowsPage } from '@/pages/WorkflowsPage';
import { tryRefresh } from '@/services/api';

const queryClient = new QueryClient();

export function App() {
  useEffect(() => {
    void tryRefresh();
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          <Route element={<ProtectedRoute />}>
            <Route element={<Layout />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/workflows" element={<WorkflowsPage />} />
              <Route path="/workflows/:id/edit" element={<WorkflowEditorPage />} />
              <Route path="/creator" element={<AICreatorPage />} />
              <Route path="/integrations" element={<IntegrationsPage />} />
              <Route path="/approvals" element={<ApprovalsPage />} />
              <Route path="/executions" element={<ExecutionsPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
