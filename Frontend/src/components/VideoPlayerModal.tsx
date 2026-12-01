import React from 'react';
import { X, Play, Info } from 'lucide-react';

interface VideoPlayerModalProps {
  isOpen: boolean;
  onClose: () => void;
  videoUrl?: string;
  topicTitle?: string;
}

export const VideoPlayerModal: React.FC<VideoPlayerModalProps> = ({
  isOpen,
  onClose,
  videoUrl = "https://www.youtube.com/embed/dQw4w9WgXcQ",
  topicTitle = "Core Concept Study"
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div 
        className="absolute inset-0 bg-slate-950/80 backdrop-blur-md transition-opacity" 
        onClick={onClose}
      />

      {/* Modal */}
      <div className="relative bg-slate-900 border border-slate-800 rounded-3xl w-full max-w-3xl overflow-hidden shadow-2xl z-10 animate-in fade-in zoom-in-95 duration-200">
        <div className="p-6 border-b border-slate-800 flex justify-between items-center bg-slate-900/60">
          <div>
            <span className="text-[10px] text-indigo-400 uppercase tracking-widest font-black flex items-center gap-1">
              <Play className="h-3 w-3 fill-indigo-400" /> AI Video Lesson Recommendation
            </span>
            <h3 className="text-lg font-extrabold text-white mt-1">{topicTitle} Re-study Course</h3>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-white bg-slate-800/80 rounded-xl hover:bg-slate-700/80 transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="relative aspect-video w-full bg-slate-950">
          <iframe
            className="absolute inset-0 w-full h-full border-0"
            src={`${videoUrl}?autoplay=1`}
            title="AI Recommended Video Lesson"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
            allowFullScreen
          />
        </div>

        <div className="p-5 bg-slate-800/40 border-t border-slate-800 flex items-start gap-3">
          <div className="p-2 bg-indigo-500/10 rounded-xl flex-shrink-0 mt-0.5">
            <Info className="h-5 w-5 text-indigo-400" />
          </div>
          <div>
            <h4 className="text-sm font-bold text-white">Why are you seeing this video?</h4>
            <p className="text-xs text-slate-400 mt-1 leading-relaxed">
              Based on your quiz score under 80%, the AI system analyzed that reviewing this topic's visual implementation and detailed walkthrough will help consolidate your coding practice and conceptual understanding before you retry.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
export default VideoPlayerModal;
