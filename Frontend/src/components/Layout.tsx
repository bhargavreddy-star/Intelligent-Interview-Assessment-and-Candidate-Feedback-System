import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { 
  LayoutDashboard, BookOpen, Video, BarChart3, User, LogOut, 
  Menu, X, Flame, Zap 
} from 'lucide-react';
import { useApp } from '../context/AppContext';
import { NotificationDropdown } from './NotificationDropdown';

interface LayoutProps {
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({ children }) => {
  const { user, career, careers, switchCareer, level, logout, gamification } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  
  const navItems = [
    { name: 'Dashboard', path: '/dashboard', icon: LayoutDashboard },
    { name: 'Courses', path: '/courses', icon: BookOpen },
    { name: 'Interviews', path: '/interviews', icon: Video },
    { name: 'Analytics', path: '/analytics', icon: BarChart3 },
    { name: 'Profile', path: '/profile', icon: User },
  ];

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className={`min-h-screen flex bg-slate-50 text-slate-100 transition-colors duration-200`}>
      {/* Sidebar - Desktop */}
      <aside className={`hidden lg:flex flex-col w-64 border-r bg-white border-slate-850 backdrop-blur-xl shrink-0 fixed h-full z-30`}>
        <div className="p-6 border-b border-slate-850 flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-tr from-cyan-600 to-teal-500 flex items-center justify-center shadow-lg shadow-cyan-600/30">
            <Zap className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-sm font-black tracking-wider text-slate-100">INTERVIEW AI</h1>
            <span className="text-[10px] text-indigo-600 font-bold uppercase tracking-widest">ASSISTANT</span>
          </div>
        </div>

        <nav className="flex-1 px-4 py-6 space-y-1.5">
          {navItems.map((item) => {
            const isActive = location.pathname === item.path;
            const Icon = item.icon;
            return (
              <Link
                key={item.name}
                to={item.path}
                className={`flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition-all ${
                  isActive
                    ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/20'
                    : 'text-slate-300 hover:text-indigo-600 hover:bg-indigo-950'
                }`}
              >
                <Icon className="h-4.5 w-4.5" />
                {item.name}
              </Link>
            );
          })}
        </nav>

        {/* User Info & Streak Panel */}
        <div className="p-4 border-t border-slate-850">
          {user && (
            <div className="flex items-center gap-3 mb-4 px-2">
              <img 
                src={user.profilePic} 
                alt={user.name} 
                className="h-10 w-10 rounded-full object-cover border border-slate-850" 
              />
              <div className="min-w-0 flex-1">
                <p className="text-xs font-bold text-slate-100 truncate">{user.name}</p>
                <p className="text-[10px] text-indigo-650 font-semibold truncate uppercase">{level} Level</p>
              </div>
            </div>
          )}
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 py-2.5 px-4 text-xs font-bold bg-slate-5 hover:bg-rose-50 border border-slate-850 hover:border-rose-200 hover:text-rose-600 text-slate-300 rounded-xl transition-all cursor-pointer"
          >
            <LogOut className="h-3.5 w-3.5" />
            Logout
          </button>
        </div>
      </aside>

      {/* Main Container */}
      <div className="flex-1 flex flex-col lg:pl-64 min-w-0">
        {/* Top Navbar */}
        <header className="h-16 border-b bg-white/80 border-slate-850 backdrop-blur-xl flex items-center justify-between px-6 sticky top-0 z-40 transition-colors">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-2 text-slate-300 hover:text-slate-100 bg-slate-5 border border-slate-850 rounded-xl cursor-pointer"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:block">
              {careers && careers.length > 1 ? (
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-slate-300">Track:</span>
                  <select
                    value={career?.role || ''}
                    onChange={(e) => switchCareer(e.target.value)}
                    className="bg-white border border-slate-850 text-xs font-bold px-2.5 py-1.5 rounded-xl outline-none focus:border-indigo-600 cursor-pointer text-slate-100"
                  >
                    {careers.map((c) => (
                      <option key={c.role} value={c.role}>{c.role}</option>
                    ))}
                  </select>
                </div>
              ) : (
                <>
                  <h2 className="text-sm font-bold text-slate-100">
                    {career ? career.role : 'Career Setup'}
                  </h2>
                  {career && (
                    <span className="text-[10px] text-slate-350 font-medium">
                      {career.interviewTimeLeft} Days Remaining
                    </span>
                  )}
                </>
              )}
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Gamification Streak & XP Pill */}
            <div className="flex items-center gap-2 bg-slate-5 border border-slate-850 px-3 py-1.5 rounded-full shrink-0">
              <div className="flex items-center gap-1" title="Learning Streak">
                <Flame className="h-4 w-4 text-amber-500 fill-amber-500 animate-pulse" />
                <span className="text-xs font-black text-slate-100">{gamification.streak}</span>
              </div>
              <span className="h-3 w-px bg-slate-300" />
              <div className="flex items-center gap-1" title="XP Earned">
                <Zap className="h-3.5 w-3.5 text-indigo-600" />
                <span className="text-xs font-black text-slate-100">{gamification.xp} XP</span>
              </div>
            </div>

