import React, { useState, useEffect, useRef } from 'react';

/**
 * TerminalLoaderOverlay
 * Minimalist Terminal Card canvas loader for Finch OS / Sovereign Studio.
 * Completely conceals the canvas preview iframe during LLM generation and Vite compilation,
 * preventing screen blinking and providing a smooth cinematic reveal transition.
 */
export default function TerminalLoaderOverlay({
  visible,
  loading,
  currentStep,
  activeStyleName = 'Neo-Brutalist Studio',
  promptSnippet = '',
  builderMode = 'website',
  onRevealComplete,
  onCancel,
  onDismiss
}) {
  const [elapsedMs, setElapsedMs] = useState(0);
  const [stage, setStage] = useState(0); // 0: init, 1: plan, 2: ast, 3: compile, 4: ready
  const [logs, setLogs] = useState([]);
  const [progress, setProgress] = useState(10);
  const [isFadingOut, setIsFadingOut] = useState(false);
  const startTimeRef = useRef(null);
  const timerIntervalRef = useRef(null);

  // Manage timer interval - run only while visible and loading
  useEffect(() => {
    if (!visible) {
      setElapsedMs(0);
      setStage(0);
      setProgress(10);
      setLogs([]);
      setIsFadingOut(false);
      startTimeRef.current = null;
      if (timerIntervalRef.current) {
        clearInterval(timerIntervalRef.current);
        timerIntervalRef.current = null;
      }
      return;
    }

    if (loading) {
      if (!startTimeRef.current) {
        startTimeRef.current = Date.now();
      }
      if (!timerIntervalRef.current) {
        timerIntervalRef.current = setInterval(() => {
          if (startTimeRef.current) {
            setElapsedMs(Date.now() - startTimeRef.current);
          }
        }, 50);
      }
    } else {
      // Stop timer when loading completes
      if (timerIntervalRef.current) {
        clearInterval(timerIntervalRef.current);
        timerIntervalRef.current = null;
      }
    }

    return () => {
      if (timerIntervalRef.current) {
        clearInterval(timerIntervalRef.current);
        timerIntervalRef.current = null;
      }
    };
  }, [visible, loading]);

  // Stage progression and reveal transition
  useEffect(() => {
    if (!visible) return;

    if (loading) {
      setIsFadingOut(false);
      if (!currentStep || currentStep.stage === 'planning') {
        setStage(1);
        setProgress(prev => Math.max(prev, 25));
        setLogs(prev => [
          ...prev.slice(-4),
          `> [ARCHITECT] Initializing ${builderMode} architecture...`,
          `> [STYLE] Applying token system: "${activeStyleName}"`
        ]);
      } else if (currentStep.stage === 'dag' || currentStep.stage === 'llm') {
        setStage(2);
        setProgress(prev => Math.max(prev, 55));
        setLogs(prev => [
          ...prev.slice(-4),
          `> [LLM] Synthesizing component hierarchy & responsive sections...`,
          promptSnippet ? `> [PROMPT] "${promptSnippet.slice(0, 45)}..."` : `> [AST] Generating JSX layout tree...`
        ]);
      } else if (currentStep.stage === 'ast') {
        setStage(3);
        setProgress(prev => Math.max(prev, 85));
        setLogs(prev => [
          ...prev.slice(-4),
          `> [AST] Injecting semantic nodes into canvas AST...`,
          `> [VITE] Compiling client-side modules & Tailwind CSS...`
        ]);
      }
    } else if (visible && !loading) {
      // Backend finished generation! Transition to ready state
      const finalSeconds = startTimeRef.current
        ? ((Date.now() - startTimeRef.current) / 1000).toFixed(1)
        : (elapsedMs / 1000).toFixed(1);

      setStage(4);
      setProgress(100);
      setLogs(prev => [
        ...prev.slice(-4),
        `> [VITE] Hot modules compiled successfully in ${finalSeconds}s`,
        `> [CANVAS] DOM mounted. Revealing preview...`
      ]);

      // Trigger smooth reveal fade-out after brief settle buffer
      const settleTimer = setTimeout(() => {
        setIsFadingOut(true);
        const fadeTimer = setTimeout(() => {
          if (onRevealComplete) onRevealComplete();
        }, 700);
        return () => clearTimeout(fadeTimer);
      }, 500);

      return () => clearTimeout(settleTimer);
    }
  }, [visible, loading, currentStep, activeStyleName, promptSnippet, builderMode, onRevealComplete]);

  if (!visible) return null;

  const seconds = (elapsedMs / 1000).toFixed(1);

  const steps = [
    {
      id: 1,
      title: 'Design System & Style Rules',
      detail: activeStyleName || 'Standard Blueprint',
      done: stage >= 2,
      active: stage === 1
    },
    {
      id: 2,
      title: 'Multi-Page Route Hierarchy',
      detail: builderMode === 'tool' ? 'Form & Data Bindings' : 'Navigation & Hero Layout',
      done: stage >= 3,
      active: stage === 2
    },
    {
      id: 3,
      title: 'Component AST & Code Synthesis',
      detail: 'Tailwind CSS & JSX Elements',
      done: stage >= 4,
      active: stage === 3
    },
    {
      id: 4,
      title: 'Vite Ingestion & Canvas Mounting',
      detail: stage === 4 ? 'DOM Mounted & Ready' : 'Hot Module Compilation',
      done: stage === 4,
      active: stage === 3 && !loading
    }
  ];

  return (
    <div
      className={`absolute inset-0 z-30 flex flex-col items-center justify-center p-6 select-none transition-all duration-700 ease-out bg-[#0B0B0C] ${
        isFadingOut
          ? 'opacity-0 scale-[1.02] filter blur-sm pointer-events-none'
          : 'opacity-100 scale-100 pointer-events-auto'
      }`}
      style={{
        backgroundImage: `
          radial-gradient(circle at 50% 50%, rgba(255, 119, 89, 0.08) 0%, transparent 65%),
          linear-gradient(rgba(255, 255, 255, 0.03) 1px, transparent 1px),
          linear-gradient(90deg, rgba(255, 255, 255, 0.03) 1px, transparent 1px)
        `,
        backgroundSize: '100% 100%, 28px 28px, 28px 28px'
      }}
    >
      {/* Minimalist Terminal Card */}
      <div className="w-full max-w-[480px] bg-[#121214]/95 backdrop-blur-2xl border border-[#242429] rounded-xl shadow-[0_24px_70px_rgba(0,0,0,0.85),0_0_0_1px_rgba(255,255,255,0.06)] overflow-hidden flex flex-col transition-all duration-300">
        
        {/* Terminal Window Bar */}
        <div className="px-4 py-3 bg-[#0E0E10] border-b border-[#242429] flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-[#FF5F56]/80 inline-block shadow-sm" />
            <span className="w-2.5 h-2.5 rounded-full bg-[#FFBD2E]/80 inline-block shadow-sm" />
            <span className="w-2.5 h-2.5 rounded-full bg-[#27C93F]/80 inline-block shadow-sm" />
            <span className="ml-2 font-mono text-[11px] font-semibold text-gray-300 tracking-wider">
              FINCH ARCHITECT <span className="text-gray-600">// v2.4</span>
            </span>
          </div>

          <div className="flex items-center gap-2">
            <span className="font-mono text-[11px] text-gray-500 tabular-nums font-medium">
              {seconds}s
            </span>
            <div
              className={`px-2 py-0.5 rounded text-[10px] font-mono uppercase tracking-wider font-semibold flex items-center gap-1.5 transition-colors ${
                stage === 4
                  ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30'
                  : 'bg-[#FF3366]/15 text-[#FF3366] border border-[#FF3366]/30'
              }`}
            >
              {stage === 4 ? (
                <>
                  <svg className="w-2.5 h-2.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                  </svg>
                  <span>READY</span>
                </>
              ) : (
                <>
                  <span className="w-1.5 h-1.5 rounded-full bg-[#FF3366] animate-ping" />
                  <span>BUILDING</span>
                </>
              )}
            </div>

            {loading && onCancel && (
              <button
                type="button"
                onClick={onCancel}
                className="px-2 py-0.5 rounded text-[10px] font-mono text-red-400 hover:text-white bg-red-950/40 hover:bg-red-900/60 border border-red-500/30 transition-colors"
                title="Stop generation"
              >
                Stop
              </button>
            )}

            {onDismiss && (
              <button
                type="button"
                onClick={onDismiss}
                className="w-5 h-5 rounded flex items-center justify-center text-gray-400 hover:text-white hover:bg-white/10 transition-colors text-xs ml-1"
                title="Minimize to background"
              >
                ✕
              </button>
            )}
          </div>
        </div>

        {/* Pipeline Checklist */}
        <div className="p-5 space-y-3.5 bg-[#121214]">
          <div className="space-y-2.5">
            {steps.map(step => (
              <div
                key={step.id}
                className={`flex items-center justify-between p-2.5 rounded-lg border transition-all duration-300 ${
                  step.done
                    ? 'bg-emerald-950/10 border-emerald-500/20 text-gray-200'
                    : step.active
                    ? 'bg-[#18181C] border-[#FF3366]/40 text-white shadow-[0_0_15px_rgba(255,51,102,0.08)]'
                    : 'bg-white/[0.02] border-white/5 text-gray-500 opacity-60'
                }`}
              >
                <div className="flex items-center gap-3">
                  <div
                    className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-mono font-bold transition-colors ${
                      step.done
                        ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40'
                        : step.active
                        ? 'bg-[#FF3366]/20 text-[#FF3366] border border-[#FF3366]/50 animate-pulse'
                        : 'bg-white/5 text-gray-600 border border-white/10'
                    }`}
                  >
                    {step.done ? (
                      <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                      </svg>
                    ) : step.active ? (
                      <svg className="w-3 h-3 animate-spin" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                      </svg>
                    ) : (
                      step.id
                    )}
                  </div>
                  <span className={`text-[12px] font-medium font-sans ${step.active ? 'text-white' : ''}`}>
                    {step.title}
                  </span>
                </div>

                <span
                  className={`text-[11px] font-mono px-2 py-0.5 rounded ${
                    step.done
                      ? 'text-emerald-400/90 bg-emerald-500/10'
                      : step.active
                      ? 'text-[#FF3366] bg-[#FF3366]/10'
                      : 'text-gray-600'
                  }`}
                >
                  {step.detail}
                </span>
              </div>
            ))}
          </div>

          {/* Activity Log Terminal Stream */}
          <div className="mt-4 p-3 bg-[#0B0B0C] border border-[#242429] rounded-lg font-mono text-[11px] space-y-1 text-gray-400 min-h-[72px] flex flex-col justify-end overflow-hidden">
            {logs.slice(-3).map((log, index) => (
              <div
                key={index}
                className={`truncate transition-opacity duration-200 ${
                  index === logs.slice(-3).length - 1 ? 'text-gray-200' : 'text-gray-600'
                }`}
              >
                {log}
              </div>
            ))}
            <div className="flex items-center gap-1 text-[#FF3366] text-[10px] pt-0.5">
              <span>▋</span>
              <span className="text-gray-500 text-[10px]">
                {stage === 4 ? 'Build verified' : 'Synthesizing layout...'}
              </span>
            </div>
          </div>
        </div>

        {/* Dismiss to background banner */}
        {onDismiss && stage !== 4 && (
          <div className="px-5 py-2.5 bg-[#0E0E10] border-t border-[#242429] flex items-center justify-between text-[11px]">
            <span className="text-gray-500 font-mono text-[10px]">Generating layout in background</span>
            <button
              type="button"
              onClick={onDismiss}
              className="text-[#ff7759] hover:underline flex items-center gap-1 font-mono text-[11px] cursor-pointer"
            >
              <span>View live canvas</span>
              <span>→</span>
            </button>
          </div>
        )}

        {/* Animated Gradient Progress Line */}
        <div className="w-full h-1 bg-[#18181B] relative overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-[#FF3366] via-purple-500 to-[#FF3366] transition-all duration-300 ease-out"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>
    </div>
  );
}
