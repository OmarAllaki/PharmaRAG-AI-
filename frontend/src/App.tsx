import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppProvider } from './context/AppContext';
import { SidebarLayout } from './layouts/SidebarLayout';
import { AssistantPage } from './pages/AssistantPage';
import { AuthPage } from './pages/AuthPage';
import { ConversationHistoryPage } from './pages/ConversationHistoryPage';
import { DashboardPage } from './pages/DashboardPage';
import { DrugSearchPage } from './pages/DrugSearchPage';
import { LandingPage } from './pages/LandingPage';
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
            {/* 1. Landing Page */}
            <Route path="/" element={<LandingPage />} />
            <Route path="/landing" element={<LandingPage />} />

            {/* 2. Authentication */}
            <Route path="/auth" element={<AuthPage />} />

            {/* 3. Operational Dashboard */}
            <Route path="/dashboard" element={<DashboardPage />} />

            {/* 4. AI Pharmaceutical Chat */}
            <Route path="/chat" element={<AssistantPage />} />
            <Route path="/chat/:conversationId" element={<AssistantPage />} />
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/assistant/:conversationId" element={<AssistantPage />} />

            {/* 5. Medicine Search */}
            <Route path="/medicines" element={<DrugSearchPage />} />
            <Route path="/drugs" element={<DrugSearchPage />} />
            <Route path="/medications" element={<DrugSearchPage />} />

            {/* 6. Medicine Details */}
            <Route path="/medicines/:id" element={<MedicationDetailsPage />} />
            <Route path="/drugs/:id" element={<MedicationDetailsPage />} />
            <Route path="/medications/:id" element={<MedicationDetailsPage />} />

            {/* 7. PDF Document Analysis */}
            <Route path="/documents" element={<PdfAnalysisPage />} />
            <Route path="/pdf-analysis" element={<PdfAnalysisPage />} />
            <Route path="/upload" element={<PdfAnalysisPage />} />
            <Route path="/summarize" element={<PdfAnalysisPage />} />

            {/* Bonus: Side-by-Side Medicine Comparison */}
            <Route path="/compare" element={<MedicationComparePage />} />

            {/* 8. Chat History */}
            <Route path="/history" element={<ConversationHistoryPage />} />

            {/* 9. Settings, Ollama/OpenFDA Runtime & RAG Evaluation */}
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/evaluation" element={<SettingsPage />} />
            <Route path="/admin" element={<SettingsPage />} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </SidebarLayout>
      </BrowserRouter>
    </AppProvider>
  );
};

export default App;
