import React, { useState } from 'react';
import { Bell, X, Info, CheckCircle, AlertTriangle, Award } from 'lucide-react';
import { useApp } from '../context/AppContext';

export const NotificationDropdown: React.FC = () => {
  const { notifications, removeNotification } = useApp();
  const [isOpen, setIsOpen] = useState(false);

  const getIcon = (type: string) => {
    switch (type) {
      case 'success':
        return <CheckCircle className="h-5 w-5 text-emerald-400" />;
      case 'warning':
        return <AlertTriangle className="h-5 w-5 text-amber-400" />;
      case 'achievement':
        return <Award className="h-5 w-5 text-purple-400" />;
      default:
        return <Info className="h-5 w-5 text-blue-400" />;
    }
  };

  return (
    <div className="relative">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="relative p-2 text-slate-300 hover:text-white bg-slate-800/50 hover:bg-slate-700/50 border border-slate-700/50 rounded-xl transition-all"
        id="notification-btn"
      >
        <Bell className="h-5 w-5" />
        {notifications.length > 0 && (
          <span className="absolute top-1.5 right-1.5 flex h-2 w-2 rounded-full bg-indigo-500 animate-pulse" />
        )}
      </button>

      {isOpen && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setIsOpen(false)} />
          <div className="absolute right-0 mt-3 w-80 sm:w-96 bg-slate-900/95 border border-slate-700/60 rounded-2xl shadow-2xl backdrop-blur-xl z-50 overflow-hidden animate-in fade-in-50 zoom-in-95 duration-150">
            <div className="px-4 py-3 bg-slate-800/40 border-b border-slate-800 flex justify-between items-center">
              <span className="text-sm font-semibold text-white">Notifications</span>
              <span className="text-xs bg-indigo-600/30 text-indigo-400 px-2 py-0.5 rounded-full font-medium">
                {notifications.length} New
              </span>
            </div>

            <div className="max-h-[360px] overflow-y-auto">
              {notifications.length === 0 ? (
                <div className="py-8 px-4 text-center text-slate-400 text-sm">
                  No new alerts. You're all caught up!
                </div>
              ) : (
                notifications.map(notif => (
                  <div
                    key={notif.id}
                    className="p-4 border-b border-slate-800/50 hover:bg-slate-800/30 flex gap-3 transition-colors relative group"
                  >
                    <div className="flex-shrink-0 mt-0.5">{getIcon(notif.type)}</div>
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-semibold text-white">{notif.title}</p>
                      <p className="text-xs text-slate-400 mt-0.5 leading-relaxed">{notif.message}</p>
                      <span className="text-[10px] text-slate-500 mt-1 block">{notif.time}</span>
                    </div>
                    <button
                      onClick={() => removeNotification(notif.id)}
                      className="text-slate-500 hover:text-white absolute right-3 top-3 opacity-0 group-hover:opacity-100 transition-opacity"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
export default NotificationDropdown;
