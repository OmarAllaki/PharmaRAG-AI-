import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppProvider } from './context/AppContext';
import { SidebarLayout } from './layouts/SidebarLayout';
import { AssistantPage } from './pages/AssistantPage';
import { AuthPage } from './pages/AuthPage';
import { ConversationHistoryPage } from './pages/ConversationHistoryPage';
import { DrugSearchPage } from './pages/DrugSearchPage';
import { MedicationComparePage } from './pages/MedicationComparePage';
import { MedicationDetailsPage } from './pages/MedicationDetailsPage';
import { PdfAnalysisPage } from './pages/PdfAnalysisPage';
import { SettingsPage } from './pages/SettingsPage';

export const App: React.FC = () => {
  return (
    <AppProvider>
      <BrowserRouter>
        <SidebarLayout>
          <Routes>
            <Route path="/" element={<DrugSearchPage />} />
            <Route path="/landing" element={<DrugSearchPage />} />
            <Route path="/dashboard" element={<DrugSearchPage />} />
            <Route path="/medicines" element={<DrugSearchPage />} />
            <Route path="/drugs" element={<DrugSearchPage />} />
            <Route path="/medications" element={<DrugSearchPage />} />

            <Route path="/medicines/:id" element={<MedicationDetailsPage />} />
            <Route path="/drugs/:id" element={<MedicationDetailsPage />} />
            <Route path="/medications/:id" element={<MedicationDetailsPage />} />

            <Route path="/chat" element={<AssistantPage />} />
            <Route path="/chat/:conversationId" element={<AssistantPage />} />
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/assistant/:conversationId" element={<AssistantPage />} />

            <Route path="/documents" element={<PdfAnalysisPage />} />
            <Route path="/pdf-analysis" element={<PdfAnalysisPage />} />
            <Route path="/upload" element={<PdfAnalysisPage />} />
            <Route path="/summarize" element={<PdfAnalysisPage />} />

            <Route path="/compare" element={<MedicationComparePage />} />
            <Route path="/history" element={<ConversationHistoryPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/evaluation" element={<SettingsPage />} />
            <Route path="/admin" element={<SettingsPage />} />
            <Route path="/auth" element={<AuthPage />} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </SidebarLayout>
      </BrowserRouter>
    </AppProvider>
  );
};

export default App;
