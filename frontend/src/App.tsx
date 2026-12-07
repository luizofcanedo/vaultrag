import React, { useState } from 'react';
import { Layout, type NavTab } from './components/Layout';
import { AuthProvider, useAuth } from './context/AuthContext';
import { AdminConsolePage } from './pages/AdminConsolePage';
import { DocumentsPage } from './pages/DocumentsPage';
import { LoginPage } from './pages/LoginPage';
import { WorkspacePage } from './pages/WorkspacePage';

const AppShell: React.FC = () => {
  const { user, loading } = useAuth();
  const [activeTab, setActiveTab] = useState<NavTab>('workspace');

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F8FAFC] text-sm text-[#64748B]">
        Loading VaultRAG...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  const effectiveTab: NavTab =
    activeTab === 'admin' && user.role !== 'admin' ? 'workspace' : activeTab;

  return (
    <Layout activeTab={effectiveTab} onSelectTab={setActiveTab}>
      {effectiveTab === 'workspace' && <WorkspacePage />}
      {effectiveTab === 'documents' && <DocumentsPage />}
      {effectiveTab === 'admin' && user.role === 'admin' && <AdminConsolePage />}
    </Layout>
  );
};

export const App: React.FC = () => (
  <AuthProvider>
    <AppShell />
  </AuthProvider>
);

export default App;
