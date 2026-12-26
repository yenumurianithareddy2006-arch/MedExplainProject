import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import ProtectedRoute from './components/ProtectedRoute'
import { AuthProvider } from './contexts/AuthContext'
import { LanguageProvider } from './contexts/LanguageContext'
import { ReminderProvider } from './contexts/ReminderContext'
import AskAIPage from './pages/AskAIPage'
import CompareTrendsPage from './pages/CompareTrendsPage'
import DashboardPage from './pages/DashboardPage'
import HealthHistoryPage from './pages/HealthHistoryPage'
import LandingAuthPage from './pages/LandingAuthPage'
import MyMedicinePage from './pages/MyMedicinePage'
import ProfilePage from './pages/ProfilePage'
import ReportDetailPage from './pages/ReportDetailPage'
import UploadReportPage from './pages/UploadReportPage'

export default function App() {
  return (
    <LanguageProvider>
      <AuthProvider>
        <ReminderProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/auth" element={<LandingAuthPage />} />
              <Route
                element={
                  <ProtectedRoute>
                    <Layout />
                  </ProtectedRoute>
                }
              >
                <Route path="/dashboard" element={<DashboardPage />} />
                <Route path="/upload" element={<UploadReportPage />} />
                <Route path="/history" element={<HealthHistoryPage />} />
                <Route path="/reports/:id" element={<ReportDetailPage />} />
                <Route path="/compare" element={<CompareTrendsPage />} />
                <Route path="/medicine" element={<MyMedicinePage />} />
                <Route path="/chat" element={<AskAIPage />} />
                <Route path="/profile" element={<ProfilePage />} />
              </Route>
              <Route path="*" element={<Navigate to="/dashboard" replace />} />
            </Routes>
          </BrowserRouter>
        </ReminderProvider>
      </AuthProvider>
    </LanguageProvider>
  )
}
