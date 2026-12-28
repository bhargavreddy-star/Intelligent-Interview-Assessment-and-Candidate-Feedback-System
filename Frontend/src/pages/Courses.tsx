import React, { useState, useEffect, useRef } from 'react';
import { 
  BookOpen, ChevronRight, CheckCircle2, AlertTriangle, 
  Notebook, Save, Play 
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { VideoPlayerModal } from '../components/VideoPlayerModal';
import { api } from '../services/api';

const COURSE_POLL_INTERVAL_MS = 6000;

export const Courses: React.FC = () => {
  const { user, career, completedTopics, completeTopic } = useApp();

  // Selected state
  const [modules, setModules] = useState<any[]>([]);
  const [courseStatus, setCourseStatus] = useState<'loading' | 'pending' | 'generating' | 'completed' | 'failed' | 'not_started'>('loading');
  const [courseError, setCourseError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  const isMountedRef = useRef(true);
  const pollTimeoutRef = useRef<number | null>(null);
  const pollingInFlightRef = useRef(false);

  const clearScheduledPoll = () => {
    if (pollTimeoutRef.current !== null) {
      window.clearTimeout(pollTimeoutRef.current);
      pollTimeoutRef.current = null;
    }
  };

  const pollCourseStatus = async () => {
    if (!isMountedRef.current || pollingInFlightRef.current) {
      return;
    }

    pollingInFlightRef.current = true;
    try {
      const statusRes = await api.getCourseStatus();
      if (!isMountedRef.current) return;

      if (statusRes.status === 'completed' && statusRes.has_course) {
        const courseRes: any = await api.getCourse();
        if (!isMountedRef.current) return;
        if (courseRes.success && Array.isArray(courseRes.modules) && courseRes.modules.length > 0) {
          setModules(courseRes.modules);
          setCourseError(null);
          setCourseStatus('completed');
          clearScheduledPoll();
          return;
        }
      }

      if (statusRes.status === 'failed') {
        setCourseError(statusRes.error || 'Course generation failed. Please try again.');
        setCourseStatus('failed');
        clearScheduledPoll();
        return;
      }

      if (statusRes.status === 'pending' || statusRes.status === 'generating') {
        setCourseError(null);
        setCourseStatus(statusRes.status);
        clearScheduledPoll();
        pollTimeoutRef.current = window.setTimeout(() => {
          void pollCourseStatus();
        }, COURSE_POLL_INTERVAL_MS);
        return;
      }

      setCourseStatus(statusRes.status || 'not_started');
      clearScheduledPoll();
    } catch (err: any) {
      console.error('Course status check failed:', err);
      if (!isMountedRef.current) return;
      clearScheduledPoll();
      pollTimeoutRef.current = window.setTimeout(() => {
        void pollCourseStatus();
      }, COURSE_POLL_INTERVAL_MS);
    } finally {
      pollingInFlightRef.current = false;
    }
  };

  useEffect(() => {
    isMountedRef.current = true;

    const loadCourse = async () => {
      try {
        const res: any = await api.getCourse();
        console.log("COURSE RESPONSE =", res);

        if (!isMountedRef.current) return;

        if (res.success && Array.isArray(res.modules) && res.modules.length > 0) {
          setModules(res.modules);
          setCourseStatus('completed');
          return;
        }
      } catch (err) {
        console.error(
          "Course loading failed:",
          err
        );
      }

      if (isMountedRef.current) {
        await pollCourseStatus();
      }
    };

    void loadCourse();

    return () => {
      isMountedRef.current = false;
      clearScheduledPoll();
    };
  }, []);

  const handleRetryCourse = async () => {
    const token = localStorage.getItem('ai_access_token');
    let tokenEmail = '';
    if (token && token.split('.').length === 3) {
      try {
        const base64Url = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
        const padded = base64Url.padEnd(base64Url.length + ((4 - (base64Url.length % 4)) % 4), '=');
        const payload = JSON.parse(atob(padded));
        if (typeof payload?.email === 'string') {
          tokenEmail = payload.email.trim().toLowerCase();
        }
      } catch {
        tokenEmail = '';
      }
    }
    const storedUser = localStorage.getItem('ai_user');
    const storedCareer = localStorage.getItem('ai_career');
    const userEmail = tokenEmail || user?.email || (storedUser ? JSON.parse(storedUser).email : '');
    const targetRole = career?.role || (storedCareer ? JSON.parse(storedCareer).role : '');

    if (!userEmail || !targetRole) {
      setCourseError('Please select a career track first.');
      return;
    }

    setRetrying(true);
    setCourseError(null);
    clearScheduledPoll();
    try {
      const startRes = await api.generateCourse(userEmail, targetRole, true);
      if (!isMountedRef.current) return;
      if (startRes.success) {
        setCourseStatus(startRes.status || 'pending');
        pollTimeoutRef.current = window.setTimeout(() => {
          void pollCourseStatus();
        }, COURSE_POLL_INTERVAL_MS);
      } else {
        setCourseStatus('failed');
        setCourseError(startRes.message || 'Failed to restart course generation.');
      }
    } catch (err: any) {
      if (!isMountedRef.current) return;
      setCourseStatus('failed');
      setCourseError(err?.message || 'Failed to restart course generation.');
    } finally {
      if (isMountedRef.current) {
        setRetrying(false);
      }
    }
  };
  const [selectedModuleIdx, setSelectedModuleIdx] = useState(0);
  const [selectedTopicIdx, setSelectedTopicIdx] = useState(0);
  
  // App views
  const [viewMode, setViewMode] = useState<'content' | 'quiz' | 'quiz-results'>('content');
  
  // Notes states
  const [notesText, setNotesText] = useState('');
  const [isNotesSaved, setIsNotesSaved] = useState(false);

  // Quiz states
  const [quizAnswers, setQuizAnswers] = useState<Record<number, number>>({});
  const [currentQuizQuestionIdx, setCurrentQuizQuestionIdx] = useState(0);
  const [quizScore, setQuizScore] = useState(0);
  const [quizPassed, setQuizPassed] = useState(false);
  const [videoModalOpen, setVideoModalOpen] = useState(false);
  const [weakAreas, setWeakAreas] = useState<string[]>([]);

  // Safe checks
  const activeModule =
    modules.length > 0
      ? modules[selectedModuleIdx] || modules[0]
      : null;

  const activeTopic =
    activeModule?.topics
      ? activeModule.topics[selectedTopicIdx] ||
        activeModule.topics[0]
      : null;

  const handleSelectTopic = (modIdx: number, topIdx: number) => {
    setSelectedModuleIdx(modIdx);
    setSelectedTopicIdx(topIdx);
    setViewMode('content');
    setQuizAnswers({});
    setCurrentQuizQuestionIdx(0);
    setIsNotesSaved(false);
    
    // Load existing notes for this topic from localStorage if any
    const savedNotes = localStorage.getItem(`notes_${modules[modIdx].topics[topIdx].id}`);
    setNotesText(savedNotes || '');
  };

  const handleSaveNotes = () => {
    if (activeTopic) {
      localStorage.setItem(`notes_${activeTopic.id}`, notesText);
      setIsNotesSaved(true);
      setTimeout(() => setIsNotesSaved(false), 2000);
    }
  };

  const handleStartQuiz = () => {
    setViewMode('quiz');
    setQuizAnswers({});
    setCurrentQuizQuestionIdx(0);
  };

  const handleSelectQuizAnswer = (qIdx: number, optionIdx: number) => {
    setQuizAnswers(prev => ({ ...prev, [qIdx]: optionIdx }));
  };

  const handleSubmitQuiz = async () => {
    if (!activeTopic) return;
    let correct = 0;
    activeTopic.quiz.forEach((q: any, idx: number) => {
      if (quizAnswers[idx] === q.correctAnswer) {
        correct++;
      }
    });
    
    const percentage = Math.round((correct / activeTopic.quiz.length) * 100);
    setQuizScore(percentage);
    
    const score = Math.round((correct / activeTopic.quiz.length) * 10);
    const storedUser = localStorage.getItem('ai_user');
    const userEmail = storedUser ? JSON.parse(storedUser).email : '';
    
    setWeakAreas([]);
    if (userEmail) {
      try {
        const res = await api.submitTopicAssessment(userEmail, activeTopic.title, score);
        if (res.success && res.weak_areas) {
          setWeakAreas(res.weak_areas);
        }
      } catch (err) {
        console.warn('Backend quiz assessment submission skipped or failed:', err);
      }
    }
    
    if (percentage >= 80) {
      setQuizPassed(true);
      await completeTopic(activeTopic.id); // Add XP, save completed state
    } else {
      setQuizPassed(false);
    }
    setViewMode('quiz-results');
  };

  if (modules.length === 0) {

    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center max-w-md space-y-3 p-6">
          {courseStatus === 'pending' || courseStatus === 'generating' ? (
            <>
              <h2 className="text-xl font-bold text-slate-900">
                Your personalized course is being generated.
              </h2>
              <p className="text-xs text-slate-700">
                You can continue using the application.
              </p>
            </>
          ) : courseStatus === 'failed' ? (
            <>
              <h2 className="text-xl font-bold text-rose-600">
                Course Generation Failed
              </h2>
              <p className="text-xs text-slate-700">
                {courseError || 'Unable to generate your personalized course right now.'}
              </p>
              <button
                onClick={() => void handleRetryCourse()}
                disabled={retrying}
                className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl transition-all disabled:opacity-50 cursor-pointer"
              >
                {retrying ? 'Retrying...' : 'Retry Course Generation'}
              </button>
            </>
          ) : courseStatus === 'not_started' ? (
            <h2 className="text-xl font-bold text-slate-900">
              No active course found yet.
            </h2>
          ) : (
            <h2 className="text-xl font-bold">
              Loading Course...
            </h2>
          )}
        </div>
      </div>
    );

  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start h-[calc(100vh-8rem)]">
      {/* Left Sidebar: Modules & Topics */}
      <div className="lg:col-span-4 bg-white border border-slate-200 rounded-3xl p-5 shadow-sm h-full overflow-y-auto space-y-4">
        <h3 className="text-sm font-black text-slate-900 flex items-center gap-2 mb-3">
          <BookOpen className="h-4.5 w-4.5 text-indigo-700" />
          Roadmap Modules
        </h3>
        
        <div className="space-y-4">
          {modules?.map((mod, modIdx) => (
            <div key={mod.id} className="space-y-2">
              <h4 className="text-[10px] font-bold text-indigo-600 uppercase tracking-widest px-2.5">
                {mod.title}
              </h4>
              <div className="space-y-1">
                {mod.topics?.map((topic: any, topIdx: number) => {
                  const isActive = selectedModuleIdx === modIdx && selectedTopicIdx === topIdx;
                  const isCompleted = completedTopics.includes(topic.id);
                  return (
                    <button
                      key={topic.id}
                      onClick={() => handleSelectTopic(modIdx, topIdx)}
                      className={`w-full text-left p-3 rounded-2xl flex items-center justify-between text-xs font-semibold border transition-all cursor-pointer ${
                        isActive
                          ? 'bg-indigo-600 border-indigo-500 text-white shadow-lg shadow-indigo-600/10'
                          : 'bg-white border-slate-200 hover:bg-slate-50 text-slate-700'
                      }`}
                    >
                      <span className="truncate pr-2">{topic.title}</span>
                      {isCompleted && (
                        <CheckCircle2 className={`h-4 w-4 shrink-0 ${isActive ? 'text-white' : 'text-indigo-600'}`} />
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Main Content Area */}
      <div className="lg:col-span-8 bg-white border border-slate-200 rounded-3xl shadow-sm h-full flex flex-col overflow-hidden">
        {activeTopic ? (
          <>
            {/* View Mode: Text Content */}
            {viewMode === 'content' && (
              <div className="flex-1 flex flex-col overflow-hidden">
                <div className="p-6 border-b border-slate-200 flex justify-between items-center bg-slate-50/40">
                  <div>
                    <span className="text-[9px] font-black uppercase tracking-wider text-indigo-600 bg-indigo-500/10 px-2.5 py-0.5 rounded">
                      Syllabus Topic
                    </span>
                    <h2 className="text-base font-extrabold text-slate-900 mt-2">{activeTopic.title}</h2>
                  </div>
                  <button
                    onClick={handleStartQuiz}
                    className="py-2 px-4 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 transition-all flex items-center gap-1.5 cursor-pointer"
                  >
                    Take Topic Quiz <ChevronRight className="h-4 w-4" />
                  </button>
                </div>

                <div className="flex-1 overflow-y-auto p-6 space-y-6">
                  {/* Topic Description & Content */}
                  <div>
                    <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">Subject Material</h3>
                    <p className="text-xs text-slate-700 leading-relaxed font-normal">{activeTopic.description}</p>
                    <div className="bg-slate-50 border border-slate-200 p-5 rounded-2xl text-xs text-slate-700 leading-relaxed mt-4">
                      {activeTopic.content}
                    </div>
                  </div>

                  {/* Examples */}
                  <div>
                    <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-3">Implementation Examples</h3>
                    <div className="space-y-2">
                      {activeTopic.examples.map((example: string, eIdx: number) => (
                        <div key={eIdx} className="bg-slate-50 border border-slate-200 p-3.5 rounded-xl font-mono text-[11px] text-indigo-700 leading-normal flex items-start gap-2">
                          <span className="text-indigo-600 font-bold shrink-0">{eIdx + 1}.</span>
                          <span>{example}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* AI Notes */}
                  <div className="bg-indigo-500/5 border border-indigo-600/10 p-5 rounded-2xl">
                    <span className="text-[9px] font-bold text-indigo-600 uppercase tracking-widest block">AI Smart Notes</span>
                    <ul className="list-disc list-inside text-xs text-slate-700 space-y-1.5 mt-3 leading-relaxed">
                      {activeTopic.notes.map((note: string, nIdx: number) => (
                        <li key={nIdx}>{note}</li>
                      ))}
                    </ul>
                  </div>

                  {/* Student Scratch Notes */}
                  <div className="bg-slate-50 border border-slate-200 rounded-2xl p-5 space-y-3">
                    <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center gap-2">
                      <Notebook className="h-4 w-4 text-indigo-700" />
                      Topic Notes Scratchpad
                    </h3>
                    <textarea
                      placeholder="Write your study notes, solutions, and code reviews here..."
                      value={notesText}
                      onChange={e => setNotesText(e.target.value)}
                      rows={4}
                      className="w-full bg-white border border-slate-200 focus:border-indigo-600 text-xs text-slate-900 p-3.5 rounded-xl outline-none transition-colors resize-none placeholder:text-slate-700"
                    />
                    <div className="flex justify-end">
                      <button
                        onClick={handleSaveNotes}
                        className="py-2 px-4 bg-white hover:bg-slate-50 border border-slate-200 text-xs font-bold text-slate-900 rounded-xl flex items-center gap-1.5 transition-all cursor-pointer shadow-sm"
                      >
                        <Save className="h-4 w-4 text-indigo-700" />
                        {isNotesSaved ? 'Notes Saved!' : 'Save Notes'}
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* View Mode: Quiz Running */}
            {viewMode === 'quiz' && (
              <div className="flex-1 flex flex-col justify-between p-6">
                <div className="pb-4 border-b border-slate-200 mb-6 flex justify-between items-center">
                  <div>
                    <span className="text-[10px] font-bold text-indigo-600 bg-indigo-500/10 px-2 py-0.5 rounded">
                      Topic Quiz
                    </span>
                    <h3 className="text-sm font-bold text-slate-900 mt-1.5">{activeTopic.title} Evaluation</h3>
                  </div>
                  <button
                    onClick={() => setViewMode('content')}
                    className="text-xs text-slate-700 hover:text-slate-900 bg-slate-50 border border-slate-200 px-3 py-1.5 rounded-xl cursor-pointer"
                  >
                    Cancel Quiz
                  </button>
                </div>

                <div className="flex-1 max-w-xl mx-auto w-full flex flex-col justify-center space-y-6">
                  <div className="flex justify-between items-center text-[10px] font-bold text-slate-700">
                    <span>Question {currentQuizQuestionIdx + 1} of {activeTopic.quiz.length}</span>
                    <span>Progress: {Object.keys(quizAnswers).length} / {activeTopic.quiz.length} Answered</span>
                  </div>
                  
                  <div className="bg-slate-50 border border-slate-200 rounded-2xl p-5">
                    <h4 className="text-sm font-bold text-slate-900 leading-relaxed">
                      {activeTopic.quiz[currentQuizQuestionIdx].question}
                    </h4>
                  </div>

                  <div className="space-y-2">
                    {activeTopic.quiz[currentQuizQuestionIdx].options.map((opt: string, oIdx: number) => {
                      const isSelected = quizAnswers[currentQuizQuestionIdx] === oIdx;
                      return (
                        <button
                          key={oIdx}
                          onClick={() => handleSelectQuizAnswer(currentQuizQuestionIdx, oIdx)}
                          className={`w-full text-left p-3.5 text-xs font-semibold rounded-xl border transition-all flex items-center justify-between cursor-pointer ${
                            isSelected
                              ? 'bg-indigo-500/10 border-indigo-600/50 text-indigo-700'
                              : 'bg-white border-slate-200 hover:bg-slate-50 text-slate-700'
                          }`}
                        >
                          <span>{opt}</span>
                          {isSelected && <CheckCircle2 className="h-4 w-4 text-indigo-700" />}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div className="flex justify-between gap-4 mt-8 pt-4 border-t border-slate-200">
                  <button
                    onClick={() => setCurrentQuizQuestionIdx(prev => prev - 1)}
                    disabled={currentQuizQuestionIdx === 0}
                    className="px-4 py-2 bg-white hover:bg-slate-50 border border-slate-200 text-xs font-bold text-slate-900 rounded-xl transition-all disabled:opacity-60 cursor-pointer"
                  >
                    Previous
                  </button>

                  {currentQuizQuestionIdx === activeTopic.quiz.length - 1 ? (
                    <button
                      onClick={handleSubmitQuiz}
                      disabled={Object.keys(quizAnswers).length < activeTopic.quiz.length}
                      className="px-5 py-2 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 transition-all disabled:opacity-60 cursor-pointer"
                    >
                      Submit Quiz answers
                    </button>
                  ) : (
                    <button
                      onClick={() => setCurrentQuizQuestionIdx(prev => prev + 1)}
                      className="px-4 py-2 bg-white hover:bg-slate-50 border border-slate-200 text-xs font-bold text-slate-900 rounded-xl transition-all cursor-pointer"
                    >
                      Next
                    </button>
                  )}
                </div>
              </div>
            )}

            {/* View Mode: Quiz Results */}
            {viewMode === 'quiz-results' && (
              <div className="flex-1 flex flex-col items-center justify-center p-8 text-center max-w-md mx-auto">
                {quizPassed ? (
                  <>
                    <div className="h-16 w-16 bg-emerald-500/10 rounded-full flex items-center justify-center mb-6 border border-emerald-500/25">
                      <CheckCircle2 className="h-8 w-8 text-emerald-600" />
                    </div>
                    <span className="text-[10px] font-black uppercase tracking-widest text-emerald-600 bg-emerald-500/10 px-2.5 py-0.5 rounded">
                      Congratulations
                    </span>
                    <h3 className="text-xl font-extrabold text-slate-900 mt-3">Topic Evaluation Passed!</h3>
                    <p className="text-xs text-slate-700 mt-2 leading-relaxed">
                      You scored a perfect {quizScore}%. This topic has been marked as complete, and you have unlocked the next roadmap module track.
                    </p>
                    <button
                      onClick={() => setViewMode('content')}
                      className="w-full mt-6 py-3 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 transition-all cursor-pointer"
                    >
                      Unlock Next Topic
                    </button>
                  </>
                ) : (
                  <>
                    <div className="h-16 w-16 bg-rose-500/10 rounded-full flex items-center justify-center mb-6 border border-rose-500/25">
                      <AlertTriangle className="h-8 w-8 text-rose-600" />
                    </div>
                    <span className="text-[10px] font-black uppercase tracking-widest text-rose-600 bg-rose-500/10 px-2.5 py-0.5 rounded">
                      Needs Improvement
                    </span>
                    <h3 className="text-xl font-extrabold text-slate-900 mt-3">Syllabus Evaluation Failed</h3>
                    <p className="text-xs text-slate-700 mt-2 leading-relaxed">
                      You scored {quizScore}% (Passing score is 80%). The AI Coach recommends watching this visual tutorial video explaining the core concepts before re-attempting the quiz.
                    </p>

                    {weakAreas.length > 0 && (
                      <div className="bg-rose-500/5 border border-rose-600/10 p-4 rounded-2xl text-left mt-3 w-full">
                        <span className="text-[10px] font-bold text-rose-600 uppercase tracking-widest block">AI Focus Areas to Improve:</span>
                        <ul className="list-disc list-inside text-xs text-slate-700 mt-2 space-y-1.5 leading-relaxed">
                          {weakAreas.map((area, idx) => (
                            <li key={idx}>{area}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    <div className="grid grid-cols-2 gap-3 w-full mt-6">
                      <button
                        onClick={() => setVideoModalOpen(true)}
                        className="py-3 px-4 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center justify-center gap-1.5 transition-all cursor-pointer"
                      >
                        <Play className="h-3.5 w-3.5 fill-white text-white" /> Watch Video
                      </button>
                      <button
                        onClick={handleStartQuiz}
                        className="py-3 px-4 bg-white hover:bg-slate-50 border border-slate-200 text-xs font-bold text-slate-900 rounded-xl transition-all cursor-pointer shadow-sm"
                      >
                        Retry Quiz
                      </button>
                    </div>
                  </>
                )}
              </div>
            )}
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center text-center p-8">
            <BookOpen className="h-12 w-12 text-slate-700 mb-4 animate-bounce" />
            <p className="text-xs text-slate-700 font-semibold">No active topics found for this job level.</p>
          </div>
        )}
      </div>

      {activeTopic && (
        <VideoPlayerModal
          isOpen={videoModalOpen}
          onClose={() => setVideoModalOpen(false)}
          videoUrl={activeTopic.videoUrl}
          topicTitle={activeTopic.title}
        />
      )}
    </div>
  );
};
export default Courses;
