import React from 'react';
import type { TelemetryData } from '../types';

export interface CozmoPilotDeckProps {
  telemetry: TelemetryData;
  pressedKeys: Set<string>;
  onStartDrive: (direction: string) => void;
  onStopDrive: () => void;
  onTiltHead: (angleDeg: number) => void;
  onSimulateDock: () => void;
}

export const CozmoPilotDeck: React.FC<CozmoPilotDeckProps> = ({
  telemetry,
  pressedKeys,
  onStartDrive,
  onStopDrive,
  onTiltHead,
  onSimulateDock,
}) => {
  const isForwardActive = pressedKeys.has('w') || pressedKeys.has('arrowup');
  const isBackwardActive = pressedKeys.has('s') || pressedKeys.has('arrowdown');
  const isLeftActive = pressedKeys.has('a') || pressedKeys.has('arrowleft');
  const isRightActive = pressedKeys.has('d') || pressedKeys.has('arrowright');

  return (
    <div className="lg:col-span-5 flex flex-col">
      <div className="theme-card rounded-3xl p-6 flex flex-col justify-between flex-1 shadow-[0_24px_64px_rgba(0,0,0,0.85)]">
        <div>
          <div className="flex items-center justify-between border-b border-white/[0.08] pb-3 mb-5">
            <div className="flex items-center gap-2.5">
              <div className="theme-icon-box w-8 h-8 rounded-xl flex items-center justify-center">
                <svg className="w-4 h-4 text-current" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <polygon points="5 3 19 12 5 21 5 3" />
                </svg>
              </div>
              <div>
                <h3 className="text-sm font-bold text-white tracking-wide font-mono">KINEMATICS PILOT DECK</h3>
                <p className="text-[10px] text-slate-400 font-mono tracking-wider">MOTOR DRIVE &amp; HEAD PITCH</p>
              </div>
            </div>
            <span className="theme-badge px-2.5 py-1 rounded-md text-[10px] font-mono text-cyan-300">
              20Hz DIRECT
            </span>
          </div>

          {/* Tactile Virtual D-Pad */}
          <div className="flex flex-col items-center justify-center my-4">
            <div className="flex flex-col items-center gap-2">
              <button
                onPointerDown={() => onStartDrive('forward')}
                onPointerUp={onStopDrive}
                onPointerLeave={onStopDrive}
                className={`theme-btn w-14 h-14 rounded-2xl flex flex-col items-center justify-center font-bold text-sm text-white transition-all cursor-pointer select-none active:scale-95 ${
                  isForwardActive ? 'dock-btn-active scale-105' : 'hover:scale-105'
                }`}
                title="Drive Forward (W / Up Arrow)"
              >
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="18 15 12 9 6 15" />
                </svg>
                <span className="text-[9px] font-mono text-slate-400 mt-0.5 font-bold">W</span>
              </button>

              <div className="flex items-center gap-2">
                <button
                  onPointerDown={() => onStartDrive('left')}
                  onPointerUp={onStopDrive}
                  onPointerLeave={onStopDrive}
                  className={`theme-btn w-14 h-14 rounded-2xl flex flex-col items-center justify-center font-bold text-sm text-white transition-all cursor-pointer select-none active:scale-95 ${
                    isLeftActive ? 'dock-btn-active scale-105' : 'hover:scale-105'
                  }`}
                  title="Turn Left (A / Left Arrow)"
                >
                  <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="15 18 9 12 15 6" />
                  </svg>
                  <span className="text-[9px] font-mono text-slate-400 mt-0.5 font-bold">A</span>
                </button>

                <button
                  onClick={onStopDrive}
                  className="w-14 h-14 rounded-2xl bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/50 text-rose-300 flex flex-col items-center justify-center font-bold text-xs transition cursor-pointer select-none active:scale-90 shadow-lg"
                  title="Emergency Brake (Space / X)"
                >
                  <svg className="w-5 h-5 fill-current" viewBox="0 0 24 24">
                    <rect x="4" y="4" width="16" height="16" rx="2" />
                  </svg>
                  <span className="text-[8px] font-mono text-rose-300 mt-0.5 font-bold">STOP</span>
                </button>

                <button
                  onPointerDown={() => onStartDrive('right')}
                  onPointerUp={onStopDrive}
                  onPointerLeave={onStopDrive}
                  className={`theme-btn w-14 h-14 rounded-2xl flex flex-col items-center justify-center font-bold text-sm text-white transition-all cursor-pointer select-none active:scale-95 ${
                    isRightActive ? 'dock-btn-active scale-105' : 'hover:scale-105'
                  }`}
                  title="Turn Right (D / Right Arrow)"
                >
                  <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="9 18 15 12 9 6" />
                  </svg>
                  <span className="text-[9px] font-mono text-slate-400 mt-0.5 font-bold">D</span>
                </button>
              </div>

              <button
                onPointerDown={() => onStartDrive('backward')}
                onPointerUp={onStopDrive}
                onPointerLeave={onStopDrive}
                className={`theme-btn w-14 h-14 rounded-2xl flex flex-col items-center justify-center font-bold text-sm text-white transition-all cursor-pointer select-none active:scale-95 ${
                  isBackwardActive ? 'dock-btn-active scale-105' : 'hover:scale-105'
                }`}
                title="Drive Backward (S / Down Arrow)"
              >
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="6 9 12 15 18 9" />
                </svg>
                <span className="text-[9px] font-mono text-slate-400 mt-0.5 font-bold">S</span>
              </button>
            </div>
          </div>

          {/* Head Tilt Presets */}
          <div className="mt-4 pt-4 border-t border-white/[0.08]">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-mono font-semibold text-slate-300">HEAD PITCH CONTROL</span>
              <span className="text-xs font-mono font-bold text-white">
                {(telemetry.robot.head_pitch_deg ?? 15) >= 0 ? `+${telemetry.robot.head_pitch_deg ?? 15}` : telemetry.robot.head_pitch_deg}°
              </span>
            </div>
            <div className="dock-nav-bar w-full justify-between">
              <button onClick={() => onTiltHead(-20)} className="dock-btn flex-1 h-7 text-[10px]">
                -20° Floor
              </button>
              <button onClick={() => onTiltHead(0)} className="dock-btn flex-1 h-7 text-[10px]">
                0° Level
              </button>
              <button onClick={() => onTiltHead(15)} className="dock-btn flex-1 h-7 text-[10px]">
                +15° Horizon
              </button>
              <button onClick={() => onTiltHead(40)} className="dock-btn flex-1 h-7 text-[10px]">
                +40° Sky
              </button>
            </div>
          </div>

          {/* Autonomous Return-to-Dock */}
          <div className="mt-4 pt-4 border-t border-white/[0.08]">
            <button
              onClick={onSimulateDock}
              className="w-full theme-btn py-3 rounded-xl flex items-center justify-center gap-2.5 font-mono text-xs font-bold text-white hover:scale-[1.02] active:scale-98 transition shadow-lg cursor-pointer"
              title="Lock charger and navigate along 2-way A* trajectory"
            >
              <svg className="w-4 h-4 text-amber-400 fill-current" viewBox="0 0 24 24">
                <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
              </svg>
              <span>AUTONOMOUS RETURN-TO-DOCK</span>
            </button>
          </div>
        </div>

        <div className="text-center font-mono text-[10px] text-slate-500 mt-4 pt-3 border-t border-white/[0.05]">
          WASD / Arrows (Drive) · Space (Stop) · I / K (Head) · O (Lights)
        </div>
      </div>
    </div>
  );
};
