import { useEffect, useRef, useState } from "react";
import { api } from "../services/api";
import { useApp } from "../context/AppContext";
import {
  Play,
  Send,
  Clock,
  CheckCircle,
  Loader2,
  Camera,
  Mic,
  Trophy,
  Brain,
  MessageCircle,
  Target,
} from "lucide-react";

interface InterviewResult {
  overall_score: number;
  technical_score: number;
  communication_score: number;
  confidence_score: number;
  problem_solving_score: number;

  feedback: string;
  strengths: string[];
  weaknesses: string[];
  recommendation: string;
  next_steps: string[];

  duration: number;
}

export default function Interviews() {

  const { career } = useApp();

  const videoRef = useRef<HTMLVideoElement>(null);

  const streamRef = useRef<MediaStream | null>(null);

  const recognitionRef = useRef<any>(null);

  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const [loading, setLoading] = useState(false);

  const [startingInterview, setStartingInterview] = useState(false);

  const [interviewStarted, setInterviewStarted] = useState(false);

  const [interviewFinished, setInterviewFinished] = useState(false);

  const [questionNumber, setQuestionNumber] = useState(1);

  const [question, setQuestion] = useState("");

  const [answer, setAnswer] = useState("");

  const [feedback, setFeedback] = useState("");

  const [lastScore, setLastScore] = useState(0);

  const [timeLeft, setTimeLeft] = useState(300);

  const [isListening, setIsListening] = useState(false);

  const [cameraReady, setCameraReady] = useState(false);

  const [microphoneReady, setMicrophoneReady] = useState(false);

  const [interviewId, setInterviewId] = useState("");

  const [result, setResult] = useState<InterviewResult | null>(null);
    // ===========================
  // Camera
  // ===========================

  useEffect(() => {

    const initCamera = async () => {

      try {

        const stream = await navigator.mediaDevices.getUserMedia({

          video: true,

          audio: true

        });

        streamRef.current = stream;

        if (videoRef.current) {

          videoRef.current.srcObject = stream;

        }

        setCameraReady(true);

        setMicrophoneReady(true);

      }

      catch (err) {

        console.error(err);

      }

    };

    initCamera();

    return () => {

      if (streamRef.current) {

        streamRef.current.getTracks().forEach(track => track.stop());

      }

    };

  }, []);


  // ===========================
  // Speech Recognition
  // ===========================

  useEffect(() => {

    const SpeechRecognition =
      (window as any).SpeechRecognition ||
      (window as any).webkitSpeechRecognition;

    if (!SpeechRecognition) return;

    const recognition = new SpeechRecognition();

    recognition.continuous = true;

    recognition.interimResults = true;

    recognition.lang = "en-US";

    recognition.onresult = (event: any) => {

      let transcript = "";

      for (let i = event.resultIndex; i < event.results.length; i++) {

        transcript += event.results[i][0].transcript;

      }

      setAnswer(transcript);

    };

    recognition.onstart = () => {

      setIsListening(true);

    };

    recognition.onend = () => {

      setIsListening(false);

    };

    recognitionRef.current = recognition;

  }, []);


  const toggleListening = () => {

    if (!recognitionRef.current) return;

    if (isListening) {

      recognitionRef.current.stop();

    }

    else {

      recognitionRef.current.start();

    }

  };


  // ===========================
  // Timer
  // ===========================

  useEffect(() => {

    if (!interviewStarted) return;

    timerRef.current = setInterval(() => {

      setTimeLeft(prev => {

        if (prev <= 1) {

          clearInterval(timerRef.current!);

          return 0;

        }

        return prev - 1;

      });

    }, 1000);

    return () => {

      if (timerRef.current) {

        clearInterval(timerRef.current);

      }

    };

  }, [interviewStarted]);


  // ===========================
  // Start Interview
  // ===========================

  const startInterview = async () => {

    try {

      setStartingInterview(true);

      const res = await api.startInterview();

      if (!res.success) {

        alert("Unable to start interview.");

        return;

      }

      setInterviewId(res.interview_id);

      setQuestion(res.question);

      setQuestionNumber(1);

      setInterviewStarted(true);

      setInterviewFinished(false);

      setAnswer("");

      setFeedback("");

      setLastScore(0);

      setTimeLeft(300);

    }

    catch (err) {

      console.error(err);

    }

    finally {

      setStartingInterview(false);

    }

  };
    // ===========================
  // Submit Answer
  // ===========================

  const submitAnswer = async () => {

    if (!answer.trim()) {

      alert("Please answer the question.");

      return;

    }

    try {

      setLoading(true);

      const res: any = await api.submitInterviewAnswer(

        interviewId,

        answer

      );

      if (!res.success) {

        alert(res.message);

        return;

      }

      setLastScore(res.score);

      setFeedback(res.feedback);

      if (res.completed) {

        setResult({

          overall_score: res.overall_score,

          technical_score: res.technical_score,

          communication_score: res.communication_score,

          confidence_score: res.confidence_score,

          problem_solving_score: res.problem_solving_score,

          feedback: res.feedback,

          strengths: res.strengths,

          weaknesses: res.weaknesses,

          recommendation: res.recommendation,

          next_steps: res.next_steps,

          duration: res.duration

        });

        setInterviewFinished(true);

        setInterviewStarted(false);

        if (timerRef.current) {

          clearInterval(timerRef.current);

        }

        if (recognitionRef.current) {

          recognitionRef.current.stop();

        }

        return;

      }

      setTimeout(() => {

        setQuestion(res.question);

        setQuestionNumber(res.question_number);

        setAnswer("");

        setFeedback("");

        setLastScore(0);

      }, 2500);

    }

    catch (err) {

      console.error(err);

      alert("Unable to submit answer.");

    }

    finally {

      setLoading(false);

    }

  };


  // ===========================
  // Text To Speech
  // ===========================

  const speakQuestion = () => {

    if (!question) return;

    speechSynthesis.cancel();

    const speech = new SpeechSynthesisUtterance(question);

    speech.rate = 1;

    speech.pitch = 1;

    speech.lang = "en-US";

    speechSynthesis.speak(speech);

  };


  // ===========================
  // Format Time
  // ===========================

  const formatTime = (seconds: number) => {

    const mins = Math.floor(seconds / 60);

    const secs = seconds % 60;

    return `${mins.toString().padStart(2, "0")}:${secs
      .toString()
      .padStart(2, "0")}`;

  };


  // ===========================
  // Interview Finished Screen
  // ===========================

  if (interviewFinished && result) {

    return (
            <div className="min-h-screen bg-slate-50 p-8">

            <div className="max-w-6xl mx-auto">

              <div className="bg-white rounded-2xl shadow-lg p-8">

                <div className="flex items-center gap-4 mb-8">

                  <Trophy className="w-10 h-10 text-yellow-500"/>

                  <div>

                    <h1 className="text-3xl font-bold text-slate-900">

                      Interview Completed

                    </h1>

                    <p className="text-slate-700">

                      AI Interview Evaluation Report

                    </p>

                  </div>

                </div>


                <div className="grid md:grid-cols-5 gap-5 mb-10">

                  <div className="bg-blue-50 rounded-xl p-5">

                    <Target className="w-8 h-8 text-blue-600 mb-3"/>

                    <p className="text-slate-600 text-sm">

                      Overall

                    </p>

                    <h2 className="text-3xl font-bold text-slate-900">

                      {result.overall_score}

                    </h2>

                  </div>

                  <div className="bg-green-50 rounded-xl p-5">

                    <Brain className="w-8 h-8 text-green-600 mb-3"/>

                    <p className="text-slate-600 text-sm">

                      Technical

                    </p>

                    <h2 className="text-3xl font-bold text-slate-900">

                      {result.technical_score}

                    </h2>

                  </div>

                  <div className="bg-purple-50 rounded-xl p-5">

                    <MessageCircle className="w-8 h-8 text-purple-600 mb-3"/>

                    <p className="text-slate-600 text-sm">

                      Communication

                    </p>

                    <h2 className="text-3xl font-bold text-slate-900">

                      {result.communication_score}

                    </h2>

                  </div>

                  <div className="bg-orange-50 rounded-xl p-5">

                    <CheckCircle className="w-8 h-8 text-orange-600 mb-3"/>

                    <p className="text-slate-600 text-sm">

                      Confidence

                    </p>

                    <h2 className="text-3xl font-bold text-slate-900">

                      {result.confidence_score}

                    </h2>

                  </div>

                  <div className="bg-red-50 rounded-xl p-5">

                    <Brain className="w-8 h-8 text-red-600 mb-3"/>

                    <p className="text-slate-600 text-sm">

                      Problem Solving

                    </p>

                    <h2 className="text-3xl font-bold text-slate-900">

                      {result.problem_solving_score}

                    </h2>

                  </div>

                </div>


                <div className="bg-slate-100 rounded-xl p-6 mb-8">

                  <h2 className="text-xl font-semibold mb-4">

                    AI Feedback

                  </h2>

                  <p className="leading-8 text-gray-700">

                    {result.feedback}

                  </p>

                </div>


                <div className="grid md:grid-cols-2 gap-8">

                  <div className="bg-green-50 rounded-xl p-6">

                    <h3 className="text-xl font-semibold text-green-700 mb-4">

                      Strengths

                    </h3>

                    <ul className="space-y-3">

                      {result.strengths.map((item: string, index: number) => (

                        <li
                          key={index}
                          className="flex gap-3 text-gray-700"
                        >

                          <CheckCircle
                            className="w-5 h-5 text-green-600 mt-1"
                          />

                          {item}

                        </li>

                      ))}

                    </ul>

                  </div>


                  <div className="bg-red-50 rounded-xl p-6">

                    <h3 className="text-xl font-semibold text-red-700 mb-4">

                      Weaknesses

                    </h3>

                    <ul className="space-y-3">

                      {result.weaknesses.map((item: string, index: number) => (

                        <li
                          key={index}
                          className="flex gap-3 text-gray-700"
                        >

                          <Target
                            className="w-5 h-5 text-red-600 mt-1"
                          />

                          {item}

                        </li>

                      ))}

                    </ul>

                  </div>

                </div>

                            <div className="grid md:grid-cols-2 gap-8 mt-8">

              <div className="bg-blue-50 rounded-xl p-6">

                <h3 className="text-xl font-semibold text-blue-700 mb-4">

                  Recommendation

                </h3>

                <p className="text-gray-700 leading-8">

                  {result.recommendation}

                </p>

              </div>


              <div className="bg-yellow-50 rounded-xl p-6">

                <h3 className="text-xl font-semibold text-yellow-700 mb-4">

                  Next Steps

                </h3>

                <ul className="space-y-3">

                  {result.next_steps.map((step: string, index: number) => (

                    <li

                      key={index}

                      className="flex gap-3 text-gray-700"

                    >

                      <Target

                        className="w-5 h-5 text-yellow-600 mt-1"

                      />

                      {step}

                    </li>

                  ))}

                </ul>

              </div>

            </div>


            <div className="mt-10 flex flex-wrap gap-6 justify-between items-center">

              <div className="flex items-center gap-3 text-slate-900">

                <Clock

                  className="w-6 h-6 text-slate-600"

                />

                <span className="text-lg font-medium">

                  Duration :

                  {" "}

                  {Math.floor(result.duration / 60)}

                  min

                  {" "}

                  {result.duration % 60}

                  sec

                </span>

              </div>


              <button

                onClick={() => window.location.reload()}

                className="px-8 py-3 rounded-xl bg-blue-600 text-slate-900 hover:bg-blue-700 transition"

              >

                Start New Interview

              </button>

            </div>

          </div>

        </div>

      </div>

    );

  }


  // ===========================
  // Main Interview Screen
  // ===========================

  return (

    <div className="min-h-screen bg-slate-50 p-8">

      <div className="max-w-7xl mx-auto">

        <div className="grid lg:grid-cols-3 gap-8">

          {/* Camera */}

          <div className="lg:col-span-1">

            <div className="bg-white rounded-2xl shadow-lg overflow-hidden">

              <video

                ref={videoRef}

                autoPlay

                muted

                playsInline

                className="w-full h-[420px] object-cover bg-black"

              />

            </div>

          </div>


          {/* Interview Panel */}

          <div className="lg:col-span-2">

                          {!interviewStarted ? (

                <div className="text-center py-20">

                  <Play
                    className="w-20 h-20 text-blue-600 mx-auto mb-8"
                  />

                  <h1
                    className="text-4xl font-bold text-slate-900 mb-4"
                  >
                    AI Mock Interview
                  </h1>

                  <p
                    className="text-slate-700 text-lg mb-10"
                  >
                    Role:
                    {" "}
                    <span className="font-semibold">
                      {career?.role}
                    </span>
                  </p>

                  <div
                    className="grid grid-cols-2 gap-4 max-w-md mx-auto mb-10"
                  >

                    <div
                      className={`rounded-xl p-4 ${
                        cameraReady
                          ? "bg-green-100"
                          : "bg-red-100"
                      }`}
                    >

                      <Camera
                        className="mx-auto mb-2"
                      />

                      <p>
                        Camera
                      </p>

                    </div>

                    <div
                      className={`rounded-xl p-4 ${
                        microphoneReady
                          ? "bg-green-100"
                          : "bg-red-100"
                      }`}
                    >

                      <Mic
                        className="mx-auto mb-2"
                      />

                      <p>
                        Microphone
                      </p>

                    </div>

                  </div>

                  <button

                    onClick={startInterview}

                    disabled={startingInterview}

                    className="bg-blue-600 hover:bg-blue-700 text-white px-10 py-4 rounded-xl text-lg"

                  >

                    {startingInterview ? (

                      <Loader2
                        className="animate-spin"
                      />

                    ) : (

                      "Start Interview"

                    )}

                  </button>

                </div>

              ) : (

                <>

                  <div className="flex justify-between items-center mb-8">

                    <div>

                      <h2 className="text-2xl font-bold text-slate-900">

                        Question {questionNumber}

                      </h2>

                    </div>

                    <div className="flex items-center gap-3 text-slate-900">

                      <Clock className="text-cyan-600" />

                      <span
                        className="font-bold text-xl"
                      >
                        {formatTime(timeLeft)}
                      </span>

                    </div>

                  </div>


                  <div className="bg-blue-50 border border-blue-200 rounded-xl p-6 mb-8">

                    <p className="text-lg leading-8 text-slate-900 font-medium">

                      {question}

                    </p>

                  </div>


                  <textarea

                    value={answer}

                    onChange={(e) => setAnswer(e.target.value)}

                    rows={8}

                    className="w-full border border-slate-300 rounded-xl p-4 text-slate-900 placeholder:text-slate-500 bg-white outline-none focus:ring-2 focus:ring-blue-500"

                    placeholder="Type your answer..."

                  />


                  <div className="flex gap-4 mt-6">

                    <button

                      onClick={toggleListening}

                      className={`px-6 py-3 rounded-xl text-white ${
                        isListening
                          ? "bg-red-600"
                          : "bg-green-600"
                      }`}

                    >

                      <Mic
                        className="inline mr-2"
                      />

                      {isListening
                        ? "Stop Recording"
                        : "Start Recording"}

                    </button>


                    <button

                      onClick={speakQuestion}

                      className="px-6 py-3 rounded-xl bg-gray-800 text-white"

                    >

                      🔊 Read Question

                    </button>


                    <button

                      disabled={loading}

                      onClick={submitAnswer}

                      className="ml-auto px-8 py-3 rounded-xl bg-blue-600 hover:bg-blue-700 text-white"

                    >

                      {loading ? (

                        <Loader2
                          className="animate-spin"
                        />

                      ) : (

                        <>

                          <Send
                            className="inline mr-2"
                          />

                          Submit

                        </>

                      )}

                    </button>

                  </div>


                  {feedback && (

                    <div className="mt-8 bg-green-50 border border-green-200 rounded-xl p-6">

                      <h3 className="font-bold text-green-700 mb-3">

                        AI Feedback

                      </h3>

                      <p className="mb-4 text-gray-700">

                        {feedback}

                      </p>

                      <div className="font-semibold">

                        Score :

                        {" "}

                        {lastScore}/10

                      </div>

                    </div>

                  )}

                </>

              )}

            </div>

          </div>

        </div>

      </div>

  );

}