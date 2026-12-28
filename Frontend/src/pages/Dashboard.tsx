import React from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  Sparkles, CheckSquare, Calendar, BookOpen, Clock, 
  TrendingUp, PlayCircle, ClipboardList 
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { useEffect, useState } from 'react';
import { api } from '../services/api';


export const Dashboard: React.FC = () => {
  const { user, career, careers, level, switchCareer, isAuthenticated, loadingUserData } = useApp();

  console.log("GLOBAL LEVEL =", level);
  console.log("CAREER LEVEL =", career?.level);
  
  const navigate = useNavigate();

  // Load course modules based on role and level
  const [dashboardData, setDashboardData] = useState<any>(null);

  useEffect(() => {
    const token = localStorage.getItem('ai_access_token');
    if (!isAuthenticated || loadingUserData || !user?.email || !token || !token.trim()) {
      return;
    }

    let cancelled = false;

    const loadDashboard = async () => {

      try {

        const dashboard =
          await api.getDashboard();

        const analytics =
          await api.getAnalytics(
            user.email
          );

        if (!cancelled) {
          setDashboardData({
            ...dashboard,
            ...analytics
          });
        }

      } catch (err) {

        console.error(err);

      }
    };

    void loadDashboard();

    return () => {
      cancelled = true;
    };

  }, [isAuthenticated, loadingUserData, user?.email]);

  const totalTopics =
  dashboardData?.total_topics || 0;

const completedCount =
  dashboardData?.completed_count || 0;

const completionPercentage =
  dashboardData?.progress_percent || 0;

const nextTopicToLearn =
  dashboardData?.next_topic || "Start Learning";

const dailyGoals = [
  {
    id: 1,
    text: nextTopicToLearn
      ? `Study ${nextTopicToLearn}`
      : "Start your roadmap",
    done: false
  },
  {
    id: 2,
    text: "Complete topic assessment",
    done: dashboardData?.completed_count > 0
  },
  {
    id: 3,
    text: "Practice interview",
    done:
      (dashboardData?.total_interviews || 0) > 0
  }
];

const aiRec = {
  topic:
    dashboardData?.recommended_topic ||
    nextTopicToLearn,

  weakArea:
    dashboardData?.weak_areas?.length
      ? dashboardData.weak_areas.join(", ")
      : "No weak areas detected",

  plan:
    dashboardData?.recommended_topic
      ? `Focus on ${dashboardData.recommended_topic} and improve weak concepts before moving forward.`
      : "Continue your roadmap."
};

  return (
    <div className="space-y-6">
      {/* Welcome banner */}
      <div className="premium-hero-banner p-6 relative overflow-hidden rounded-3xl">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(255,255,255,0.15)_0%,transparent_50%)]" />
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex-1">
            <span className="text-xs font-bold text-white uppercase tracking-widest bg-white/20 px-3 py-1 rounded-full w-fit">
              Ready for placement
            </span>
            <h2 className="text-xl sm:text-2xl font-black text-white mt-3">
              Welcome back, {user?.name || 'Candidate'}!
            </h2>
            <p className="text-xs text-cyan-100/90 mt-1 max-w-xl">
              Manage your placement pathways and study tracks below. Toggle active roadmaps to switch curriculum materials.
            </p>
          </div>

          <div className="flex items-center gap-3 bg-white/10 border border-white/10 p-4 rounded-2xl md:self-stretch backdrop-blur-md">
            <Calendar className="h-5 w-5 text-white shrink-0" />
            <div className="min-w-[120px]">
              <span className="text-[10px] text-cyan-200/90 font-bold uppercase tracking-wider block">Interview Countdown</span>
              <span className="text-sm font-black text-white">
                {career ? `${career.interviewTimeLeft} Days Remaining` : '30 Days Remaining'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Careers / Course Tracks Access Board */}
      <div className="bg-white border border-slate-850 rounded-3xl p-6 shadow-sm">
        <h3 className="text-sm font-black text-slate-900 mb-4 uppercase tracking-wider flex items-center gap-2">
          <BookOpen className="h-4.5 w-4.5 text-indigo-600" />
          Your Active Career Tracks ({careers.length} / 2)
        </h3>
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {careers.map((c) => {
            const isActive = career?.role.toLowerCase() === c.role.toLowerCase();
            
            // Calculate progress stats for this specific track if possible
            const trackCompletionPercentage = dashboardData?.progress_percent || 0;

            return (
              <div 
                key={c.role}
                className={`border rounded-2xl p-5 backdrop-blur-xl transition-all duration-300 relative overflow-hidden flex flex-col justify-between min-h-[220px] ${
                  isActive 
                    ? 'bg-slate-5 border-indigo-600/30 shadow-md shadow-indigo-600/5' 
                    : 'bg-white border-slate-850 hover:border-slate-800/40 hover:bg-slate-5/50'
                }`}
              >
                {isActive && (
                  <div className="absolute top-0 right-0 w-24 h-24 bg-indigo-600/5 rounded-full blur-2xl pointer-events-none" />
                )}
                <div>
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <div className="min-w-0">
                      <span className="text-[9px] font-black uppercase tracking-widest text-indigo-600 bg-indigo-500/10 px-2.5 py-0.5 rounded">
                        {c.level || 'Beginner'} Level
                      </span>
                      <h4 className="text-sm font-black text-slate-900 mt-1.5 truncate">{c.role}</h4>
                    </div>
                    {isActive && (
                      <span className="text-[9px] font-black bg-indigo-600 text-white px-2 py-0.5 rounded-full uppercase tracking-wider shrink-0 shadow shadow-indigo-600/20">
                        Active Track
                      </span>
                    )}
                  </div>
                  
                  {/* Job Description */}
                  <div className="text-xs text-slate-500 font-semibold line-clamp-3 leading-relaxed min-h-[50px]">
                    {c.description}
                  </div>

                  {/* Skills tags */}
                  {c.skills && c.skills.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-3">
                      {c.skills.slice(0, 4).map((skill, index) => (
                        <span key={index} className="text-[9px] bg-slate-5 text-slate-600 border border-slate-850 px-2 py-0.5 rounded font-medium">
                          {skill}
                        </span>
                      ))}
                      {c.skills.length > 4 && (
                        <span className="text-[9px] bg-slate-5 text-slate-600 border border-slate-850 px-2 py-0.5 rounded font-medium">
                          +{c.skills.length - 4}
                        </span>
                      )}
                    </div>
                  )}
                </div>

                <div className="mt-5 pt-4 border-t border-slate-850 flex items-center justify-between gap-4">
                  <div className="flex items-center gap-2 text-slate-600">
                    <Clock className="h-4 w-4 text-indigo-650" />
                    <span className="text-[11px] font-bold text-slate-900">{c.interviewTimeLeft} Days Remaining</span>
                  </div>
                  
                  <div className="flex items-center gap-3">
                    <div className="text-right shrink-0">
                      <span className="text-[9px] text-slate-500 font-semibold block">Syllabus Done</span>
                      <span className="text-xs font-black text-slate-900">{trackCompletionPercentage}%</span>
                    </div>
                    
                    {!isActive ? (
                      <button
                        onClick={() => switchCareer(c.role)}
                        className="py-1.5 px-3 bg-white hover:bg-slate-5 border border-slate-850 text-xs font-bold text-slate-900 rounded-xl transition-all cursor-pointer shadow-sm"
                      >
                        Activate
                      </button>
                    ) : (
                      <div className="h-2 w-2 rounded-full bg-emerald-500 animate-ping" />
                    )}
                  </div>
                </div>
              </div>
            );
          })}
          
          {/* Prompt card to configure a second role */}
          {careers.length < 2 && (
            <div className="border border-dashed border-slate-850 bg-slate-5/40 rounded-2xl p-5 flex flex-col justify-between min-h-[220px] transition-all hover:bg-slate-5/80">
              <div>
                <div className="h-10 w-10 bg-indigo-550/10 rounded-xl flex items-center justify-center border border-indigo-550/15 mb-4">
                  <Sparkles className="h-5 w-5 text-indigo-600" />
                </div>
                <h4 className="text-sm font-black text-slate-900">Select Second Role</h4>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed font-semibold">
                  You can register a second role to study concurrently. Both roles will display on the dashboard, keeping your progress independent!
                </p>
              </div>
              <button
                onClick={() => navigate('/profile')}
                className="mt-6 w-fit py-2 px-3 bg-indigo-600/10 hover:bg-indigo-600/20 border border-indigo-600/15 text-xs font-black text-indigo-600 rounded-xl transition-all cursor-pointer"
              >
                + Add Second Role
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Progress Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          {
            label: 'Total Topics',
            value: totalTopics,
            icon: BookOpen,
            color: 'text-indigo-600 bg-indigo-500/10 border-indigo-500/15'
          },
          {
            label: 'Completed Topics',
            value: completedCount,
            icon: CheckSquare,
            color: 'text-emerald-600 bg-emerald-500/10 border-emerald-500/15'
          },
          {
            label: 'Total Interviews',
            value: dashboardData?.total_interviews || 0,
            icon: Clock,
            color: 'text-amber-600 bg-amber-500/10 border-amber-500/15'
          },
          {
            label: 'Average Interview Score',
            value: `${dashboardData?.average_interview_score || 0}%`,
            icon: TrendingUp,
            color: 'text-purple-650 bg-purple-500/10 border-purple-500/15'
          }
        ].map((card, i) => (
          <div key={i} className="bg-white border border-slate-850 rounded-2xl p-5 shadow-sm flex items-center justify-between">
            <div>
              <span className="text-[10px] text-slate-600 font-bold uppercase tracking-wider block">{card.label}</span>
              <span className="text-lg sm:text-2xl font-black text-slate-900 mt-1.5 block">{card.value}</span>
            </div>
            <div className={`p-3 rounded-xl border ${card.color}`}>
              <card.icon className="h-5 w-5" />
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Course Progress Dashboard Widget */}
        <div className="lg:col-span-8 space-y-6">
          <div className="bg-white border border-slate-850 rounded-3xl p-6 shadow-sm">
            <h3 className="text-base font-bold text-slate-900 mb-5 flex items-center gap-2">
              <BookOpen className="h-4.5 w-4.5 text-indigo-650" />
              Syllabus Study Pathway
            </h3>

            <div className="space-y-6">
              <div>
                <div className="flex justify-between items-center text-xs font-semibold text-slate-600 mb-2">
                  <span>Progress Status: {completedCount} / {totalTopics} Completed</span>
                  <span className="text-indigo-600 font-bold">{completionPercentage}%</span>
                </div>
                <div className="w-full bg-slate-800 h-2.5 rounded-full overflow-hidden">
                  <div 
                    className="bg-indigo-500 h-full rounded-full transition-all duration-500" 
                    style={{ width: `${completionPercentage}%` }}
                  />
                </div>
              </div>

              {nextTopicToLearn ? (
                <div className="bg-slate-5 border border-slate-850 p-5 rounded-2xl flex flex-col sm:flex-row justify-between sm:items-center gap-4">
                  <div className="min-w-0">
                    <span className="text-[9px] font-black uppercase tracking-wider text-indigo-600 bg-indigo-500/10 px-2.5 py-0.5 rounded">
                      Current Active Topic
                    </span>
                    <h4 className="text-sm font-extrabold text-slate-900 mt-2 truncate">{nextTopicToLearn}</h4>
                    <p className="text-xs text-slate-500 mt-1 line-clamp-1">Current topic from your roadmap</p>
                    
                    <p className="text-[10px] text-slate-500 font-semibold mt-2.5">
                        Continue your roadmap after completing this topic.
                     </p>
                  </div>
                  <button
                    onClick={() => navigate('/courses')}
                    className="py-2.5 px-4 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 hover:shadow-indigo-600/20 flex items-center justify-center gap-2 shrink-0 transition-all cursor-pointer"
                  >
                    <PlayCircle className="h-4.5 w-4.5" /> Continue Learning
                  </button>
                </div>
              ) : (
                <div className="text-center py-6 bg-slate-5 border border-dashed border-slate-850 rounded-2xl">
                  <p className="text-slate-600 text-xs">🎉 Congratulations! You have completed all syllabus topics for this roadmap.</p>
                </div>
              )}
            </div>
          </div>

          {/* Daily Goals */}
          <div className="bg-white border border-slate-850 rounded-3xl p-6 shadow-sm">
            <h3 className="text-base font-bold text-slate-900 mb-4 flex items-center gap-2">
              <CheckSquare className="h-4.5 w-4.5 text-indigo-650" />
              Daily Study Targets
            </h3>
            <div className="divide-y divide-slate-850">
              {dailyGoals.map(goal => (
                <div key={goal.id} className="py-3 flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className={`h-4.5 w-4.5 rounded-md flex items-center justify-center border ${
                      goal.done 
                        ? 'bg-indigo-600 border-indigo-600 text-white' 
                        : 'border-slate-850 bg-white'
                    }`}>
                      {goal.done && <span className="text-[10px] font-black">✓</span>}
                    </div>
                    <span className={`text-xs font-semibold ${goal.done ? 'text-slate-500 line-through' : 'text-slate-900'}`}>
                      {goal.text}
                    </span>
                  </div>
                  <span className={`text-[9px] font-bold px-2 py-0.5 rounded ${
                    goal.done ? 'bg-slate-5 text-slate-500' : 'bg-indigo-500/10 text-indigo-600'
                  }`}>
                    {goal.done ? 'Completed' : 'Pending'}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Sidebar Recommendation Widget */}
        <div className="lg:col-span-4 space-y-6">
          <div className="bg-white border border-slate-850 rounded-3xl p-6 shadow-sm relative overflow-hidden">
            <div className="absolute top-0 right-0 w-24 h-24 bg-indigo-600/5 rounded-full blur-2xl pointer-events-none" />
            
            <h3 className="text-base font-bold text-slate-900 mb-4 flex items-center gap-2">
              <Sparkles className="h-4.5 w-4.5 text-indigo-650" />
              AI Recommendation Widget
            </h3>

            <div className="space-y-4">
              <div className="bg-slate-5 border border-slate-850 p-4 rounded-2xl">
                <span className="text-[9px] font-bold text-indigo-600 uppercase tracking-wider block">Recommended Topic</span>
                <span className="text-xs font-bold text-slate-900 mt-1.5 block leading-snug">{aiRec.topic}</span>
              </div>

              <div className="bg-slate-5 border border-slate-850 p-4 rounded-2xl">
                <span className="text-[9px] font-bold text-amber-600 uppercase tracking-wider block">Identified Weak Areas</span>
                <span className="text-xs font-bold text-slate-900 mt-1.5 block leading-snug">{aiRec.weakArea}</span>
              </div>

              <div className="bg-slate-5 border border-slate-850 p-4 rounded-2xl">
                <span className="text-[9px] font-bold text-slate-600 uppercase tracking-wider block">Suggested Learning Plan</span>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">{aiRec.plan}</p>
              </div>
            </div>
          </div>

          <div className="bg-white border border-slate-850 rounded-3xl p-6 shadow-sm flex flex-col justify-between">
            <div>
              <h3 className="text-base font-bold text-slate-900 mb-2 flex items-center gap-2">
                <ClipboardList className="h-4.5 w-4.5 text-indigo-650" />
                Quick Mock Test
              </h3>
              <p className="text-xs text-slate-500 leading-relaxed mb-4">
                Test your pacing and response style. Speak directly into your mic to review communication, technical accuracy, and speech confidence.
              </p>
            </div>
            <button
              onClick={() => navigate('/interviews')}
              className="w-full py-3 px-4 bg-white hover:bg-slate-5 border border-slate-850 text-xs font-bold text-slate-900 rounded-xl transition-all cursor-pointer shadow-sm"
            >
              Start AI Mock Interview
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
export default Dashboard;
