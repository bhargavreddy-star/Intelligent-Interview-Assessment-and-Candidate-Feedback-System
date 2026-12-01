import React from 'react';
import { Flame, Zap, Award, Target, Star, Lock } from 'lucide-react';
import { useApp } from '../context/AppContext';

export const GamificationWidget: React.FC = () => {
  const { gamification } = useApp();

  const getBadgeIcon = (iconName: string, unlocked: boolean) => {
    const size = "h-5 w-5";
    const color = unlocked ? "text-indigo-400" : "text-slate-600";
    switch (iconName) {
      case 'Zap':
        return <Zap className={`${size} ${color}`} />;
      case 'Award':
        return <Award className={`${size} ${color}`} />;
      case 'Flame':
        return <Flame className={`${size} ${color}`} />;
      case 'Target':
        return <Target className={`${size} ${color}`} />;
      default:
        return <Star className={`${size} ${color}`} />;
    }
  };

  return (
    <div className="bg-slate-900/60 border border-slate-800/80 rounded-2xl p-6 backdrop-blur-xl">
      <h3 className="text-base font-bold text-white mb-4 flex items-center gap-2">
        <Award className="h-5 w-5 text-indigo-400" />
        Gamification & Achievements
      </h3>

      <div className="grid grid-cols-2 gap-4 mb-6">
        <div className="bg-slate-800/40 border border-slate-800/50 rounded-xl p-3 text-center">
          <div className="flex justify-center mb-1">
            <Flame className="h-6 w-6 text-amber-500 animate-pulse" />
          </div>
          <span className="block text-2xl font-black text-white">{gamification.streak}</span>
          <span className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">Day Streak</span>
        </div>

        <div className="bg-slate-800/40 border border-slate-800/50 rounded-xl p-3 text-center">
          <div className="flex justify-center mb-1">
            <Zap className="h-6 w-6 text-indigo-400" />
          </div>
          <span className="block text-2xl font-black text-white">{gamification.xp}</span>
          <span className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">Total XP</span>
        </div>
      </div>

      <div className="mb-4">
        <div className="flex justify-between text-xs font-semibold text-slate-400 mb-1">
          <span>Rank: <span className="text-indigo-400 font-bold">{gamification.rank}</span></span>
          <span>{gamification.xp % 500} / 500 XP to Next Rank</span>
        </div>
        <div className="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
          <div 
            className="bg-indigo-500 h-2 rounded-full transition-all duration-500" 
            style={{ width: `${((gamification.xp % 500) / 500) * 100}%` }}
          />
        </div>
      </div>

      <div className="space-y-3 mt-4">
        <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider">Badges Collection</h4>
        <div className="grid grid-cols-2 gap-2">
          {gamification.badges.map(badge => (
            <div
              key={badge.id}
              className={`p-2.5 rounded-xl border flex items-center gap-2 transition-all ${
                badge.unlocked
                  ? 'bg-indigo-900/10 border-indigo-500/30'
                  : 'bg-slate-900/40 border-slate-800/60 opacity-60'
              }`}
              title={badge.description}
            >
              <div className={`p-1.5 rounded-lg ${badge.unlocked ? 'bg-indigo-500/20' : 'bg-slate-800'}`}>
                {badge.unlocked ? getBadgeIcon(badge.icon, true) : <Lock className="h-4 w-4 text-slate-500" />}
              </div>
              <div className="min-w-0">
                <p className="text-xs font-bold text-white truncate">{badge.name}</p>
                <p className="text-[9px] text-slate-400 truncate">{badge.unlocked ? 'Unlocked' : 'Locked'}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
export default GamificationWidget;