            {/* Notification Dropdown */}
            <NotificationDropdown />
          </div>
        </header>

        {/* Content Body */}
        <main className="flex-1 p-6 overflow-y-auto">
          {children}
        </main>
      </div>

      {/* Mobile Drawer Navigation Menu */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          {/* Drawer Backdrop */}
          <div 
            className="fixed inset-0 bg-slate-950/40 backdrop-blur-sm"
            onClick={() => setMobileMenuOpen(false)}
          />
          {/* Drawer Sheet */}
          <div className="relative flex flex-col w-72 h-full max-w-xs p-6 bg-white border-r border-slate-850">
            <div className="flex items-center justify-between mb-8">
              <div className="flex items-center gap-3">
                <div className="h-8 w-8 rounded-lg bg-gradient-to-tr from-cyan-600 to-teal-500 flex items-center justify-center">
                  <Zap className="h-4.5 w-4.5 text-white" />
                </div>
                <h1 className="text-sm font-black text-slate-100 tracking-wider">INTERVIEW AI</h1>
              </div>
              <button 
                onClick={() => setMobileMenuOpen(false)}
                className="p-1.5 text-slate-300 hover:text-slate-100 hover:bg-slate-5 rounded-xl cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <nav className="flex-1 space-y-2">
              {navItems.map((item) => {
                const isActive = location.pathname === item.path;
                const Icon = item.icon;
                return (
                  <Link
                    key={item.name}
                    to={item.path}
                    onClick={() => setMobileMenuOpen(false)}
                    className={`flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition-all ${
                      isActive
                        ? 'bg-indigo-600 text-white'
                        : 'text-slate-300 hover:text-indigo-600 hover:bg-indigo-950'
                    }`}
                  >
                    <Icon className="h-4.5 w-4.5" />
                    {item.name}
                  </Link>
                );
              })}
            </nav>

            <div className="pt-6 border-t border-slate-850 space-y-4">
              {user && (
                <div className="flex items-center gap-3">
                  <img src={user.profilePic} alt={user.name} className="h-9 w-9 rounded-full object-cover border border-slate-850" />
                  <div>
                    <p className="text-xs font-bold text-slate-100 truncate">{user.name}</p>
                    <span className="text-[10px] text-indigo-650 font-bold uppercase tracking-wider">{level}</span>
                  </div>
                </div>
              )}
              <button
                onClick={handleLogout}
                className="w-full flex items-center justify-center gap-2 py-2.5 px-4 text-xs font-bold bg-slate-5 hover:bg-rose-50 border border-slate-850 hover:border-rose-200 hover:text-rose-600 text-slate-300 rounded-xl cursor-pointer"
              >
                <LogOut className="h-3.5 w-3.5" />
                Logout
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
export default Layout;