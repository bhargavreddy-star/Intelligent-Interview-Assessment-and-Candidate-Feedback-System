import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Check, X, ArrowLeft, Mail, Lock, User, Phone } from 'lucide-react';
import { useApp } from '../context/AppContext';

export const SignUp: React.FC = () => {
  const { signup } = useApp();
  const navigate = useNavigate();

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  // Password rules validation states
  const [hasMinLen, setHasMinLen] = useState(false);
  const [hasUpper, setHasUpper] = useState(false);
  const [hasNumber, setHasNumber] = useState(false);
  const [hasSpecial, setHasSpecial] = useState(false);
  const [strength, setStrength] = useState<'Weak' | 'Medium' | 'Strong'>('Weak');

  const [errors, setErrors] = useState<{ [key: string]: string }>({});

  useEffect(() => {
    // Live validation for password rules
    setHasMinLen(password.length >= 8);
    setHasUpper(/^[A-Z]/.test(password)); // First letter uppercase
    setHasNumber(/\d/.test(password));
    setHasSpecial(/[!@#$%^&*(),.?":{}|<>]/.test(password));
  }, [password]);

  useEffect(() => {
    let score = 0;
    if (hasMinLen) score++;
    if (hasUpper) score++;
    if (hasNumber && hasSpecial) score++;

    if (score === 3) setStrength('Strong');
    else if (score === 2) setStrength('Medium');
    else setStrength('Weak');
  }, [hasMinLen, hasUpper, hasNumber, hasSpecial]);

  const validate = () => {
    const newErrors: { [key: string]: string } = {};

    if (!name) newErrors.name = 'Full Name is required';
    if (!email) {
      newErrors.email = 'Email is required';
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      newErrors.email = 'Enter a valid email';
    }
    
    if (!phone) newErrors.phone = 'Mobile Number is required';
    
    if (!password) {
      newErrors.password = 'Password is required';
    } else if (!hasMinLen || !hasUpper || !hasNumber || !hasSpecial) {
      newErrors.password = 'Password must meet all guidelines';
    }

    if (password !== confirmPassword) {
      newErrors.confirmPassword = 'Passwords do not match';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (validate()) {
      const success = await signup(
        name,
        email,
        password,
        phone
      );
      console.log("SIGNUP RESULT =", success);

      if (success) {
        alert(
          "Account Created Successfully! Please login with your credentials."
        );

        navigate('/login');
      } else {
        alert(
          "Registration failed. Email may already exist."
        );
      }
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-slate-50 font-sans relative">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(6,182,212,0.08)_0%,transparent_60%)]" />
      <div className="absolute top-10 left-10 w-72 h-72 bg-cyan-500/5 rounded-full blur-3xl pointer-events-none" />

      <div className="max-w-lg w-full bg-white border border-slate-850 rounded-3xl p-8 backdrop-blur-xl relative z-10 shadow-2xl">
        <Link 
          to="/login" 
          className="inline-flex items-center gap-2 text-xs font-bold text-slate-700 hover:text-slate-900 transition-colors mb-6"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Login
        </Link>

        <div className="mb-6">
          <h3 className="text-xl font-extrabold text-slate-900">Create Placement Hub Account</h3>
          <p className="text-xs text-slate-350 mt-1">Configure your dashboard parameters to begin simulated interviews.</p>
        </div>

        <form onSubmit={handleRegister} className="space-y-4">
          <div>
            <label className="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1.5">Full Name</label>
            <div className="relative">
              {!name && <User className="absolute left-3.5 top-3 h-4.5 w-4.5 text-slate-400" />}
              <input
                type="text"
                placeholder="Jane Doe"
                value={name}
                onChange={e => setName(e.target.value)}
                className={`w-full bg-white border ${
                  errors.name ? 'border-rose-500 focus:border-rose-500' : 'border-slate-300 focus:border-indigo-600'
                } text-xs text-slate-900 pl-12 pr-4 py-2.5 rounded-xl outline-none transition-colors placeholder:text-slate-400`}
              />
            </div>
            {errors.name && <p className="text-[10px] text-rose-500 mt-1 font-semibold">{errors.name}</p>}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1.5">Email</label>
              <div className="relative">
                {!email && <Mail className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />}
                <input
                  type="email"
                  placeholder="jane@domain.com"
                  value={email}
                  onChange={e => setEmail(e.target.value)}
                  className={`w-full bg-white border ${
                    errors.email ? 'border-rose-500 focus:border-rose-500' : 'border-slate-300 focus:border-indigo-600'
                  } text-xs text-slate-900 pl-12 pr-4 py-2.5 rounded-xl outline-none transition-colors placeholder:text-slate-400`}
                />
              </div>
              {errors.email && <p className="text-[10px] text-rose-500 mt-1 font-semibold">{errors.email}</p>}
            </div>

            <div>
              <label className="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1.5">Mobile Number</label>
              <div className="relative">
                {!phone && <Phone className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />}
                <input
                  type="text"
                  placeholder="+1 (555) 123-4567"
                  value={phone}
                  onChange={e => setPhone(e.target.value)}
                  className={`w-full bg-white border ${
                    errors.phone ? 'border-rose-500 focus:border-rose-500' : 'border-slate-300 focus:border-indigo-600'
                  } text-xs text-slate-900 pl-12 pr-4 py-2.5 rounded-xl outline-none transition-colors placeholder:text-slate-400`}
                />
              </div>
              {errors.phone && <p className="text-[10px] text-rose-500 mt-1 font-semibold">{errors.phone}</p>}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1.5">Password</label>
              <div className="relative">
                {!password && <Lock className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />}
                <input
                  type="password"
                  placeholder="â€¢â€¢â€¢â€¢â€¢â€¢â€¢â€¢"
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                  className={`w-full bg-white border ${
                    errors.password ? 'border-rose-500 focus:border-rose-500' : 'border-slate-300 focus:border-indigo-600'
                  } text-xs text-slate-900 pl-12 pr-4 py-2.5 rounded-xl outline-none transition-colors`}
                />
              </div>
            </div>

            <div>
              <label className="block text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1.5">Confirm Password</label>
              <div className="relative">
                {!confirmPassword && <Lock className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />}
                <input
                  type="password"
                  placeholder="â€¢â€¢â€¢â€¢â€¢â€¢â€¢â€¢"
                  value={confirmPassword}
                  onChange={e => setConfirmPassword(e.target.value)}
                  className={`w-full bg-white border ${
                    errors.confirmPassword ? 'border-rose-500 focus:border-rose-500' : 'border-slate-300 focus:border-indigo-600'
                  } text-xs text-slate-900 pl-12 pr-4 py-2.5 rounded-xl outline-none transition-colors`}
                />
              </div>
              {errors.confirmPassword && <p className="text-[10px] text-rose-500 mt-1 font-semibold">{errors.confirmPassword}</p>}
            </div>
          </div>

          {password.length > 0 && (
            <div className="bg-slate-5 border border-slate-850 p-3 rounded-xl space-y-2.5">
              <div className="flex justify-between items-center text-[10px] font-bold">
                <span className="text-slate-700">Password Strength:</span>
                <span className={`px-2 py-0.5 rounded ${
                  strength === 'Strong' ? 'bg-emerald-500/10 text-emerald-600' :
                  strength === 'Medium' ? 'bg-amber-500/10 text-amber-600' : 'bg-rose-500/10 text-rose-600'
                }`}>{strength}</span>
              </div>

              <div className="h-1 w-full bg-slate-200/50 rounded-full overflow-hidden flex gap-1">
                <div className={`h-full flex-1 rounded-full ${password.length > 0 ? (strength === 'Weak' ? 'bg-rose-500' : strength === 'Medium' ? 'bg-amber-500' : 'bg-emerald-500') : 'bg-slate-200/50'}`} />
                <div className={`h-full flex-1 rounded-full ${password.length > 0 && strength !== 'Weak' ? (strength === 'Medium' ? 'bg-amber-500' : 'bg-emerald-500') : 'bg-slate-200/50'}`} />
                <div className={`h-full flex-1 rounded-full ${password.length > 0 && strength === 'Strong' ? 'bg-emerald-500' : 'bg-slate-200/50'}`} />
              </div>

              <div className="grid grid-cols-2 gap-x-2 gap-y-1.5 text-[9px] font-bold text-slate-700">
                <div className="flex items-center gap-1.5">
                  {hasMinLen ? <Check className="h-3 w-3 text-emerald-500" /> : <X className="h-3 w-3 text-rose-500" />}
                  <span>At least 8 characters</span>
                </div>
                <div className="flex items-center gap-1.5">
                  {hasUpper ? <Check className="h-3 w-3 text-emerald-500" /> : <X className="h-3 w-3 text-rose-500" />}
                  <span>First letter uppercase</span>
                </div>
                <div className="flex items-center gap-1.5">
                  {hasNumber ? <Check className="h-3 w-3 text-emerald-500" /> : <X className="h-3 w-3 text-rose-500" />}
                  <span>At least one number</span>
                </div>
                <div className="flex items-center gap-1.5">
                  {hasSpecial ? <Check className="h-3 w-3 text-emerald-500" /> : <X className="h-3 w-3 text-rose-500" />}
                  <span>At least one symbol</span>
                </div>
              </div>
            </div>
          )}
          
          {errors.password && <p className="text-[10px] text-rose-500 font-semibold">{errors.password}</p>}

          <button
            type="submit"
            className="w-full py-3 px-4 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center justify-center gap-2 transition-all mt-6 cursor-pointer"
          >
            Create Workspace Account
          </button>
        </form>
      </div>
    </div>
  );
};

export default SignUp;