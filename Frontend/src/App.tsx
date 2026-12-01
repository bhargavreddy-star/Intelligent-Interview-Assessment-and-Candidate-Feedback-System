import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AppProvider, useApp } from './context/AppContext';
import { ProtectedRoute } from './components/ProtectedRoute';
import { Layout } from './components/Layout';
import ForgotPassword from "./pages/ForgotPassword";

// Pages
import { Login } from './pages/Login';
import { SignUp } from './pages/SignUp';
import { CareerSelection } from './pages/CareerSelection';
import { AssessmentTest } from './pages/AssessmentTest';
import { Dashboard } from './pages/Dashboard';
import { Courses } from './pages/Courses';
import Interviews from './pages/Interviews';
import  Analytics  from './pages/Analytics';
import  Profile  from './pages/Profile';

const AppRoutes: React.FC = () => {
  const { isAuthenticated, career, assessmentScored } = useApp();

  return (
    <Routes>
      {/* Public Auth Routes */}
      <Route path="/login" element={
        isAuthenticated ? <Navigate to="/dashboard" replace /> : <Login />
      } />
      <Route path="/signup" element={
        isAuthenticated ? <Navigate to="/dashboard" replace /> : <SignUp />
      } />

      {/* Career Selection Page (Requires Auth, skips career/assessment checks) */}
      <Route path="/career-select" element={
        <ProtectedRoute requireCareer={false} requireAssessment={false}>
          <CareerSelection />
        </ProtectedRoute>
      } />

      {/* Assessment Test (Requires Auth & Career Details, skips assessment check) */}
      <Route path="/assessment" element={
        <ProtectedRoute requireCareer={true} requireAssessment={false}>
          <AssessmentTest />
        </ProtectedRoute>
      } />

      {/* Protected Dashboard Layout Portal */}
      <Route path="/dashboard" element={
        <ProtectedRoute>
          <Layout>
            <Dashboard />
          </Layout>
        </ProtectedRoute>
      } />

      <Route path="/courses" element={
        <ProtectedRoute>
          <Layout>
            <Courses />
          </Layout>
        </ProtectedRoute>
      } />

      <Route path="/interviews" element={
        <ProtectedRoute>
          <Layout>
            <Interviews />
          </Layout>
        </ProtectedRoute>
      } />

      <Route path="/analytics" element={
        <ProtectedRoute>
          <Layout>
            <Analytics />
          </Layout>
        </ProtectedRoute>
      } />

      <Route path="/profile" element={
        <ProtectedRoute>
          <Layout>
            <Profile />
          </Layout>
        </ProtectedRoute>
      } />

      <Route
        path="/forgot-password" element={
        <ForgotPassword />
      }/>

      {/* Dynamic Navigation Fallback Gate */}
      <Route path="*" element={
        !isAuthenticated ? <Navigate to="/login" replace /> :
        !career ? <Navigate to="/career-select" replace /> :
        !assessmentScored ? <Navigate to="/assessment" replace /> :
        <Navigate to="/dashboard" replace />
      } />
    </Routes>
  );
};

function App() {
  return (
    <AppProvider>
      <Router>
        <AppRoutes />
      </Router>
    </AppProvider>
  );
}

export default App;
