import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { Timer, ArrowLeft, ArrowRight, ClipboardCheck, Award, CheckCircle2 } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { api } from '../services/api';

const ASSESSMENT_DURATION_SECONDS = 300; // 5 minutes

export const AssessmentTest: React.FC = () => {
  const { user, updateLevel, setAssessmentCompleted, career } = useApp();
  const navigate = useNavigate();

  const [currentIdx, setCurrentIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [timeLeft, setTimeLeft] = useState(ASSESSMENT_DURATION_SECONDS);
  const [testSubmitted, setTestSubmitted] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isContinuing, setIsContinuing] = useState(false);
  const [questions, setQuestions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [finalLevel, setFinalLevel] = useState<'Beginner' | 'Intermediate' | 'Advanced'>('Beginner');
  const [selectedPackage, setSelectedPackage] = useState< 'Beginner' | 'Intermediate' | 'Advanced' | null >(null);

  const isMountedRef = useRef(true);
  const activeLoadKeyRef = useRef<string | null>(null);
  const submittingRef = useRef(false);
  const continuingRef = useRef(false);
  const autoSubmittedOnTimeoutRef = useRef(false);
  const submittedToServerRef = useRef(false);
  const lastSubmittedRef = useRef<{ score: number; level: 'Beginner' | 'Intermediate' | 'Advanced' } | null>(null);
  const handleSubmitRef = useRef<() => Promise<void>>(async () => {});

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  const loadQuestions = async (forceRetry = false) => {
    const role =
      localStorage.getItem(
        'assessment_role'
      ) || '';

    const description =
      localStorage.getItem(
        'assessment_description'
      ) || '';

    const requestKey = `${role}::${description}`;
    if (!forceRetry && activeLoadKeyRef.current === requestKey) {
      return;
    }
    activeLoadKeyRef.current = requestKey;

    if (forceRetry) {
      setLoading(true);
      setLoadError(null);
      setSubmitError(null);
      setQuestions([]);
      setTimeLeft(ASSESSMENT_DURATION_SECONDS);
      autoSubmittedOnTimeoutRef.current = false;
      submittedToServerRef.current = false;
      lastSubmittedRef.current = null;
    }

    try {
      console.log(
        "Assessment Role:",
        role
      );

      console.log(
        "Assessment Description:",
        description
      );

      const res =
        await api.generateAssessment(
          role,
          description
        );

      console.log(
        "Assessment API Response:",
        res
      );

      if (!isMountedRef.current) {
        return;
      }

      if (
        res.success &&
        Array.isArray(res.questions) &&
        res.questions.length === 10
      ) {
        const formatted =
          res.questions.map(
            (q: any) => ({

              question: q.question,

              options: q.options,

              type: q.category,

              correctAnswer:
                q.answer === "A" ? 0 :
                q.answer === "B" ? 1 :
                q.answer === "C" ? 2 :
                q.answer === "D" ? 3 : 0

            })
          );

        console.log(
          "Formatted Questions:",
          formatted
        );

        setLoadError(null);
        setTimeLeft(ASSESSMENT_DURATION_SECONDS);
        setQuestions(formatted);
      } else {
        setQuestions([]);
        setLoadError('Failed to load assessment questions.');
      }
    } catch (err: any) {
      console.error(err);
      if (isMountedRef.current) {
        setQuestions([]);
        setLoadError(err?.message || 'Failed to load assessment questions.');
      }
    } finally {
      if (isMountedRef.current) {
        setLoading(false);
      }
    }
  };

  useEffect(() => {
    void loadQuestions(false);
  }, []);

  // Start countdown timer only when 10 valid questions are loaded and not yet submitted
  useEffect(() => {
    if (
      loading ||
      testSubmitted ||
      Boolean(loadError) ||
      questions.length !== 10
    ) {
      return;
    }

    const timer = window.setInterval(() => {
      setTimeLeft(prev => (prev <= 1 ? 0 : prev - 1));
    }, 1000);

    return () => {
      window.clearInterval(timer);
    };
  }, [loading, testSubmitted, loadError, questions.length]);

  // Trigger automatic submission when countdown reaches 0 with ready questions
  useEffect(() => {
    if (
      timeLeft === 0 &&
      !loading &&
      !testSubmitted &&
      !loadError &&
      !submittingRef.current &&
      !autoSubmittedOnTimeoutRef.current &&
      questions.length === 10
    ) {
      autoSubmittedOnTimeoutRef.current = true;
      void handleSubmitRef.current();
    }
  }, [timeLeft, loading, testSubmitted, loadError, questions.length]);

  const handleSelectOption = (optionIndex: number) => {
    setAnswers(prev => ({
      ...prev,
      [currentIdx]: optionIndex
    }));
  };

  const handleNext = () => {
    if (currentIdx < questions.length - 1) {
      setCurrentIdx(prev => prev + 1);
    }
  };

  const handlePrev = () => {
    if (currentIdx > 0) {
      setCurrentIdx(prev => prev - 1);
    }
  };

  const handleSubmit = async () => {
    if (
      questions.length === 0 ||
      submittingRef.current ||
      testSubmitted
    ) {
      return;
    }

    submittingRef.current = true;
    setIsSubmitting(true);
    setSubmitError(null);

    try {
      let correctCount = 0;
      questions.forEach((q, idx) => {
        if (answers[idx] === q.correctAnswer) {
          correctCount++;
        }
      });

      const calculatedScore = Math.round((correctCount / questions.length) * 100);

      let assignedLevel: 'Beginner' | 'Intermediate' | 'Advanced' = 'Beginner';
      if (calculatedScore >= 90) {
        assignedLevel = 'Advanced';
      } else if (calculatedScore >= 60) {
        assignedLevel = 'Intermediate';
      } else {
        assignedLevel = 'Beginner';
      }

      setFinalLevel(assignedLevel);

      if (user?.email) {
        await api.submitAssessment(
          user.email,
          calculatedScore,
          assignedLevel
        );
        submittedToServerRef.current = true;
        console.log(
          "Assessment saved:",
          calculatedScore,
          assignedLevel
        );
      } else {
        submittedToServerRef.current = false;
      }

      lastSubmittedRef.current = {
        score: calculatedScore,
        level: assignedLevel,
      };
      setTestSubmitted(true);
    } catch (err: any) {
      console.error(
        "Assessment save failed:",
        err
      );
      if (isMountedRef.current) {
        setSubmitError(err?.message || 'Failed to save assessment. Please retry.');
      }
    } finally {
      submittingRef.current = false;
      if (isMountedRef.current) {
        setIsSubmitting(false);
      }
    }
  };

  handleSubmitRef.current = handleSubmit;

  const formatTime = (seconds: number) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs < 10 ? '0' : ''}${secs}`;
  };

  const activeQuestion =
    questions[currentIdx];

  const totalQuestions =
    questions.length;
  const progressPercent = Math.round(((Object.keys(answers).length) / totalQuestions) * 100);

  if (loading) {

    return (
      <div className="min-h-screen flex items-center justify-center">
        Loading AI Assessment...
      </div>
    );
  }

  console.log(
    "Questions State:",
    questions
  );

  if (!questions.length || loadError) {

    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="text-center space-y-4">
          <p className="text-sm font-semibold text-gray-800">
            {loadError || 'Failed to load assessment questions.'}
          </p>
          <button
            onClick={() => void loadQuestions(true)}
            className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl cursor-pointer"
          >
            Retry Assessment
          </button>
        </div>
      </div>
    );
  }

  if (testSubmitted) {

    return (

      <div className="min-h-screen flex items-center justify-center p-6 bg-slate-50">

        <div className="max-w-5xl w-full">

          <div className="text-center mb-8">

            <h2
              style={{
                color: "#111827",
                fontWeight: 900,
                fontSize: "32px"
              }}
            >
              Assessment Completed
            </h2>

            <p className="text-slate-500 mt-3">
              Based on your assessment, we have generated a recommended learning package.
              You are free to choose any package.
            </p>

          </div>

          <div className="grid md:grid-cols-3 gap-6">

            {[
              {
                name: "Beginner",
                desc: "Start from fundamentals and build strong foundations."
              },
              {
                name: "Intermediate",
                desc: "Focus on coding practice, projects and interview preparation."
              },
              {
                name: "Advanced",
                desc: "Advanced concepts, architecture and high-level interview mastery."
              }
            ].map((pkg) => {

              const recommended =
                pkg.name === finalLevel;

              return (

                <div
                  key={pkg.name}
                  onClick={() =>
                    setSelectedPackage(
                      pkg.name as
                      'Beginner' |
                      'Intermediate' |
                      'Advanced'
                    )
                  }
                  className={`cursor-pointer border rounded-3xl p-6 transition-all ${
                    selectedPackage === pkg.name
                      ? 'border-indigo-600 bg-cyan-50 shadow-lg'
                      : 'border-slate-200 bg-white'
                  }`}
                >

                  {recommended && (

                    <div className="mb-4 inline-flex px-3 py-1 rounded-full bg-cyan-100 text-cyan-800 text-xs font-bold">
                      ⭐ Recommended
                    </div>

                  )}

                  <h3 className="text-xl font-black text-black">
                    {pkg.name}
                  </h3>

                  <p className="text-sm text-gray-700 mt-3">
                    {pkg.desc}
                  </p>

                </div>
              );
            })}
          </div>

          <button
            disabled={!selectedPackage || isContinuing}
            onClick={async () => {
              if (!selectedPackage || continuingRef.current) return;
              continuingRef.current = true;
              setIsContinuing(true);
              try {
                const alreadySavedSameLevel =
                  submittedToServerRef.current &&
                  lastSubmittedRef.current?.level === selectedPackage;
                await updateLevel(
                  selectedPackage as
                  'Beginner' |
                  'Intermediate' |
                  'Advanced',
                  {
                    skipSubmit: alreadySavedSameLevel,
                    score: lastSubmittedRef.current?.score,
                  }
                );

                setAssessmentCompleted(true);

                navigate('/dashboard');
              } finally {
                continuingRef.current = false;
                if (isMountedRef.current) {
                  setIsContinuing(false);
                }
              }
            }}
            className="w-full mt-8 py-4 rounded-2xl bg-indigo-600 text-white font-bold disabled:opacity-50"
          >
            Continue with Selected Package
          </button>

        </div>

      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-slate-50 font-sans relative">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(6,182,212,0.08)_0%,transparent_60%)]" />

      <div className="max-w-2xl w-full bg-white border border-slate-850 rounded-3xl p-8 backdrop-blur-xl relative z-10 shadow-2xl">
        {/* Header metrics */}
        <div className="flex justify-between items-center pb-6 border-b border-slate-850 mb-6">
          <div className="flex items-center gap-2">
            <ClipboardCheck className="h-5 w-5 text-indigo-600" />
            <div>
              <h3 className="text-sm font-bold text-gray-900">Skill Assessment Test</h3>
              <p className="text-[10px] text-slate-600">{career?.role} Track Evaluation</p>
            </div>
          </div>

          <div className="flex items-center gap-2 bg-gray-100 border border-gray-300 px-3 py-1.5 rounded-xl text-gray-900">
            <Timer className="h-4 w-4 text-indigo-650" />
            <span className="text-xs font-black tracking-wider tabular-nums">{formatTime(timeLeft)}</span>
          </div>
        </div>

        {/* Progress bar */}
        <div className="mb-6">
          <div className="flex justify-between text-[10px] font-bold text-gray-700 mb-1.5">
            <span>Progress: {Object.keys(answers).length} of {totalQuestions} Answered</span>
            <span>{progressPercent}% Complete</span>
          </div>
          <div className="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
            <div 
              className="bg-indigo-500 h-full rounded-full transition-all duration-300"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </div>

        {/* Question Panel */}
        <div className="bg-gray-50 border border-gray-300 rounded-2xl p-6 mb-6 min-h-[180px] flex flex-col justify-between">
          <div>
            <div className="flex justify-between items-center mb-3">
              <span className="text-[9px] font-black uppercase tracking-widest text-indigo-600 bg-indigo-500/10 px-2 py-0.5 rounded">
                Question {currentIdx + 1} of {totalQuestions}
              </span>
              <span className="text-[9px] font-bold uppercase tracking-wider text-gray-700 bg-white border border-gray-300 px-2 py-0.5 rounded">
                {activeQuestion.type} Category
              </span>
            </div>
            <h4 className="text-sm font-semibold text-gray-900 leading-relaxed">{activeQuestion.question}</h4>
          </div>

          <div className="space-y-2.5 mt-6">
            {activeQuestion.options.map((option: string, oIdx: number) => {
              const isSelected = answers[currentIdx] === oIdx;
              return (
                <button
                  key={oIdx}
                  onClick={() => handleSelectOption(oIdx)}
                  className={`w-full text-left p-3.5 text-xs font-semibold rounded-xl border transition-all flex items-center justify-between cursor-pointer ${
                    isSelected
                      ? 'bg-indigo-500/10 border-indigo-600/50 text-indigo-600'
                      : 'bg-white border-gray-300 hover:bg-gray-50 text-gray-800'
                  }`}
                >
                  <span>{option}</span>
                  {isSelected && <CheckCircle2 className="h-4 w-4 text-indigo-650 shrink-0" />}
                </button>
              );
            })}
          </div>
        </div>

        {submitError && (
          <p className="text-xs font-semibold text-rose-600 mb-3 text-center">
            {submitError}
          </p>
        )}

        {/* Action Controls */}
        <div className="flex justify-between gap-4">
          <button
            onClick={handlePrev}
            disabled={currentIdx === 0}
            className="px-4 py-2.5 bg-white hover:bg-gray-50 border border-gray-300 text-xs font-bold text-gray-900 rounded-xl transition-all disabled:opacity-40 flex items-center gap-1.5 cursor-pointer"
          >
            <ArrowLeft className="h-4 w-4" /> Previous
          </button>

          {currentIdx === totalQuestions - 1 ? (
            <button
              onClick={handleSubmit}
              disabled={isSubmitting || testSubmitted || Object.keys(answers).length < totalQuestions}
              className="px-6 py-2.5 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center gap-1.5 transition-all disabled:opacity-40 cursor-pointer"
            >
              Submit Assessment <Award className="h-4 w-4" />
            </button>
          ) : (
            <button
              onClick={handleNext}
              className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center gap-1.5 transition-all cursor-pointer"
            >
              Next <ArrowRight className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
export default AssessmentTest;
