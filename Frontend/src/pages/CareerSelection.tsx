import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, ChevronRight, HelpCircle, Sparkles, BookOpen } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { CareerExplorerModal } from '../components/CareerExplorerModal';
import { CAREER_EXPLORER_ROLES } from '../data/mockData';

export const CareerSelection: React.FC = () => {
  const { selectCareer} = useApp();
  const navigate = useNavigate();

  const [role, setRole] = useState('');
  const [description, setDescription] = useState('');
  const [time, setTime] = useState<number>(30);
  const [isExplorerOpen, setIsExplorerOpen] = useState(false);
  const [error, setError] = useState('');

  const handleManualSubmit = async (
    e?: React.FormEvent
  ) => {

    e?.preventDefault();

    if (
      !role.trim() ||
      !description.trim() ||
      !time
    ) {
      setError(
        'Please fill in all fields before continuing.'
      );
      return;
    }

    console.log("Saving Role:", role);
    console.log("Saving Description:", description);

    localStorage.setItem(
      "assessment_role",
      role
    );

    localStorage.setItem(
      "assessment_description",
      description
    );

    console.log(
      "Stored Role:",
      localStorage.getItem("assessment_role")
    );

    console.log(
      "Stored Description:",
      localStorage.getItem("assessment_description")
    );

    const skillsList =
      description
        .split(',')
        .map(s => s.trim())
        .filter(Boolean);

    await selectCareer(
      role,
      description,
      skillsList,
      time
    );

    console.log(
      "assessment_role:",
      localStorage.getItem("assessment_role")
    );

    console.log(
      "assessment_description:",
      localStorage.getItem("assessment_description")
    );

    navigate('/assessment');
  };

  const handleExplorerSelect = async (
    selectedRole: string,
    selectedDesc: string,
    selectedSkills: string[]
  ) => {

    localStorage.setItem(
      "assessment_role",
      selectedRole
    );

    localStorage.setItem(
      "assessment_description",
      selectedDesc
    );

    await selectCareer(
      selectedRole,
      selectedDesc,
      selectedSkills,
      30
    );

    console.log(
      "assessment_role:",
      localStorage.getItem("assessment_role")
    );

    console.log(
      "assessment_description:",
      localStorage.getItem("assessment_description")
    );

    setIsExplorerOpen(false);

    navigate('/assessment');
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-slate-50 font-sans relative">
      {/* Background Gradients */}
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(6,182,212,0.08)_0%,transparent_60%)]" />
      <div className="absolute top-20 left-20 w-96 h-96 bg-cyan-500/5 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute bottom-20 right-20 w-96 h-96 bg-purple-500/5 rounded-full blur-3xl pointer-events-none" />

      <div className="max-w-4xl w-full relative z-10">
        <div className="text-center mb-10">
          <span className="text-xs font-bold text-indigo-600 uppercase tracking-widest bg-indigo-500/10 px-3.5 py-1 rounded-full">
            AI Roadmap Configuration
          </span>
          <h2 className="text-2xl font-black text-slate-900 mt-4">Choose Your Placement Career Track</h2>
          <p className="text-sm text-slate-350 mt-2 max-w-lg mx-auto">
            Select a pathway to generate your syllabus topics, coding challenges, and mock interview scoreboards.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          {/* Card 1: I Know My Role */}
          <div className="bg-white border border-slate-850 rounded-3xl p-8 backdrop-blur-xl flex flex-col justify-between shadow-2xl relative overflow-hidden group hover:border-indigo-600/30 transition-all duration-300">
            <div className="absolute top-0 right-0 w-32 h-32 bg-cyan-500/5 rounded-full blur-2xl pointer-events-none" />
            <div>
              <div className="flex items-center gap-3 mb-6">
                <div className="p-3 bg-indigo-500/10 rounded-2xl">
                  <CheckCircle2 className="h-6 w-6 text-indigo-600" />
                </div>
                <h3 className="text-lg font-black text-slate-900">I KNOW MY ROLE</h3>
              </div>
              <p className="text-xs text-slate-700 mb-6 leading-relaxed">
                Specify your custom job role, target core skills, and days remaining to take our automated classification test.
              </p>

              <form onSubmit={handleManualSubmit} className="space-y-4">
                <div>
                  <label className="block text-[10px] font-bold text-slate-700 uppercase tracking-wider mb-1.5">Job Role</label>
                  <input
                    type="text"
                    placeholder="e.g. Frontend Developer"
                    value={role}
                    onChange={e => setRole(e.target.value)}
                    className="w-full bg-white border border-slate-850 focus:border-indigo-600 text-xs text-slate-900 px-3.5 py-2.5 rounded-xl outline-none transition-colors placeholder:text-slate-350"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-bold text-slate-700 uppercase tracking-wider mb-1.5">Skills Description (comma separated)</label>
                  <textarea
                    placeholder="e.g. HTML, CSS, JavaScript, React"
                    value={description}
                    onChange={e => setDescription(e.target.value)}
                    rows={3}
                    className="w-full bg-white border border-slate-850 focus:border-indigo-600 text-xs text-slate-900 px-3.5 py-2.5 rounded-xl outline-none transition-colors resize-none placeholder:text-slate-355"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-bold text-slate-700 uppercase tracking-wider mb-1.5">Interview Time Remaining (Days)</label>
                  <input
                    type="number"
                    placeholder="30"
                    value={time || ''}
                    onChange={e => setTime(Math.max(1, parseInt(e.target.value) || 0))}
                    className="w-full bg-white border border-slate-850 focus:border-indigo-600 text-xs text-slate-900 px-3.5 py-2.5 rounded-xl outline-none transition-colors placeholder:text-slate-355"
                  />
                </div>
                {error && <p className="text-[10px] text-rose-500 font-semibold">{error}</p>}
              </form>
            </div>

            <button
              onClick={handleManualSubmit}
              className="w-full mt-6 py-3 px-4 bg-indigo-600 hover:bg-indigo-500 text-xs font-bold text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center justify-center gap-2 group transition-all cursor-pointer"
            >
              Continue to Assessment
              <ChevronRight className="h-4 w-4 group-hover:translate-x-0.5 transition-transform" />
            </button>
          </div>

          {/* Card 2: I Don't Know A Role */}
          <div className="bg-white border border-slate-850 rounded-3xl p-8 backdrop-blur-xl flex flex-col justify-between shadow-2xl relative overflow-hidden group hover:border-purple-500/30 transition-all duration-300">
            <div className="absolute top-0 right-0 w-32 h-32 bg-purple-500/5 rounded-full blur-2xl pointer-events-none" />
            <div>
              <div className="flex items-center gap-3 mb-6">
                <div className="p-3 bg-purple-500/10 rounded-2xl">
                  <HelpCircle className="h-6 w-6 text-purple-650" />
                </div>
                <h3 className="text-lg font-black text-slate-900">I DON'T KNOW A ROLE</h3>
              </div>
              <p className="text-xs text-slate-700 mb-6 leading-relaxed">
                Browse our curated inventory of 10 tech positions, examine salaries, required skills, and study path expectations.
              </p>

              <div className="bg-slate-5 border border-slate-850 rounded-2xl p-4 space-y-3.5">
                <div className="flex gap-3">
                  <Sparkles className="h-4.5 w-4.5 text-indigo-600 shrink-0 mt-0.5" />
                  <div>
                    <h4 className="text-xs font-bold text-slate-900">Interactive Job Profiler</h4>
                    <p className="text-[10px] text-slate-700 mt-0.5">Explore roles like Cloud Architect, DevOps, Frontend, and AI Engineer.</p>
                  </div>
                </div>
                <div className="flex gap-3">
                  <BookOpen className="h-4.5 w-4.5 text-purple-650 shrink-0 mt-0.5" />
                  <div>
                    <h4 className="text-xs font-bold text-slate-900">Instant Level Placement</h4>
                    <p className="text-[10px] text-slate-700 mt-0.5">Automatically assigns Beginner level status for fundamental learning.</p>
                  </div>
                </div>
                <div className="pt-3.5 border-t border-slate-850">
                  <h4 className="text-[10px] font-bold text-purple-650 uppercase tracking-wider mb-2">Specific Curated Roles</h4>
                  <div className="flex flex-wrap gap-1.5">
                    {CAREER_EXPLORER_ROLES.map(r => (
                      <span key={r.role} className="text-[9px] font-black bg-purple-500/10 text-purple-650 px-2 py-0.5 rounded-full border border-purple-500/10">
                        {r.role}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            <button
              onClick={() => setIsExplorerOpen(true)}
              className="w-full mt-6 py-3 px-4 bg-purple-650 hover:bg-purple-600 text-xs font-bold text-white rounded-xl shadow-lg shadow-purple-600/10 flex items-center justify-center gap-2 group transition-all cursor-pointer"
            >
              Open Career Explorer
              <ChevronRight className="h-4 w-4 group-hover:translate-x-0.5 transition-transform" />
            </button>
          </div>
        </div>
      </div>

      <CareerExplorerModal
        isOpen={isExplorerOpen}
        onClose={() => setIsExplorerOpen(false)}
        onSelectRole={handleExplorerSelect}
      />
    </div>
  );
};
export default CareerSelection;