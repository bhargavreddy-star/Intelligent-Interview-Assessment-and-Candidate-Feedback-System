const rawApiBaseUrl = import.meta.env.VITE_API_BASE_URL;
const API_BASE_URL =
  typeof rawApiBaseUrl === 'string' && rawApiBaseUrl.trim()
    ? rawApiBaseUrl.trim().replace(/\/+$/, '')
    : 'http://localhost:8000';

function getHeaders() {

  const rawToken =
    localStorage.getItem(
      "ai_access_token"
    );
  const token = rawToken ? rawToken.trim() : '';

  return {
    "Content-Type":
      "application/json",

    ...(token ? {
      Authorization:
        `Bearer ${token}`
    } : {})
  };
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const url = `${API_BASE_URL}${path}`;

  const response = await fetch(url, {
    ...options,
    headers: {
      ...getHeaders(),
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    const errText = await response.text();
    let errMsg = `Request failed with status ${response.status}`;

    try {
      const parsed = JSON.parse(errText);
      errMsg = parsed.detail || parsed.message || errMsg;
    } catch {
      // Keep fallback
    }

    throw new Error(errMsg);
  }

  return response.json() as Promise<T>;
}

let submitAssessmentInFlight: Promise<{ success: boolean; level: string; score: number }> | null = null;
let submitAssessmentInFlightKey: string | null = null;

export const api = {
  // Authentication
  signup: async (
    name: string,
    email: string,
    mobile: string,
    password: string
  ) => {

    return request<{
      success: boolean;
      message: string;
    }>('/auth/signup', {

      method: 'POST',

      body: JSON.stringify({
        name,
        email,
        mobile,
        password,
      }),

    });
  },

  login: async (
    username: string,
    password: string
  ) => {

    return request<{
      success: boolean;
      token?: string;
      user?: any;
      message?: string;
    }>('/auth/login', {

      method: 'POST',

      body: JSON.stringify({
        username,
        password
      }),

    });
  },

  analyticsDashboard: async (data: { user_email: string }) => {

    return request("/analytics/dashboard", {

      method: "POST",

      body: JSON.stringify(data),

    });

  },

  // Career Selection
  saveCareer: async (userEmail: string, jobRole: string, description: string, interviewTime: string) => {
    return request<{ success: boolean; message: string }>('/career/save', {
      method: 'POST',
      body: JSON.stringify({
        user_email: userEmail,
        job_role: jobRole,
        description,
        interview_time: interviewTime,
      }),
    });
  },

  // Assessment
  submitAssessment: async (userEmail: string, score: number, level: string) => {
    const payloadKey = `${userEmail.trim().toLowerCase()}::${score}::${level}`;
    if (submitAssessmentInFlight && submitAssessmentInFlightKey === payloadKey) {
      return submitAssessmentInFlight;
    }

    const activePromise = request<{ success: boolean; level: string; score: number }>('/assessment/submit', {
      method: 'POST',
      body: JSON.stringify({
        user_email: userEmail,
        score,
        level
      }),
    }).finally(() => {
      if (submitAssessmentInFlight === activePromise) {
        submitAssessmentInFlight = null;
        submitAssessmentInFlightKey = null;
      }
    });

    submitAssessmentInFlight = activePromise;
    submitAssessmentInFlightKey = payloadKey;
    return activePromise;
  },

  // Dashboard Sync
  getDashboard: async () => {

    return request<{
      success: boolean;
      role: string;
      description: string;
      interview_time: string;
      level: string;
      score: number;
      completed_topics: string[];
      completed_count: number;
      total_topics: number;
      progress_percent: number;
      next_topic: string | null;
      status: string;
      weak_areas: string[];
      recommended_topic: string | null;
    }>(
      "/dashboard/"
    );
  },

  // Course Dynamic Generation
  generateCourse: async (userEmail: string, role: string, forceRetry = false) => {
    return request<{
      success: boolean;
      job_id?: string | null;
      role?: string;
      status?: 'pending' | 'generating' | 'completed' | 'failed';
      modules?: any[];
      topics?: string[];
      message?: string;
    }>('/course/generate', {
      method: 'POST',
      body: JSON.stringify({
        ...(userEmail && userEmail.trim() ? { user_email: userEmail.trim() } : {}),
        role,
        ...(forceRetry ? { force_retry: true } : {}),
      }),
    });
  },

  getCourseStatus: async () => {
    return request<{
      success: boolean;
      status: 'pending' | 'generating' | 'completed' | 'failed' | 'not_started';
      role?: string;
      job_id?: string | null;
      error?: string | null;
      has_course: boolean;
    }>('/course/status', {
      method: 'GET',
    });
  },

  getCourse() {
    return request(
      "/course/user",
      {
        method: "GET"
      }
    );

  },

  getTopicContent: async (topic: string) => {

    return request(
      '/course/topic-content',
      {
        method: 'POST',
        body: JSON.stringify({
          topic
        })
      }
    );

  },

  generateAssessment: async (
    role: string,
    description: string
  ) => {

    return request<{
      success: boolean;
      questions: any[];
    }>('/assessment/generate', {
      method: 'POST',
      body: JSON.stringify({
        role,
        description
      }),
    });
  },

  // Progress Management
  startProgress: async (userEmail: string, role: string) => {
    return request<{
      success: boolean;
      current_topic: string;
      completed_topics: string[];
      progress_percent: number;
    }>('/progress/start', {
      method: 'POST',
      body: JSON.stringify({
        user_email: userEmail,
        role,
      }),
    });
  },

  getProgressCurrent: async (email: string) => {
    return request<{
      success: boolean;
      current_topic: string | null;
      completed_topics: string[];
      completed_count: number;
      total_topics: number;
      progress_percent: number;
      status: string;
    }>(`/progress/current/${email}`);
  },

  completeProgress: async (userEmail: string, topicId?: string) => {
    return request<{
      success: boolean;
      message: string;
      next_topic?: string;
      completed_topics: string[];
      completed_count: number;
      total_topics: number;
      progress_percent: number;
    }>('/progress/complete', {
      method: 'POST',
      body: JSON.stringify({
        user_email: userEmail,
        topic_id: topicId,
      }),
    });
  },

  // Topic Assessment Evaluation
  submitTopicAssessment: async (userEmail: string, topic: string, score: number) => {
    return request<{
      success: boolean;
      percentage: number;
      status: 'Pass' | 'Fail';
      weak_areas: string[];
    }>('/topic-assessment/submit', {
      method: 'POST',
      body: JSON.stringify({
        user_email: userEmail,
        topic,
        score,
      }),
    });
  },

  // Interview Simulation
  startInterview: async () => {

    return request<{

      success: boolean;

      interview_id: string;

      question: string;

      role: string;

      level: string;

    }>("/interview/start", {

      method: "POST",

      body: JSON.stringify({})

    });

  },

  submitInterviewAnswer: async (

      interviewId: string,

      answer: string

  ) => {

      return request<{

          success: boolean;

          completed: boolean;

          question?: string;

          question_number?: number;

          score: number;

          feedback: string;

      }>("/interview/answer", {

          method: "POST",

          body: JSON.stringify({

              interview_id: interviewId,

              answer

          })

      });

  },

  // Analytics Dashboard
  getAnalytics: async (userEmail: string) => {
    return request<{
      success: boolean;
      level: string;
      assessment_score: number;
      current_topic: string | null;
      completed_topics: string[];
      completed_count: number;
      total_topics: number;
      progress_percent: number;
      status: string;
      course_completed: boolean;
      total_interviews: number;
      latest_interview_score: number;
      average_interview_score: number;
    }>('/analytics/dashboard', {
      method: 'POST',
      body: JSON.stringify({
        user_email: userEmail,
      }),
    });
  },

  forgotPassword: async (email: string) => {
    return request<{
      success: boolean;
      message: string;
    }>("/forgot-password/send-otp", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },

  verifyOtp: async (
    email: string,
    otp: string
  ) => {
    return request<{
      success: boolean;
      message: string;
    }>("/forgot-password/verify-otp", {
      method: "POST",
      body: JSON.stringify({
        email,
        otp,
      }),
    });
  },

  resetPassword: async (
    email: string,
    newPassword: string
  ) => {
    return request<{
      success: boolean;
      message: string;
    }>("/forgot-password/reset", {
      method: "POST",
      body: JSON.stringify({
        email,
        new_password: newPassword,
      }),
    });
  },

  // ======================================
  // GET PROFILE
  // ======================================

  getProfile: async () => {

    return request<{

      success: boolean;

      name: string;

      email: string;

      phone: string;

      profile_pic: string;

      created_at: string;

      level: string;

      career: string;

      career_description: string;

      interview_time: number;

      days_left: number;

      assessment_score: number;

    }>("/profile/", {

      method: "GET",

    });

  },

  // ======================================
  // UPDATE PROFILE
  // ======================================

  updateProfile: async (data: {

    name: string;

    phone: string;

    profile_pic: string;

  }) => {

    return request<{

      success: boolean;

      message: string;

    }>("/profile/update", {

      method: "PUT",

      body: JSON.stringify(data),

    });

  },
};