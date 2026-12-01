import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Mail, Lock, ShieldCheck, Cpu, ArrowRight } from 'lucide-react';
import { useApp } from '../context/AppContext';

export const Login: React.FC = () => {
  const { login } = useApp();
  const navigate = useNavigate();
  
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  
  const [emailError, setEmailError] = useState('');
  const [passwordError, setPasswordError] = useState('');

  const validate = () => {
    let valid = true;
    
    // Email validate
    if (!email) {
      setEmailError('Email or Mobile Number is required');
      valid = false;
    } else {
      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      const phoneRegex = /^\+?[1-9]\d{1,14}$/;
      if (email.includes('@') && !emailRegex.test(email)) {
        setEmailError('Please enter a valid email address');
        valid = false;
      } else if (!email.includes('@') && !phoneRegex.test(email)) {
        setEmailError('Please enter a valid email or mobile number');
        valid = false;
      } else {
        setEmailError('');
      }
    }

    // Password validate
    if (!password) {
      setPasswordError('Password is required');
      valid = false;
    } else {
      setPasswordError('');
    }

    return valid;
  };

  const handleSubmit = async (
    e: React.FormEvent
  ) => {

    e.preventDefault();

    if (!validate()) return;

    const success =
      await login(
        email,
        password
      );

    if (success) {

      navigate(
        '/dashboard'
      );

    } else {

      alert(
        'Invalid email/mobile or password'
      );
    }
  };

  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-12 bg-slate-50 font-sans">
      {/* Left panel - Branding/illustration */}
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
            Next-Gen Placement Prep
          </span>
          <h2 className="text-3xl font-black text-white leading-tight mt-4">
            Accelerate your career readiness with real-time AI simulations.
          </h2>
          <p className="text-cyan-100/80 text-sm mt-4 leading-relaxed">
            Gain immediate assessment ratings, tailor-made learning schedules, dynamic coding tasks, and simulated microphone-camera mock interview sessions.
          </p>

          <div className="space-y-4 mt-8">
            <div className="flex items-center gap-3.5 bg-white/5 border border-white/10 p-3.5 rounded-2xl">
              <ShieldCheck className="h-6 w-6 text-emerald-400 shrink-0" />
              <div>
                <h4 className="text-xs font-bold text-white">AI Placement Analysis</h4>
                <p className="text-[11px] text-cyan-100/70 mt-0.5">Determine if you rank at Beginner, Intermediate, or Advanced levels.</p>
              </div>
            </div>
            <div className="flex items-center gap-3.5 bg-white/5 border border-white/10 p-3.5 rounded-2xl">
              <Cpu className="h-6 w-6 text-cyan-400 shrink-0" />
              <div>
                <h4 className="text-xs font-bold text-white">Camera & Voice Mock Tests</h4>
                <p className="text-[11px] text-cyan-100/70 mt-0.5">Simulate real technical placement boards with audiovisual indicators.</p>
              </div>
            </div>
          </div>
        </div>

        <div className="relative z-10 text-xs text-cyan-200/50 font-medium">
          Â© {new Date().getFullYear()} Interview AI Assistant. Powered by Gemini.
        </div>
      </div>

      {/* Right panel - Form */}
      <div className="lg:col-span-7 flex flex-col justify-center px-6 sm:px-16 lg:px-24 py-12 relative bg-white">
        <div className="absolute top-20 right-20 w-80 h-80 bg-cyan-500/5 rounded-full blur-3xl pointer-events-none" />
        
        <div className="max-w-md w-full mx-auto space-y-8">
          <div>
            <h3 className="text-2xl font-black text-slate-100">Sign In to Your Workspace</h3>
            <p className="text-sm text-slate-350 mt-2">Welcome back! Please enter your details below.</p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-6">
            <div>
              <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">Email / Mobile Number</label>
              <div className="relative">
                {!email && <Mail className="absolute left-3.5 top-3.5 h-4.5 w-4.5 text-slate-400" />}
                <input
                  type="text"
                  placeholder="name@company.com or +123456"
                  value={email}
                  onChange={e => {
                    setEmail(e.target.value);
                    if (emailError) setEmailError('');
                  }}
                  className={`w-full bg-white border ${
                    emailError ? 'border-rose-500 focus:border-rose-500' : 'border-slate-300 focus:border-indigo-600'
                  } text-sm text-slate-900 pl-12 pr-4 py-3 rounded-xl outline-none transition-all placeholder:text-slate-400`}
                />
              </div>
              {emailError && <p className="text-xs text-rose-500 mt-1.5 font-medium">{emailError}</p>}
            </div>

            <div>
              <div className="flex justify-between items-center mb-2">
                <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider">Password</label>
                <button 
                  type="button" 
                  onClick={() => navigate('/forgot-password')}
                  className="text-xs text-indigo-650 hover:text-indigo-700 font-semibold transition-colors cursor-pointer"
                >
                  Forgot Password?
                </button>
              </div>
              <div className="relative">
                {!password && <Lock className="absolute left-3.5 top-3.5 h-4.5 w-4.5 text-slate-400" />}
                <input
                  type={showPassword ? 'text' : 'password'}
                  placeholder="â€¢â€¢â€¢â€¢â€¢â€¢â€¢â€¢"
                  value={password}
                  onChange={e => {
                    setPassword(e.target.value);
                    if (passwordError) setPasswordError('');
                  }}
                  className={`w-full bg-white border ${
                    passwordError ? 'border-rose-500 focus:border-rose-500' : 'border-slate-300 focus:border-indigo-600'
                  } text-sm text-slate-900 pl-12 pr-11 py-3 rounded-xl outline-none transition-all`}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3.5 top-3.5 text-slate-400 hover:text-slate-600 transition-colors"
                >
                  {showPassword ? <EyeOff className="h-4.5 w-4.5" /> : <Eye className="h-4.5 w-4.5" />}
                </button>
              </div>
              {passwordError && <p className="text-xs text-rose-500 mt-1.5 font-medium">{passwordError}</p>}
            </div>

            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2.5 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={e => setRememberMe(e.target.checked)}
                  className="w-4 h-4 rounded border-slate-850 text-indigo-600 bg-white focus:ring-indigo-600 focus:ring-offset-white accent-indigo-600"
                />
                <span className="text-xs text-slate-300 font-semibold">Remember me for 30 days</span>
              </label>
            </div>

            <button
              type="submit"
              className="w-full py-3.5 px-4 bg-indigo-600 hover:bg-indigo-500 text-sm font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center justify-center gap-2 group transition-all cursor-pointer"
            >
              Sign In
              <ArrowRight className="h-4 w-4 group-hover:translate-x-0.5 transition-transform" />
            </button>
          </form>

          <p className="text-center text-xs text-slate-300 mt-4">
            Don't have an account?{' '}
            <Link to="/signup" className="text-indigo-600 hover:text-indigo-750 font-bold transition-colors">
              Sign Up For Free
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

export default Login;