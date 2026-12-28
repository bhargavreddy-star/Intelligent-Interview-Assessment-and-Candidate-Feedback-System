import React, { createContext, useContext, useState, useEffect, useRef } from 'react';

function getTokenEmail(token: string | null): string | null {
  if (!token || !token.trim()) return null;
  const parts = token.trim().split('.');
  if (parts.length !== 3) return null;
  try {
    const base64Url = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const padded = base64Url.padEnd(base64Url.length + ((4 - (base64Url.length % 4)) % 4), '=');
    const payload = JSON.parse(atob(padded));
    if (typeof payload?.exp === 'number' && payload.exp * 1000 <= Date.now()) {
      return null;
    }
    const email = typeof payload?.email === 'string' ? payload.email.trim().toLowerCase() : '';
    return email || null;
  } catch {
    return null;
  }
}

function isTokenUsable(token: string | null): boolean {
  return getTokenEmail(token) !== null;
}

function clearAccountSessionKeys(): void {
  localStorage.removeItem('ai_access_token');
  localStorage.removeItem('ai_user');
  localStorage.removeItem('user');
  localStorage.removeItem('ai_career');
  localStorage.removeItem('ai_careers');
  localStorage.removeItem('ai_level');
  localStorage.removeItem('ai_assessment_scored');
  localStorage.removeItem('ai_completed_topics');
  localStorage.removeItem('ai_interviews');
  localStorage.removeItem('ai_gamification');
}
import type { User, CareerDetails, SkillLevel, InterviewAttempt, Badge, NotificationItem } from '../types';
import { CAREER_EXPLORER_ROLES } from '../data/mockData';
import { api } from '../services/api';

interface AppContextType {
  user: User | null;
  isAuthenticated: boolean;
  loadingUserData: boolean;
  career: CareerDetails | null;
  careers: CareerDetails[];
  level: SkillLevel;
  assessmentScored: boolean;
  gamification: {
    xp: number;
    streak: number;
    rank: string;
    badges: Badge[];
  };  
  notifications: NotificationItem[];
  completedTopics: string[];
  interviewAttempts: InterviewAttempt[];
  login: (email: string, password?: string) => Promise<boolean>;
  signup: (name: string, email: string, password: string, phone?: string) => Promise<boolean>;
  forgotPassword: (email: string) => Promise<boolean>;
  verifyOtp: (email: string, otp: string) => Promise<boolean>;
  resetPassword: (email: string, newPassword: string) => Promise<boolean>;
  logout: () => void;
  selectCareer: (role: string, description: string, skills: string[], time: number) => Promise<void>;
  switchCareer: (role: string) => void;
  updateLevel: (
    newLevel: SkillLevel,
    options?: { skipSubmit?: boolean; score?: number }
  ) => Promise<void>;
  setAssessmentCompleted: (completed: boolean) => void;
  completeTopic: (topicId: string) => Promise<void>;
  addInterviewAttempt: (attempt: Omit<InterviewAttempt, 'id' | 'date'>) => void;
  addNotification: (title: string, message: string, type: NotificationItem['type']) => void;
  removeNotification: (id: string) => void;
  updateProfile: (name: string, email: string, phone: string, profilePic: string) => void;
  resetCareerAndLevel: (role: string, description: string, time: number) => void;
}

const defaultBadges: Badge[] = [
  { id: 'b1', name: 'Fast Learner', description: 'Unlock your first learning topic.', icon: 'Zap', unlocked: false },
  { id: 'b2', name: 'Interview Master', description: 'Score above 85% in a mock interview.', icon: 'Award', unlocked: false },
  { id: 'b3', name: 'Consistency Champion', description: 'Maintain a 3-day study streak.', icon: 'Flame', unlocked: false },
  { id: 'b4', name: 'Top Performer', description: 'Achieve a placement readiness score over 90%.', icon: 'Target', unlocked: false }
];

