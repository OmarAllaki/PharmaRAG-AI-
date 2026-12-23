import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { AppProvider } from './context/AppContext';
import { AdminDashboardPage } from './pages/AdminDashboardPage';
import { AssistantPage } from './pages/AssistantPage';
import { AuthPage } from './pages/AuthPage';
import { ConversationHistoryPage } from './pages/ConversationHistoryPage';
import { DocumentSummarizePage } from './pages/DocumentSummarizePage';
import { DocumentUploadPage } from './pages/DocumentUploadPage';
import { LandingPage } from './pages/LandingPage';
import { MedicationComparePage } from './pages/MedicationComparePage';
import { MedicationDetailsPage } from './pages/MedicationDetailsPage';
import { MedicationSearchPage } from './pages/MedicationSearchPage';

export const App: React.FC = () => {
  return (
    <AppProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/auth" element={<AuthPage />} />
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/assistant/:conversationId" element={<AssistantPage />} />
            <Route path="/medications" element={<MedicationSearchPage />} />
            <Route path="/medications/:id" element={<MedicationDetailsPage />} />
            <Route path="/upload" element={<DocumentUploadPage />} />
            <Route path="/summarize" element={<DocumentSummarizePage />} />
            <Route path="/compare" element={<MedicationComparePage />} />
            <Route path="/history" element={<ConversationHistoryPage />} />
            <Route path="/admin" element={<AdminDashboardPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </AppProvider>
  );
};

export default App;
