import React from 'react';
import type { TelemetryData } from '../types';

export interface CozmoSpatialSidebarProps {
  telemetry: TelemetryData;
  onResetSimulation: () => void;
  onResetBlocks: () => void;
  onPlanPath: () => void;
  onDeleteBlock: (blockId: string) => void;
  onToggleAnchorLock: (label: string, isLocked: boolean) => void;
  onSimulateDock: () => void;
  onDeleteAnchor: (label: string) => void;
}

export const CozmoSpatialSidebar: React.FC<CozmoSpatialSidebarProps> = ({
  telemetry,
  onResetSimulation,
  onResetBlocks,
  onPlanPath,
  onDeleteBlock,
  onToggleAnchorLock,
  onSimulateDock,
  onDeleteAnchor,
}) => {
  return (
    <div className="w-full lg:w-1/3 min-w-0 flex flex-col gap-5 min-h-[580px]">
      {/* Card 1: Bidirectional A* & Light Cubes */}
      <div className="theme-card rounded-3xl p-5 shadow-[0_24px_64px_rgba(0,0,0,0.85)] flex flex-col gap-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-white/[0.08]">
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold font-mono tracking-wider text-amber-300 flex items-center gap-1.5">
              LIGHT CUBES
            </span>
            <span className="theme-badge px-2 py-0.5 rounded-md text-[10px] font-mono text-emerald-400">
              50mm BUFFER
            </span>
          </div>
          <div className="dock-nav-bar">
            <button onClick={onResetSimulation} className="dock-btn dock-btn-amber h-6 px-2 text-[10px]" title="Reset Cozmo pose to origin (0, 0, 0°)">
              Reset Pose
            </button>
            <button onClick={onResetBlocks} className="dock-btn h-6 px-2 text-[10px]" title="Reset default 3-cube layout">
              Reset Cubes
            </button>
            <button onClick={onPlanPath} className="dock-btn dock-btn-active h-6 px-2 text-[10px]" title="Recalculate Two-Way A* Path">
              Replan
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2 max-h-[140px] overflow-y-auto pr-1">
          {(telemetry.blocks || []).map((blk) => (
            <div
              key={blk.id}
              className="flex items-center justify-between bg-white/[0.02] border border-white/[0.07] p-2.5 rounded-xl text-xs font-mono hover:border-white/[0.18] transition"
            >
              <div className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-sm bg-cyan-400 shadow-[0_0_6px_rgba(6,182,212,0.6)]" />
                <span className="text-white font-semibold">{blk.label}</span>
                <span className="text-[10px] text-slate-400">
                  ({(blk.x / 10).toFixed(1)}, {(blk.y / 10).toFixed(1)})cm
                </span>
              </div>
              <button
                onClick={() => onDeleteBlock(blk.id)}
                className="w-7 h-7 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 border border-transparent hover:border-rose-500/30 flex items-center justify-center transition-all cursor-pointer select-none active:scale-90"
                title="Remove Block"
              >
                <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="18" y1="6" x2="6" y2="18" />
                  <line x1="6" y1="6" x2="18" y2="18" />
                </svg>
              </button>
            </div>
          ))}
        </div>

        <div className="bg-black/40 p-3 rounded-2xl border border-white/[0.08] text-[10px] font-mono text-slate-300 grid grid-cols-2 gap-2 shadow-inner">
          <div>
            <span className="text-slate-500">2-Way Waypoints:</span>{' '}
            <span className="text-cyan-300 font-bold">{telemetry.path?.length || 0} pts</span>
          </div>
          <div>
            <span className="text-slate-500">Path Length:</span>{' '}
            <span className="text-white font-bold">{((telemetry.path_info?.total_length_mm || 0) / 10).toFixed(1)} cm</span>
          </div>
          <div>
            <span className="text-slate-500">Safety Buffer:</span>{' '}
            <span className="text-emerald-400 font-bold">5.0 cm (50mm)</span>
          </div>
          <div>
            <span className="text-slate-500">Compute Time:</span>{' '}
            <span className="text-amber-300 font-bold">{telemetry.path_info?.execution_time_ms || 1.8} ms</span>
          </div>
        </div>
      </div>

      {/* Card 2: Persistent Visual Anchors & Neural Memory */}
      <div className="theme-card rounded-3xl p-5 shadow-[0_24px_64px_rgba(0,0,0,0.85)] flex flex-col flex-1">
        <div className="flex items-center justify-between pb-3 border-b border-white/[0.08] mb-3">
          <span className="text-xs font-bold text-white flex items-center gap-1.5 font-mono tracking-wider">
            <svg className="w-3.5 h-3.5 text-amber-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" />
            </svg>
            <span>NEURAL VISUAL ANCHORS</span>
          </span>
          <span className="theme-badge px-2.5 py-0.5 rounded-md text-[10px] text-slate-400 font-mono">
            {telemetry.anchors.length} Registered
          </span>
        </div>

        <div className="flex-1 overflow-y-auto pr-1 space-y-2">
          {telemetry.anchors.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-6 text-slate-500 font-mono text-xs">
              <svg className="w-8 h-8 text-slate-600 mb-2 opacity-60" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <circle cx="12" cy="12" r="10" />
                <line x1="12" y1="8" x2="12" y2="12" />
                <line x1="12" y1="16" x2="12.01" y2="16" />
              </svg>
              <p className="text-slate-400 font-semibold mb-1">No Neural Anchors Yet</p>
              <p className="text-[11px] text-slate-500">Click anywhere on the live camera stream to register an object landmark.</p>
            </div>
          ) : (
            telemetry.anchors.map((anchor) => (
              <div
                key={anchor.label}
                className="flex items-center justify-between bg-white/[0.02] border border-white/[0.07] hover:border-white/[0.18] p-3 rounded-2xl text-xs transition-all"
              >
                <div className="flex flex-col gap-0.5">
                  <div className="flex items-center gap-1.5">
                    <span className="text-white font-semibold text-xs font-mono">{anchor.label}</span>
                    {anchor.is_locked && (
                      <span className="theme-badge px-1.5 py-0.2 rounded text-[9px] font-mono text-amber-300 border border-amber-500/40">
                        LOCKED
                      </span>
                    )}
                  </div>
                  <span className="text-[10px] text-slate-400 font-mono">
                    ({(anchor.x / 10).toFixed(1)}, {(anchor.y / 10).toFixed(1)})cm
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  {anchor.label.toLowerCase().includes('charger') && (
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => onToggleAnchorLock(anchor.label, Boolean(anchor.is_locked))}
                        className={`dock-btn ${anchor.is_locked ? 'dock-btn-amber dock-btn-active' : ''} h-6 px-1.5 text-[10px]`}
                        title={anchor.is_locked ? 'Click to unlock location' : 'Click to lock location'}
                      >
                        {anchor.is_locked ? '🔒' : '🔓'}
                      </button>
                      <button
                        onClick={onSimulateDock}
                        className="dock-btn dock-btn-emerald dock-btn-active h-6 px-2 text-[10px]"
                        title="Navigate to charger along 2-way A* trajectory"
                      >
                        Dock
                      </button>
                    </div>
                  )}
                  <button
                    onClick={() => onDeleteAnchor(anchor.label)}
                    className="w-7 h-7 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 border border-transparent hover:border-rose-500/30 flex items-center justify-center transition-all cursor-pointer select-none active:scale-90"
                    title="Delete Anchor"
                  >
                    <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <line x1="18" y1="6" x2="6" y2="18" />
                      <line x1="6" y1="6" x2="18" y2="18" />
                    </svg>
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