const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(() => {
    const tokenEmail = getTokenEmail(localStorage.getItem('ai_access_token'));
    if (!tokenEmail) {
      clearAccountSessionKeys();
      return null;
    }
    const stored = localStorage.getItem('ai_user');
    if (stored) {
      try {
        const parsed = JSON.parse(stored);
        if (parsed?.email && parsed.email.trim().toLowerCase() !== tokenEmail) {
          clearAccountSessionKeys();
          return null;
        }
        return { ...parsed, email: tokenEmail };
      } catch {
        clearAccountSessionKeys();
        return null;
      }
    }
    return {
      name: tokenEmail.split('@')[0],
      email: tokenEmail,
      phone: '',
      profilePic: '',
    };
  });

  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(() => {
    return isTokenUsable(localStorage.getItem("ai_access_token"));
  });

  const [career, setCareer] = useState<CareerDetails | null>(() => {
    const stored = localStorage.getItem('ai_career');
    return stored ? JSON.parse(stored) : null;
  });

  const [careers, setCareers] = useState<CareerDetails[]>(() => {
    const stored = localStorage.getItem('ai_careers');
    if (stored) return JSON.parse(stored);

    const single = localStorage.getItem('ai_career');
    return single ? [JSON.parse(single)] : [];
  });

  const [level, setLevel] = useState<SkillLevel>(() => {
    const stored = localStorage.getItem('ai_level');
    return (stored as SkillLevel) || 'Beginner';
  });

  const [assessmentScored, setAssessmentScored] = useState<boolean>(() => {
    return localStorage.getItem('ai_assessment_scored') === 'true';
  });

  const [completedTopics, setCompletedTopics] = useState<string[]>(() => {
    const stored = localStorage.getItem('ai_completed_topics');
    return stored ? JSON.parse(stored) : [];
  });

  const [interviewAttempts, setInterviewAttempts] = useState<InterviewAttempt[]>(() => {
    const stored = localStorage.getItem('ai_interviews');
    return stored ? JSON.parse(stored) : [];
  });

  const [loadingUserData, setLoadingUserData] = useState(() => {
    return isTokenUsable(localStorage.getItem("ai_access_token"));
  });

  const syncInFlightRef = useRef<Promise<void> | null>(null);
  const levelUpdateInFlightRef = useRef<Promise<void> | null>(null);

  const [gamification, setGamification] = useState(() => {
    const stored = localStorage.getItem('ai_gamification');

    return stored ? JSON.parse(stored) : {
      xp: 0,
      streak: 1,
      rank: 'Novice',
      badges: defaultBadges
    };
  });

  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  useEffect(() => {
    if (user) localStorage.setItem('ai_user', JSON.stringify(user));
    else localStorage.removeItem('ai_user');
  }, [user]);

  useEffect(() => {
    localStorage.setItem('ai_auth', String(isAuthenticated));
  }, [isAuthenticated]);

  useEffect(() => {
    if (career) localStorage.setItem('ai_career', JSON.stringify(career));
    else localStorage.removeItem('ai_career');
  }, [career]);

  useEffect(() => {
    localStorage.setItem('ai_careers', JSON.stringify(careers));
  }, [careers]);

  useEffect(() => {
    localStorage.setItem('ai_level', level);
  }, [level]);

  useEffect(() => {
    localStorage.setItem('ai_assessment_scored', String(assessmentScored));
  }, [assessmentScored]);

  useEffect(() => {
    localStorage.setItem('ai_completed_topics', JSON.stringify(completedTopics));
  }, [completedTopics]);

  useEffect(() => {
    localStorage.setItem('ai_interviews', JSON.stringify(interviewAttempts));
  }, [interviewAttempts]);

  useEffect(() => {
    localStorage.setItem('ai_gamification', JSON.stringify(gamification));
  }, [gamification]);

  useEffect(() => {
    if (career) {
      setLevel(career.level || 'Beginner');
      setCompletedTopics(career.completedTopics || []);
      setAssessmentScored(!!career.assessmentScored);
    }
  }, [career]);

  const syncWithBackend = async () => {
    const requestToken = localStorage.getItem('ai_access_token');
    if (!isTokenUsable(requestToken)) {
      setLoadingUserData(false);
      return;
    }

    if (syncInFlightRef.current) {
      return syncInFlightRef.current;
    }

    const runSync = (async () => {
      try {
        const data =
          await api.getDashboard();

        if (localStorage.getItem('ai_access_token') !== requestToken) {
          return;
        }

        if (data.success && data.role) {
          const activeCareer: CareerDetails = {
            role: data.role,
            description: data.description,
            skills: CAREER_EXPLORER_ROLES.find(r => r.role === data.role)?.skills || ['Coding', 'System Core'],
            interviewTimeLeft: parseInt(data.interview_time) || 10,
            level: (data.level === 'Not Assessed' ? 'Beginner' : data.level) as SkillLevel,
            completedTopics: data.completed_topics || [],
            assessmentScored: data.level !== 'Not Assessed',
          };

          setCareer(activeCareer);

          setCareers([
            activeCareer
          ]);

          setLevel(
            activeCareer.level || 'Beginner'
          );

          console.log("DATA LEVEL =", data.level);
          console.log("ACTIVE CAREER =", activeCareer);
          console.log("LEVEL STATE =", activeCareer.level);

          setAssessmentScored(
            activeCareer.assessmentScored || false
          );

          setCompletedTopics(
            data.completed_topics || []
          );
        }
      } catch (err: any) {

        console.warn(
          'Dashboard sync failed:',
          err
        );

        // Only clear auth state if this failed request used the still-active token
        if (
          localStorage.getItem('ai_access_token') === requestToken &&
          (
            err?.message?.includes('token') ||
            err?.message?.includes('401') ||
            err?.message?.includes('Unauthorized')
          )
        ) {
          localStorage.removeItem('ai_access_token');
          localStorage.removeItem('ai_user');
          localStorage.removeItem('ai_career');
          localStorage.removeItem('ai_careers');

          setIsAuthenticated(false);
          setUser(null);
          setCareer(null);
          setCareers([]);
        }
      }
      finally {
        setLoadingUserData(false);
      }
    })();

    syncInFlightRef.current = runSync;
    try {
      await runSync;
    } finally {
      if (syncInFlightRef.current === runSync) {
        syncInFlightRef.current = null;
      }
    }
  };

  useEffect(() => {
    if (isAuthenticated && user?.email && isTokenUsable(localStorage.getItem('ai_access_token'))) {
      void syncWithBackend();
    } else {
      setLoadingUserData(false);
    }
  }, [isAuthenticated, user?.email]);

  useEffect(() => {
    if (isAuthenticated && notifications.length === 0) {
      addNotification(
        'Welcome back!',
        'Explore your roadmap and start preparing for your interviews.',
        'info'
      );
    }
  }, [isAuthenticated]);

  const addNotification = (title: string, message: string, type: NotificationItem['type']) => {
    const newNotif: NotificationItem = {
      id: Math.random().toString(36).substring(2, 9),
      title,
      message,
      type,
      time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };

    setNotifications(prev => [newNotif, ...prev]);
  };

  const removeNotification = (id: string) => {
    setNotifications(prev => prev.filter(n => n.id !== id));
  };

  const login = async (email: string, password?: string) => {
    try {
      const data = await api.login(email, password || 'password');

      if (data.success && data.token) {
        const resolvedEmail = (
          getTokenEmail(data.token) ||
          data.user?.email ||
          email
        ).trim().toLowerCase();

        const prevStored = localStorage.getItem('ai_user');
        let prevEmail = '';
        if (prevStored) {
          try {
            prevEmail = (JSON.parse(prevStored)?.email || '').trim().toLowerCase();
          } catch {
            prevEmail = '';
          }
        }
        if (prevEmail && prevEmail !== resolvedEmail) {
          clearAccountSessionKeys();
          setCareer(null);
          setCareers([]);
          setLevel('Beginner');
          setAssessmentScored(false);
          setCompletedTopics([]);
          setInterviewAttempts([]);
        }

        localStorage.setItem('ai_access_token', data.token);

        const loggedUser: User = {
          name: data.user?.name || resolvedEmail.split('@')[0],
          email: resolvedEmail,
          phone: '+1 (555) 019-2834',
          profilePic: 'https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?auto=format&fit=crop&q=80&w=200'
        };

        localStorage.setItem(
            "ai_user",
            JSON.stringify(loggedUser)
        );
        localStorage.setItem(
            "user",
            JSON.stringify(loggedUser)
        );
        setUser(loggedUser);
        setIsAuthenticated(true);
        addNotification('Login Successful', 'Welcome to AI Interview Assistant.', 'success');

        await syncWithBackend();

        return true;
      }

      addNotification('Login Failed', data.message || 'Invalid credentials.', 'error');
      return false;
    } catch (err: any) {
      addNotification('Login Error', err.message || 'Error communicating with server.', 'error');
      return false;
    }
  };

  const signup = async (
    name: string,
    email: string,
    password: string,
    phone?: string
  ) => {
    try {
      const signupRes = await api.signup(
        name,
        email,
        phone || '',
        password
      );

      if (signupRes.success) {
        addNotification(
          'Account Created',
          'Successfully registered user against backend database!',
          'success'
        );

        return true;
      }

      addNotification(
        'Registration Failed',
        signupRes.message || 'Unknown error occurred.',
        'error'
      );

      return false;
    } catch (err: any) {
      addNotification(
        'Registration Error',
        err.message || 'Error communicating with server.',
        'error'
      );

      return false;
    }
  };

  const forgotPassword = async (
    email: string
  ) => {
    try {
      const res =
        await api.forgotPassword(
          email
        );

      if (res.success) {
        addNotification(
          'OTP Sent',
          'Check your email',
          'success'
        );

        return true;
      }

      return false;
    } catch {
      return false;
    }
  };

  const verifyOtp = async (
    email: string,
    otp: string
  ) => {
    try {
      const res =
        await api.verifyOtp(
          email,
          otp
        );

      return res.success;
    } catch {
      return false;
    }
  };

  const resetPassword = async (
    email: string,
    newPassword: string
  ) => {
    try {
      const res =
        await api.resetPassword(
          email,
          newPassword
        );

      return res.success;
    } catch {
      return false;
    }
  };

  const logout = () => {
    setUser(null);
    setIsAuthenticated(false);
    setCareer(null);
    setCareers([]);
    setLevel('Beginner');
    setAssessmentScored(false);
    setCompletedTopics([]);
    setInterviewAttempts([]);
    setGamification({
      xp: 0,
      streak: 1,
      rank: 'Novice',
      badges: defaultBadges
    });
    setNotifications([]);
    localStorage.clear();
    localStorage.removeItem("user");
    localStorage.removeItem("ai_access_token");
  };

  const selectCareer = async (role: string, description: string, _skills: string[], time: number) => {
    const activeEmail =
      getTokenEmail(localStorage.getItem('ai_access_token')) ||
      user?.email?.trim().toLowerCase() ||
      '';
    if (!activeEmail) return;

    try {
      await api.saveCareer(activeEmail, role, description, time.toString());
      const courseStartRes = await api.generateCourse(activeEmail, role);
      if (courseStartRes?.status === 'completed') {
        await api.startProgress(activeEmail, role);
      }

      const newCareer = {
        role,
        description,
        skills: _skills,
        interviewTimeLeft: time,
        level: 'Beginner' as SkillLevel,
        completedTopics: [],
        assessmentScored: false
      };

      setCareer(newCareer);
      setCareers([newCareer]);

      localStorage.setItem(
        'ai_career',
        JSON.stringify(newCareer)
      );

      localStorage.setItem(
        'ai_careers',
        JSON.stringify([newCareer])
      );

      await syncWithBackend();

      addNotification('Career Track Activated', `${role} dynamically set up with AI syllabus.`, 'success');
    } catch (err: any) {
      addNotification('Setup Failed', err.message || 'Could not synchronize career with database.', 'error');
    }
  };

  const switchCareer = (roleName: string) => {
    const found = careers.find(c => c.role === roleName);

    if (found) {
      setCareer(found);
      addNotification('Career Track Switched', `Active roadmap changed to ${roleName}.`, 'success');
    }
  };

  const updateLevel = async (
    newLevel: SkillLevel,
    options?: { skipSubmit?: boolean; score?: number }
  ) => {
    if (!user?.email) return;
    if (levelUpdateInFlightRef.current) {
      return levelUpdateInFlightRef.current;
    }

    const runUpdate = (async () => {
      try {
        setLevel(newLevel);

        if (!options?.skipSubmit) {
          let score = typeof options?.score === 'number' ? options.score : 3;
          if (typeof options?.score !== 'number') {
            if (newLevel === 'Intermediate') score = 6;
            if (newLevel === 'Advanced') score = 9;
          }
          await api.submitAssessment(user.email, score, newLevel);
        }

        await syncWithBackend();

        addNotification('Skill Level Synchronized', `Skill set classified as ${newLevel} in Database.`, 'info');
      } catch (err: any) {
        console.error('Failed to submit assessment to database:', err);
      }
    })();

    levelUpdateInFlightRef.current = runUpdate;
    try {
      await runUpdate;
    } finally {
      if (levelUpdateInFlightRef.current === runUpdate) {
        levelUpdateInFlightRef.current = null;
      }
    }
  };

  const setAssessmentCompleted = (completed: boolean) => {
    setAssessmentScored(completed);

    if (career) {
      const updatedCareer = { ...career, assessmentScored: completed };
      setCareer(updatedCareer);
      setCareers(prev => prev.map(c => c.role === career.role ? updatedCareer : c));
    }
  };

  const unlockBadge = (badgeId: string) => {
    setGamification((prev: { xp: number; streak: number; rank: string; badges: Badge[] }) => {
      const updatedBadges = prev.badges.map((badge: Badge) => {
        if (badge.id === badgeId && !badge.unlocked) {
          addNotification('Achievement Unlocked!', `You unlocked the "${badge.name}" badge!`, 'achievement');
          return { ...badge, unlocked: true };
        }

        return badge;
      });

      return { ...prev, badges: updatedBadges };
    });
  };

  const completeTopic = async (_topicId: string) => {
    if (!user?.email) return;

    try {
      const res = await api.completeProgress(user.email);

      if (res.success) {
        setCompletedTopics(res.completed_topics);

        if (career) {
          const updatedCareer = { ...career, completedTopics: res.completed_topics };
          setCareer(updatedCareer);
        }

        setGamification((prev: { xp: number; streak: number; rank: string; badges: Badge[] }) => {
          const newXp = prev.xp + 100;

          let newRank = prev.rank;
          if (newXp >= 1000) newRank = 'Elite Practitioner';
          else if (newXp >= 500) newRank = 'Specialist';
          else if (newXp >= 200) newRank = 'Adepts';

          return {
            ...prev,
            xp: newXp,
            streak: prev.streak + 1,
            rank: newRank
          };
        });

        addNotification('Topic Saved!', '+100 XP gained. Study streak increased!', 'success');

        if (res.completed_topics.length === 1) {
          unlockBadge('b1');
        }

        if (gamification.streak + 1 >= 3) {
          unlockBadge('b3');
        }
      }
    } catch (err: any) {
      console.error('Failed to complete topic on server:', err);
    }
  };

  const addInterviewAttempt = (attempt: Omit<InterviewAttempt, 'id' | 'date'>) => {
    const fullAttempt: InterviewAttempt = {
      ...attempt,
      id: Math.random().toString(36).substring(2, 9),
      date: new Date().toLocaleDateString()
    };

    const updatedAttempts = [fullAttempt, ...interviewAttempts];
    setInterviewAttempts(updatedAttempts);

    setGamification((prev: { xp: number; streak: number; rank: string; badges: Badge[] }) => ({
      ...prev,
      xp: prev.xp + 250
    }));

    addNotification('Mock Interview Completed', `Overall Score: ${attempt.scores.overall}%. +250 XP`, 'success');

    if (attempt.scores.overall >= 85) {
      unlockBadge('b2');
    }

    if (attempt.scores.overall >= 90) {
      unlockBadge('b4');
    }
  };

  const updateProfile = (name: string, email: string, phone: string, profilePic: string) => {
    setUser(prev => {
      if (prev) {
        return { ...prev, name, email, phone, profilePic };
      }

      return null;
    });

    addNotification('Profile Updated', 'Your profile details have been saved.', 'success');
  };

  const resetCareerAndLevel = (role: string, description: string, time: number) => {
    const currentSkills =
      CAREER_EXPLORER_ROLES.find((r: { role: string; skills: string[] }) => r.role === role)?.skills || ['Coding', 'System Core'];

    const newCareer: CareerDetails = { 
      role, 
      description, 
      skills: currentSkills, 
      interviewTimeLeft: time,
      level: 'Beginner',
      completedTopics: [],
      assessmentScored: false
    };

    setCareer(newCareer);

    setCareers(prev => {
      const filtered = prev.filter(c => c.role.toLowerCase() !== role.toLowerCase());
      const updated = [...filtered, newCareer];

      return updated.slice(-2);
    });
    
    setAssessmentScored(false);
    setLevel('Beginner');
    setCompletedTopics([]);
    
    addNotification('Roadmap Added', `${role} added to your active tracks. Please take the assessment.`, 'warning');
  };

  return (
    <AppContext.Provider
      value={{
        user,
        isAuthenticated,
        loadingUserData,
        career,
        careers,
        level,
        assessmentScored,
        gamification,
        notifications,
        completedTopics,
        interviewAttempts,
        login,
        signup,
        forgotPassword,
        verifyOtp,
        resetPassword,
        logout,
        selectCareer,
        switchCareer,
        updateLevel,
        setAssessmentCompleted,
        completeTopic,
        addInterviewAttempt,
        addNotification,
        removeNotification,
        updateProfile,
        resetCareerAndLevel
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => {
  const context = useContext(AppContext);

  if (context === undefined) {
    throw new Error('useApp must be used within an AppProvider');
  }

  return context;
};