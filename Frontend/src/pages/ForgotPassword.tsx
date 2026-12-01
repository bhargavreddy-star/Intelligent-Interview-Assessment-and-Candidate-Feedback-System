import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Mail, Lock, ShieldCheck, Cpu, ArrowRight, KeyRound, Eye, EyeOff, ArrowLeft } from "lucide-react";
import { useApp } from "../context/AppContext";

export const ForgotPassword: React.FC = () => {
  const { forgotPassword, verifyOtp, resetPassword } = useApp();
  const navigate = useNavigate();

  const [step, setStep] = useState(1);
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const [emailError, setEmailError] = useState("");
  const [otpError, setOtpError] = useState("");
  const [passwordError, setPasswordError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const validateEmail = () => {
    if (!email) {
      setEmailError("Email address is required");
      return false;
    }
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      setEmailError("Please enter a valid email address");
      return false;
    }
    setEmailError("");
    return true;
  };

  const validateOtp = () => {
    if (!otp) {
      setOtpError("OTP is required");
      return false;
    }
    if (otp.length !== 6 || !/^\d+$/.test(otp)) {
      setOtpError("Please enter a valid 6-digit numeric OTP");
      return false;
    }
    setOtpError("");
    return true;
  };

  const validatePassword = () => {
    if (!password) {
      setPasswordError("Password is required");
      return false;
    }
    if (password.length < 6) {
      setPasswordError("Password must be at least 6 characters long");
      return false;
    }
    setPasswordError("");
    return true;
  };

  const sendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validateEmail()) return;
    setIsLoading(true);
    const ok = await forgotPassword(email);
    setIsLoading(false);
    if (ok) {
      setStep(2);
    } else {
      setEmailError("User not found or connection error occurred.");
    }
  };

  const verify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validateOtp()) return;
    setIsLoading(true);
    const ok = await verifyOtp(email, otp);
    setIsLoading(false);
    if (ok) {
      setStep(3);
    } else {
      setOtpError("Invalid or expired OTP entered.");
    }
  };

  const reset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validatePassword()) return;
    setIsLoading(true);
    const ok = await resetPassword(email, password);
    setIsLoading(false);
    if (ok) {
      alert("Password Updated Successfully! Please sign in with your new password.");
      navigate("/login");
    } else {
      setPasswordError("Password reset failed. Please retry.");
    }
  };

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-slate-50 font-sans">
      {/* Left panel - Branding */}
      <div className="hidden lg:flex lg:col-span-5 relative flex-col justify-between p-12 bg-gradient-to-br from-cyan-950 via-teal-900 to-cyan-900 border-r border-slate-200/10 overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(6,182,212,0.15)_0%,transparent_50%)]" />
        <div className="absolute -top-32 -left-32 w-96 h-96 bg-cyan-500/10 rounded-full blur-3xl" />
        
        {/* Branding header */}
        <div className="flex items-center gap-3 relative z-10">
          <div className="h-10 w-10 rounded-xl bg-gradient-to-tr from-cyan-500 to-teal-500 flex items-center justify-center shadow-lg shadow-cyan-500/30">
            <Cpu className="h-5.5 w-5.5 text-white" />
          </div>
          <div>
            <span className="text-sm font-black text-white tracking-widest block">INTERVIEW AI</span>
            <span className="text-[10px] text-cyan-300 font-extrabold uppercase tracking-widest">COACH PLATFORM</span>
          </div>
        </div>

        {/* Dynamic highlights info */}
        <div className="relative z-10 my-auto py-12">
          <span className="text-xs font-bold text-cyan-300 uppercase tracking-widest bg-cyan-500/20 px-3 py-1 rounded-full w-fit">
            Account Security
          </span>
          <h2 className="text-3xl font-black text-white leading-tight mt-4">
            Recover and secure your platform workspace.
          </h2>
          <p className="text-cyan-100/80 text-sm mt-4 leading-relaxed">
            Follow our secure verification checkpoint to reset your credentials. Our AI system keeps your progress, assessments, and interview simulator feedback secure.
          </p>

          <div className="space-y-4 mt-8">
            <div className="flex items-center gap-3.5 bg-white/5 border border-white/10 p-3.5 rounded-2xl">
              <ShieldCheck className="h-6 w-6 text-emerald-400 shrink-0" />
              <div>
                <h4 className="text-xs font-bold text-white">Safe Verification Checkpoint</h4>
                <p className="text-[11px] text-cyan-100/70 mt-0.5">Two-step validation via OTP (One-Time Password) prevents unauthorized recovery attempts.</p>
              </div>
            </div>
          </div>
        </div>

        <div className="relative z-10 text-xs text-cyan-200/50 font-medium">
          © {new Date().getFullYear()} Interview AI Assistant. Powered by Gemini.
        </div>
      </div>

      {/* Right panel - Form */}
      <div className="lg:col-span-7 flex flex-col justify-center px-6 sm:px-16 lg:px-24 py-12 relative bg-white">
        <div className="absolute top-20 right-20 w-80 h-80 bg-cyan-500/5 rounded-full blur-3xl pointer-events-none" />
        
        <div className="max-w-md w-full mx-auto space-y-8">
          <div>
            <h3 className="text-2xl font-black text-slate-100">Recover Password</h3>
            <p className="text-sm text-slate-355 mt-2">
              {step === 1 && "Enter your email address to receive a secure recovery code."}
              {step === 2 && "Enter the 6-digit verification code sent to your email address."}
              {step === 3 && "Create a new strong password for your workspace account."}
            </p>
          </div>

          {step === 1 && (
            <form onSubmit={sendOtp} className="space-y-6">
              <div>
                <label className="block text-xs font-bold text-slate-300 uppercase tracking-wider mb-2">Email Address</label>
                <div className="relative">
                  {!email && <Mail className="absolute left-3.5 top-3.5 h-4.5 w-4.5 text-slate-350" />}
                  <input
                    type="email"
                    placeholder="name@company.com"
                    value={email}
                    onChange={e => {
                      setEmail(e.target.value);
                      if (emailError) setEmailError("");
                    }}
                    className={`w-full bg-white border ${
                      emailError ? 'border-rose-500 focus:border-rose-500' : 'border-slate-850 focus:border-indigo-600'
                    } text-sm text-slate-100 ${email ? 'pl-4' : 'pl-11'} pr-4 py-3 rounded-xl outline-none transition-all placeholder:text-slate-350`}
                  />
                </div>
                {emailError && <p className="text-xs text-rose-500 mt-1.5 font-medium">{emailError}</p>}
              </div>

              <button
                type="submit"
                disabled={isLoading}
                className="w-full py-3.5 px-4 bg-indigo-600 hover:bg-indigo-500 text-sm font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center justify-center gap-2 group transition-all cursor-pointer disabled:opacity-50"
              >
                {isLoading ? "Sending OTP..." : "Send Verification OTP"}
                {!isLoading && <ArrowRight className="h-4 w-4 group-hover:translate-x-0.5 transition-transform" />}
              </button>
            </form>
          )}

          {step === 2 && (
            <form onSubmit={verify} className="space-y-6">
              <div>
                <label className="block text-xs font-bold text-slate-300 uppercase tracking-wider mb-2">6-Digit OTP Code</label>
                <div className="relative">
                  {!otp && <KeyRound className="absolute left-3.5 top-3.5 h-4.5 w-4.5 text-slate-350" />}
                  <input
                    type="text"
                    maxLength={6}
                    placeholder="123456"
                    value={otp}
                    onChange={e => {
                      setOtp(e.target.value.replace(/\D/g, ""));
                      if (otpError) setOtpError("");
                    }}
                    className={`w-full bg-white border ${
                      otpError ? 'border-rose-500 focus:border-rose-500' : 'border-slate-850 focus:border-indigo-600'
                    } text-sm text-slate-100 ${otp ? 'pl-4' : 'pl-11'} pr-4 py-3 rounded-xl outline-none transition-all tracking-[0.2em] placeholder:tracking-normal placeholder:text-slate-350`}
                  />
                </div>
                {otpError && <p className="text-xs text-rose-500 mt-1.5 font-medium">{otpError}</p>}
                <p className="text-[11px] text-indigo-650 mt-2 font-semibold">
                  (Note for Testing: If email credentials are not set, check the backend server command terminal logs for the generated OTP.)
                </p>
              </div>

              <div className="flex gap-3">
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="flex-1 py-3 px-4 bg-white hover:bg-slate-5 border border-slate-850 text-xs font-bold text-slate-100 rounded-xl transition-all cursor-pointer shadow-sm flex items-center justify-center gap-1.5"
                >
                  <ArrowLeft className="h-4 w-4" /> Back
                </button>
                <button
                  type="submit"
                  disabled={isLoading}
                  className="flex-2 py-3 px-4 bg-indigo-600 hover:bg-indigo-500 text-sm font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center justify-center gap-2 group transition-all cursor-pointer disabled:opacity-50"
                >
                  {isLoading ? "Verifying..." : "Verify OTP"}
                  {!isLoading && <ArrowRight className="h-4 w-4 group-hover:translate-x-0.5 transition-transform" />}
                </button>
              </div>
            </form>
          )}

          {step === 3 && (
            <form onSubmit={reset} className="space-y-6">
              <div>
                <label className="block text-xs font-bold text-slate-300 uppercase tracking-wider mb-2">New Password</label>
                <div className="relative">
                  {!password && <Lock className="absolute left-3.5 top-3.5 h-4.5 w-4.5 text-slate-355" />}
                  <input
                    type={showPassword ? "text" : "password"}
                    placeholder="••••••••"
                    value={password}
                    onChange={e => {
                      setPassword(e.target.value);
                      if (passwordError) setPasswordError("");
                    }}
                    className={`w-full bg-white border ${
                      passwordError ? 'border-rose-500 focus:border-rose-500' : 'border-slate-855 focus:border-indigo-600'
                    } text-sm text-slate-100 ${password ? 'pl-4' : 'pl-11'} pr-11 py-3 rounded-xl outline-none transition-all`}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3.5 top-3.5 text-slate-350 hover:text-slate-100 transition-colors"
                  >
                    {showPassword ? <EyeOff className="h-4.5 w-4.5" /> : <Eye className="h-4.5 w-4.5" />}
                  </button>
                </div>
                {passwordError && <p className="text-xs text-rose-500 mt-1.5 font-medium">{passwordError}</p>}
              </div>

              <button
                type="submit"
                disabled={isLoading}
                className="w-full py-3.5 px-4 bg-indigo-600 hover:bg-indigo-500 text-sm font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center justify-center gap-2 group transition-all cursor-pointer disabled:opacity-50"
              >
                {isLoading ? "Updating..." : "Reset Password"}
                {!isLoading && <ArrowRight className="h-4 w-4 group-hover:translate-x-0.5 transition-transform" />}
              </button>
            </form>
          )}

          <p className="text-center text-xs text-slate-300 mt-4">
            Remember your credentials?{" "}
            <Link to="/login" className="text-indigo-600 hover:text-indigo-750 font-bold transition-colors">
              Return to Sign In
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

export default ForgotPassword;