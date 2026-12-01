import React, { useEffect, useState } from "react";

import {
  Award,
  BarChart3,
  BookOpen,
  Brain,
  Briefcase,
  CheckCircle,
  Flame,
  Target,
  TrendingUp,
  Trophy,
  UserCheck,
} from "lucide-react";

import {
  ResponsiveContainer,
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  BarChart,
  Bar,
  LineChart,
  Line,
  Legend,
} from "recharts";

import { api } from "../services/api";

interface CareerAnalytics {

  role: string;

  description: string;

  interview_time: number;

}

interface AssessmentAnalytics {

  level: string;

  score: number;

}

interface CourseAnalytics {

  current_topic: any;

  completed_topics: any[];

  completed_count: number;

  total_topics: number;

  progress_percent: number;

  status: string;

  completed: boolean;

}

interface InterviewHistory {

  date: string;

  overall: number;

  technical: number;

  communication: number;

  confidence: number;

  problem_solving: number;

}

interface InterviewAnalytics {

  count: number;

  latest_score: number;

  average_score: number;

  highest_score: number;

  lowest_score: number;

  technical_average: number;

  communication_average: number;

  confidence_average: number;

  problem_solving_average: number;

  history: InterviewHistory[];

}

interface GamificationAnalytics {

  xp: number;

  readiness: number;

}

interface AnalyticsResponse {

  success: boolean;

  career: CareerAnalytics;

  assessment: AssessmentAnalytics;

  course: CourseAnalytics;

  interviews: InterviewAnalytics;

  gamification: GamificationAnalytics;

}

