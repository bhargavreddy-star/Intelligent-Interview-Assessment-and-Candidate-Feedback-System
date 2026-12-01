import React, { useState } from 'react';
import { X, Search, Briefcase, Award, GraduationCap, Check } from 'lucide-react';
import { CAREER_EXPLORER_ROLES } from '../data/mockData';

interface CareerExplorerModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectRole: (role: string, description: string, skills: string[]) => void;
}

export const CareerExplorerModal: React.FC<CareerExplorerModalProps> = ({
  isOpen,
  onClose,
  onSelectRole
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedDetailsRole, setSelectedDetailsRole] = useState<string | null>(null);

  if (!isOpen) return null;

  const filteredRoles = CAREER_EXPLORER_ROLES.filter(r =>
    r.role.toLowerCase().includes(searchQuery.toLowerCase()) ||
    r.skills.some(s => s.toLowerCase().includes(searchQuery.toLowerCase()))
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-slate-950/80 backdrop-blur-md transition-opacity" 
        onClick={onClose}
      />

      {/* Modal Container */}
      <div className="relative bg-slate-900 border border-slate-800 rounded-3xl w-full max-w-5xl h-[85vh] flex flex-col shadow-2xl z-10 animate-in fade-in zoom-in-95 duration-200 overflow-hidden">
        {/* Header */}
        <div className="p-6 border-b border-slate-800 flex justify-between items-center bg-slate-900/60">
          <div>
            <h3 className="text-xl font-extrabold text-slate-900">Career Explorer AI</h3>
            <p className="text-xs text-slate-700 mt-1">Discover your perfect career track and view simulated roadmap insights.</p>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-white bg-slate-800/80 rounded-xl hover:bg-slate-700/80 transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Search & Filter Bar */}
        <div className="px-6 py-4 bg-slate-800/20 border-b border-slate-800 flex items-center gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
            <input
              type="text"
              placeholder="Search careers, e.g. React, Cyber, Python, Cloud..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              className="w-full bg-slate-950/50 border border-slate-800 hover:border-slate-700 focus:border-indigo-500 text-sm text-white pl-10 pr-4 py-2.5 rounded-xl outline-none transition-colors placeholder:text-slate-500"
            />
          </div>
        </div>

        {/* Grid Content */}
        <div className="flex-1 overflow-y-auto p-6 bg-slate-950/20">
          {filteredRoles.length === 0 ? (
            <div className="text-center py-16">
              <p className="text-slate-700 text-sm font-medium">No career profiles match your search filters.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredRoles.map(role => {
                const isExpanded = selectedDetailsRole === role.role;
                return (
                  <div
                    key={role.role}
                    className={`p-5 rounded-2xl border transition-all duration-200 ${
                      isExpanded 
                        ? 'bg-slate-900 border-indigo-500/40 shadow-xl' 
                        : 'bg-slate-900/50 border-slate-800/80 hover:border-slate-700 hover:bg-slate-900/85'
                    }`}
                  >
                    <div className="flex justify-between items-start">
                      <div>
                        <div className="flex items-center gap-2">
                          <Briefcase className="h-4.5 w-4.5 text-indigo-400" />
                          <h4 className="text-base font-bold text-slate-900">{role.role}</h4>
                        </div>
                        <p className="text-xs text-slate-700 mt-2 leading-relaxed">{role.description}</p>
                      </div>
                    </div>

                    {/* Quick Tech Badges */}
                    <div className="flex flex-wrap gap-1.5 mt-3">
                      {role.skills.slice(0, 4).map(skill => (
                        <span key={skill} className="text-[10px] font-semibold bg-indigo-500/10 text-indigo-400 px-2.5 py-0.5 rounded-full">
                          {skill}
                        </span>
                      ))}
                      {role.skills.length > 4 && (
                        <span className="text-[10px] font-semibold bg-slate-800 text-slate-700 px-2 py-0.5 rounded-full">
                          +{role.skills.length - 4} more
                        </span>
                      )}
                    </div>

                    {/* Detailed info section toggled by Learn More */}
                    {isExpanded && (
                      <div className="mt-4 pt-4 border-t border-slate-800 space-y-3 animate-in slide-in-from-top-2 duration-200">
                        <div>
                          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1">
                            <GraduationCap className="h-3.5 w-3.5 text-indigo-400" /> Syllabus Roadmap
                          </span>
                          <p className="text-xs text-slate-700 mt-1">{role.learningPath}</p>
                        </div>
                        <div>
                          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1">
                            <Award className="h-3.5 w-3.5 text-indigo-400" /> Career Opportunities
                          </span>
                          <p className="text-xs text-indigo-300/90 font-medium mt-1">{role.opportunities}</p>
                        </div>
                        <div>
                          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Full Skills Inventory</span>
                          <div className="flex flex-wrap gap-1 mt-1">
                            {role.skills.map(s => (
                              <span key={s} className="text-[9px] bg-slate-800 text-slate-700 px-2 py-0.5 rounded-md">
                                {s}
                              </span>
                            ))}
                          </div>
                        </div>
                      </div>
                    )}

                    {/* Actions */}
                    <div className="flex gap-2.5 mt-4 pt-3 border-t border-slate-800/40">
                      <button
                        onClick={() => setSelectedDetailsRole(isExpanded ? null : role.role)}
                        className="flex-1 text-center py-2 text-xs font-semibold bg-slate-800 hover:bg-slate-700/80 border border-slate-700/60 text-slate-700 rounded-xl transition-all"
                      >
                        {isExpanded ? 'Less Info' : 'Learn More'}
                      </button>
                      <button
                        onClick={() => onSelectRole(role.role, role.description, role.skills)}
                        className="flex-1 text-center py-2 text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl shadow-lg shadow-indigo-600/10 flex items-center justify-center gap-1.5 transition-all"
                      >
                        <Check className="h-3.5 w-3.5" /> Select Role
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
export default CareerExplorerModal;