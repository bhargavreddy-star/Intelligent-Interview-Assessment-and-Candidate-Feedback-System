import React from 'react';
import { Navigate } from 'react-router-dom';
import { useApp } from '../context/AppContext';

interface ProtectedRouteProps {
  children: React.JSX.Element;
  requireCareer?: boolean;
  requireAssessment?: boolean;
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ 
  children, 
  requireCareer = true, 
  requireAssessment = true 
}) => {
  const { isAuthenticated, career, assessmentScored, loadingUserData } = useApp();

  if (loadingUserData) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        Loading...
      </div>
    );
  }
  
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (requireCareer && !career) {
    return <Navigate to="/career-select" replace />;
  }

  if (requireAssessment && !assessmentScored) {
    return <Navigate to="/assessment" replace />;
  }

  return children;
};