const Analytics: React.FC = () => {

  const [loading, setLoading] = useState(true);

  const [analytics, setAnalytics] =
    useState<AnalyticsResponse | null>(null);

  useEffect(() => {

    loadAnalytics();

  }, []);

  const loadAnalytics = async () => {

    try {

      const user = JSON.parse(localStorage.getItem("user") || "{}");

      console.log("================================");
      console.log("USER =", user);
      console.log("EMAIL =", user.email);
      console.log("================================");

      const response = await api.analyticsDashboard({
          user_email: user.email,
      }) as AnalyticsResponse;

      console.log("ANALYTICS RESPONSE =", response);

      setAnalytics(response);

    }

    catch (error) {

      console.error(error);

    }

    finally {

      setLoading(false);

    }

  };

  if (loading) {

    return (

      <div className="min-h-screen flex items-center justify-center bg-slate-50">

        <div className="text-xl font-semibold">

          Loading Analytics...

        </div>

      </div>

    );

  }

  if (!analytics) {

    return (

      <div className="min-h-screen flex items-center justify-center bg-slate-50">

        <div className="text-xl font-semibold text-red-600">

          Unable to load analytics.

        </div>

      </div>

    );

  }

  const interviewHistory =
    analytics.interviews.history;

  const skillData = [

    {

      name: "Technical",

      score:
        analytics.interviews.technical_average,

    },

    {

      name: "Communication",

      score:
        analytics.interviews.communication_average,

    },

    {

      name: "Confidence",

      score:
        analytics.interviews.confidence_average,

    },

    {

      name: "Problem Solving",

      score:
        analytics.interviews.problem_solving_average,

    },

  ];

  return (
<div className="min-h-screen bg-slate-50 p-6">

  <div className="max-w-7xl mx-auto space-y-8">

    {/* ========================= HEADER ========================= */}

    <div className="bg-white rounded-3xl shadow-sm border border-slate-200 p-8">

      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">

        <div>

          <div className="flex items-center gap-3 mb-3">

            <BarChart3 className="w-8 h-8 text-blue-600" />

            <h1 className="text-4xl font-bold text-slate-900">

              Analytics Dashboard

            </h1>

          </div>

          <p className="text-slate-600 text-lg">

            Track your interview preparation using real backend analytics.

          </p>

        </div>

        <div className="bg-blue-50 border border-blue-200 rounded-2xl px-6 py-5">

          <div className="flex items-center gap-3">

            <Briefcase className="w-7 h-7 text-blue-600" />

            <div>

              <p className="text-sm text-slate-500">

                Current Career

              </p>

              <h2 className="text-xl font-bold text-slate-900">

                {analytics.career.role}

              </h2>

            </div>

          </div>

        </div>

      </div>

    </div>

    {/* ========================= KPI CARDS ========================= */}

    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-6">

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <div className="flex justify-between items-center">

          <div>

            <p className="text-slate-500">

              Assessment Score

            </p>

            <h2 className="text-4xl font-bold text-slate-900 mt-3">

              {analytics.assessment.score}

            </h2>

            <p className="mt-3 text-blue-600 font-semibold">

              {analytics.assessment.level}

            </p>

          </div>

          <Award className="w-12 h-12 text-blue-600" />

        </div>

      </div>

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <div className="flex justify-between items-center">

          <div>

            <p className="text-slate-500">

              Interview Attempts

            </p>

            <h2 className="text-4xl font-bold text-slate-900 mt-3">

              {analytics.interviews.count}

            </h2>

            <p className="mt-3 text-green-600 font-semibold">

              Latest : {analytics.interviews.latest_score}

            </p>

          </div>

          <UserCheck className="w-12 h-12 text-green-600" />

        </div>

      </div>

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <div className="flex justify-between items-center">

          <div>

            <p className="text-slate-500">

              Average Interview

            </p>

            <h2 className="text-4xl font-bold text-slate-900 mt-3">

              {analytics.interviews.average_score}

            </h2>

            <p className="mt-3 text-orange-600 font-semibold">

              Highest : {analytics.interviews.highest_score}

            </p>

          </div>

          <TrendingUp className="w-12 h-12 text-orange-500" />

        </div>

      </div>

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <div className="flex justify-between items-center">

          <div>

            <p className="text-slate-500">

              Placement Readiness

            </p>

            <h2 className="text-4xl font-bold text-slate-900 mt-3">

              {analytics.gamification.readiness}%

            </h2>

            <p className="mt-3 text-purple-600 font-semibold">

              XP : {analytics.gamification.xp}

            </p>

          </div>

          <Flame className="w-12 h-12 text-purple-600" />

        </div>

      </div>

    </div>
        {/* ========================= CHARTS ========================= */}

    <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <div className="flex items-center gap-3 mb-6">

          <TrendingUp className="w-6 h-6 text-blue-600" />

          <h2 className="text-2xl font-bold text-slate-900">

            Interview Performance

          </h2>

        </div>

        <ResponsiveContainer width="100%" height={320}>

          <AreaChart data={interviewHistory}>

            <defs>

              <linearGradient id="overallGradient" x1="0" y1="0" x2="0" y2="1">

                <stop offset="5%" stopColor="#2563eb" stopOpacity={0.8} />

                <stop offset="95%" stopColor="#2563eb" stopOpacity={0.05} />

              </linearGradient>

            </defs>

            <CartesianGrid strokeDasharray="3 3" />

            <XAxis dataKey="date" />

            <YAxis />

            <Tooltip />

            <Area

              type="monotone"

              dataKey="overall"

              stroke="#2563eb"

              fill="url(#overallGradient)"

              strokeWidth={3}

            />

          </AreaChart>

        </ResponsiveContainer>

      </div>

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <div className="flex items-center gap-3 mb-6">

          <Brain className="w-6 h-6 text-purple-600" />

          <h2 className="text-2xl font-bold text-slate-900">

            Skill Analysis

          </h2>

        </div>

        <ResponsiveContainer width="100%" height={320}>

          <BarChart data={skillData}>

            <CartesianGrid strokeDasharray="3 3" />

            <XAxis dataKey="name" />

            <YAxis />

            <Tooltip />

            <Bar

              dataKey="score"

              radius={[10, 10, 0, 0]}

              fill="#8b5cf6"

            />

          </BarChart>

        </ResponsiveContainer>

      </div>

    </div>

    {/* ========================= COURSE ========================= */}

    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <div className="flex items-center gap-3 mb-5">

          <BookOpen className="w-6 h-6 text-green-600" />

          <h2 className="text-xl font-bold text-slate-900">

            Course Progress

          </h2>

        </div>

        <div className="space-y-5">

          <div>

            <div className="flex justify-between mb-2">

              <span className="text-slate-600">

                Completion

              </span>

              <span className="font-semibold">

                {analytics.course.progress_percent}%

              </span>

            </div>

            <div className="w-full bg-slate-200 rounded-full h-3">

              <div

                className="bg-green-600 h-3 rounded-full"

                style={{

                  width: `${analytics.course.progress_percent}%`

                }}

              />

            </div>

          </div>

          <div>

            <p className="text-slate-500">

              Current Topic

            </p>

            <h3 className="font-bold text-slate-900 mt-2">

              {

                analytics.course.current_topic

                  ? analytics.course.current_topic

                  : "Course Completed"

              }

            </h3>

          </div>

          <div>

            <p className="text-slate-500">

              Completed Topics

            </p>

            <h3 className="font-bold text-slate-900 mt-2">

              {analytics.course.completed_count} / {analytics.course.total_topics}

            </h3>

          </div>

        </div>

      </div>
            <div className="bg-white rounded-3xl shadow-sm border p-6">

        <div className="flex items-center gap-3 mb-5">

          <Target className="w-6 h-6 text-blue-600" />

          <h2 className="text-xl font-bold text-slate-900">

            Skill Summary

          </h2>

        </div>

        <div className="space-y-5">

          <div className="flex justify-between">

            <span className="text-slate-600">

              Technical

            </span>

            <span className="font-bold text-slate-900">

              {analytics.interviews.technical_average}

            </span>

          </div>

          <div className="flex justify-between">

            <span className="text-slate-600">

              Communication

            </span>

            <span className="font-bold text-slate-900">

              {analytics.interviews.communication_average}

            </span>

          </div>

          <div className="flex justify-between">

            <span className="text-slate-600">

              Confidence

            </span>

            <span className="font-bold text-slate-900">

              {analytics.interviews.confidence_average}

            </span>

          </div>

          <div className="flex justify-between">

            <span className="text-slate-600">

              Problem Solving

            </span>

            <span className="font-bold text-slate-900">

              {analytics.interviews.problem_solving_average}

            </span>

          </div>

        </div>

      </div>

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <div className="flex items-center gap-3 mb-5">

          <Trophy className="w-6 h-6 text-yellow-500" />

          <h2 className="text-xl font-bold text-slate-900">

            Career Details

          </h2>

        </div>

        <div className="space-y-5">

          <div>

            <p className="text-slate-500">

              Role

            </p>

            <h3 className="font-bold text-slate-900 mt-2">

              {analytics.career.role}

            </h3>

          </div>

          <div>

            <p className="text-slate-500">

              Interview Duration

            </p>

            <h3 className="font-bold text-slate-900 mt-2">

              {analytics.career.interview_time} Minutes

            </h3>

          </div>

          <div>

            <p className="text-slate-500">

              Description

            </p>

            <p className="text-slate-700 leading-7 mt-2">

              {analytics.career.description}

            </p>

          </div>

        </div>

      </div>

    </div>

    {/* ========================= READINESS ========================= */}

    <div className="bg-white rounded-3xl shadow-sm border p-6">

      <div className="flex items-center gap-3 mb-6">

        <CheckCircle className="w-6 h-6 text-green-600" />

        <h2 className="text-2xl font-bold text-slate-900">

          Placement Readiness

        </h2>

      </div>

      <ResponsiveContainer width="100%" height={300}>

        <LineChart
          data={[
            {
              week: "Current",
              score: analytics.gamification.readiness,
            },
          ]}
        >

          <CartesianGrid strokeDasharray="3 3" />

          <XAxis dataKey="week" />

          <YAxis domain={[0, 100]} />

          <Tooltip />

          <Legend />

          <Line

            type="monotone"

            dataKey="score"

            stroke="#16a34a"

            strokeWidth={4}

          />

        </LineChart>

      </ResponsiveContainer>

    </div>
        {/* ========================= OVERALL SUMMARY ========================= */}

    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-6">

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <h3 className="text-slate-500 text-sm">

          Highest Interview Score

        </h3>

        <p className="text-4xl font-bold text-green-600 mt-4">

          {analytics.interviews.highest_score}

        </p>

      </div>

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <h3 className="text-slate-500 text-sm">

          Lowest Interview Score

        </h3>

        <p className="text-4xl font-bold text-red-500 mt-4">

          {analytics.interviews.lowest_score}

        </p>

      </div>

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <h3 className="text-slate-500 text-sm">

          Current Level

        </h3>

        <p className="text-4xl font-bold text-blue-600 mt-4">

          {analytics.assessment.level}

        </p>

      </div>

      <div className="bg-white rounded-3xl shadow-sm border p-6">

        <h3 className="text-slate-500 text-sm">

          Total XP

        </h3>

        <p className="text-4xl font-bold text-purple-600 mt-4">

          {analytics.gamification.xp}

        </p>

      </div>

    </div>

    {/* ========================= FOOTER ========================= */}

    <div className="bg-gradient-to-r from-blue-600 to-indigo-700 rounded-3xl p-8 text-white">

      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">

        <div>

          <h2 className="text-3xl font-bold">

            Keep Improving 🚀

          </h2>

          <p className="text-blue-100 mt-3 leading-7 max-w-3xl">

            Your analytics are generated completely from your real assessment,

            interview performance, and learning progress stored in the backend.

            Continue attending interviews and completing topics to improve your

            placement readiness.

          </p>

        </div>

        <div className="bg-white/10 backdrop-blur rounded-2xl p-6">

          <div className="text-center">

            <p className="text-blue-100">

              Placement Readiness

            </p>

            <h2 className="text-5xl font-bold mt-3">

              {analytics.gamification.readiness}%

            </h2>

          </div>

        </div>

      </div>

    </div>

  </div>

</div>

);

};

export default Analytics;