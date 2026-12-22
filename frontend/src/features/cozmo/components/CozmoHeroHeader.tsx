import React from 'react';
import type { TelemetryData } from '../types';

export interface CozmoHeroHeaderProps {
  telemetry: TelemetryData;
  wsConnected: boolean;
  isConnecting: boolean;
  cameraSource: 'cozmo' | 'webcam';
  statusMessage: string;
  onConnect: () => void;
  onDisconnect: () => void;
}

export const CozmoHeroHeader: React.FC<CozmoHeroHeaderProps> = ({
  telemetry,
  wsConnected,
  isConnecting,
  cameraSource,
  statusMessage,
  onConnect,
  onDisconnect,
}) => {
  const batteryColor =
    telemetry.robot.battery_voltage >= 3.8
      ? 'text-emerald-400'
      : telemetry.robot.battery_voltage >= 3.65
        ? 'text-amber-400'
        : 'text-rose-400 animate-pulse';

  return (
    <header className="relative z-10 pt-28 md:pt-36 pb-8 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        {/* Left Column: Megrim Display Title & Project Narrative */}
        <div className="lg:col-span-7 flex flex-col items-start">
          <div className="relative inline-block mb-3">
            <h1 className="font-megrim text-4xl sm:text-5xl lg:text-6xl text-white tracking-wider leading-[1.15]">
              Cozmo Mission Control
            </h1>
            <div className="brand-underline mt-2.5" />
          </div>

          <p className="text-slate-200 text-base sm:text-lg leading-relaxed mt-3 font-sans">
            <strong style={{ color: 'var(--brand-light)' }} className="font-semibold">
              Autonomous Physical Embodiment
            </strong>{' '}
            bridging MoKa&apos;s cognitive brain with real-world spatial perception, computer vision, and kinetic motor execution.
          </p>

          <p className="text-slate-400 text-xs sm:text-sm leading-relaxed mt-2 font-sans max-w-2xl">
            Equipped with live DINO zero-shot semantic reticle tracking, real-time 3D spatial occupancy mapping, and 2-way A* autonomous charger docking with a 50mm safety buffer.
          </p>

          {/* Quick Hardware Action Bar */}
          <div className="flex flex-wrap items-center gap-3 mt-6">
            {telemetry.robot.is_connected ? (
              <div className="flex items-center gap-2">
                <div className="theme-badge px-3.5 py-2 rounded-xl flex items-center gap-2.5 font-mono text-xs border-emerald-500/40 bg-emerald-950/60 text-emerald-300 shadow-[0_0_16px_rgba(52,211,153,0.25)]">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 shadow-[0_0_10px_#34d399] animate-pulse" />
                  <span className="font-bold tracking-wider">HARDWARE LINKED</span>
                </div>
                <button
                  onClick={onConnect}
                  className="dock-btn h-9 px-3 text-xs font-mono flex items-center gap-1.5"
                  title="Reconnect Wi-Fi Handshake"
                >
                  <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="23 4 23 10 17 10" />
                    <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10" />
                  </svg>
                  <span>RECONNECT</span>
                </button>
                <button
                  onClick={onDisconnect}
                  className="dock-btn dock-btn-rose h-9 px-3 text-xs font-mono flex items-center gap-1.5 hover:bg-rose-950/80 transition-all"
                  title="Disconnect Robot Wi-Fi"
                >
                  <svg className="w-3.5 h-3.5 text-rose-300" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                    <line x1="18" y1="6" x2="6" y2="18" />
                    <line x1="6" y1="6" x2="18" y2="18" />
                  </svg>
                  <span>DISCONNECT</span>
                </button>
              </div>
            ) : isConnecting || telemetry.robot.is_connecting ? (
              <div className="flex items-center gap-2">
                <button
                  disabled
                  className="theme-badge px-4 py-2 rounded-xl flex items-center gap-2.5 font-mono text-xs border-amber-500/50 bg-amber-950/70 text-amber-300 cursor-wait animate-pulse"
                >
                  <svg className="w-4 h-4 animate-spin text-amber-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                  </svg>
                  <span className="font-bold">CONNECTING WI-FI...</span>
                </button>
                <button
                  onClick={onDisconnect}
                  className="dock-btn dock-btn-rose h-9 px-3 text-xs font-mono"
                  title="Cancel connection attempt"
                >
                  CANCEL
                </button>
              </div>
            ) : (
              <button
                onClick={onConnect}
                className="theme-btn px-6 py-3 rounded-2xl text-white font-bold tracking-wide flex items-center gap-3 cursor-pointer group shadow-[0_12px_32px_rgba(0,0,0,0.6)]"
                title="Connect via Wi-Fi to Cozmo_XXXXXX"
              >
                <div className="theme-icon-box w-7 h-7 rounded-xl flex items-center justify-center group-hover:scale-110 transition-transform">
                  <svg className="w-4 h-4 text-current" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M5 12.55a11 11 0 0 1 14.08 0" />
                    <path d="M1.42 9a16 16 0 0 1 21.16 0" />
                    <path d="M8.53 16.11a6 6 0 0 1 6.95 0" />
                    <line x1="12" y1="20" x2="12.01" y2="20" strokeWidth="3" />
                  </svg>
                </div>
                <span className="text-xs sm:text-sm font-semibold tracking-wider">CONNECT TO COZMO</span>
              </button>
            )}

            {/* Status Message Toast */}
            <div className="theme-badge px-3.5 py-2 rounded-xl flex items-center gap-2 font-mono text-[11px] text-slate-300">
              <span className={`w-2 h-2 rounded-full ${wsConnected ? 'bg-cyan-400 animate-pulse shadow-[0_0_8px_#00f3ff]' : 'bg-rose-500'}`} />
              <span className="truncate max-w-[280px] sm:max-w-md">{statusMessage}</span>
            </div>
          </div>
        </div>

        {/* Right Column: 3 Frosted Glass Telemetry Metrics Cards */}
        <div className="lg:col-span-5 grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-1 gap-3.5">
          {/* Card 1: Hardware State & Telemetry Link */}
          <div className="theme-card rounded-2xl p-4 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="theme-icon-box w-10 h-10 rounded-xl flex items-center justify-center">
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="4" y="4" width="16" height="16" rx="2" />
                  <rect x="9" y="9" width="6" height="6" />
                  <line x1="9" y1="1" x2="9" y2="4" />
                  <line x1="15" y1="1" x2="15" y2="4" />
                  <line x1="9" y1="20" x2="9" y2="23" />
                  <line x1="15" y1="20" x2="15" y2="23" />
                  <line x1="20" y1="9" x2="23" y2="9" />
                  <line x1="20" y1="14" x2="23" y2="14" />
                  <line x1="1" y1="9" x2="4" y2="9" />
                  <line x1="1" y1="14" x2="4" y2="14" />
                </svg>
              </div>
              <div>
                <div className="text-[11px] font-mono uppercase tracking-widest text-slate-400">HARDWARE LINK</div>
                <div className="text-sm font-bold text-white tracking-wide">
                  {telemetry.robot.is_connected ? 'ROBOT LINKED' : 'STANDBY / WEBCAM'}
                </div>
              </div>
            </div>
            <span className="theme-badge px-2.5 py-1 rounded-lg text-[10px] font-mono uppercase font-bold text-slate-300">
              {telemetry.robot.action || 'IDLE'}
            </span>
          </div>

          {/* Card 2: Spatial Kinematics Vector */}
          <div className="theme-card rounded-2xl p-4 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="theme-icon-box w-10 h-10 rounded-xl flex items-center justify-center">
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="10" />
                  <polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76" />
                </svg>
              </div>
              <div>
                <div className="text-[11px] font-mono uppercase tracking-widest text-slate-400">CHASSIS POSE & HEADING</div>
                <div className="text-sm font-bold text-white font-mono">
                  ({(telemetry.robot.x / 10).toFixed(1)}, {(telemetry.robot.y / 10).toFixed(1)}) cm · {telemetry.robot.theta_deg.toFixed(0)}°
                </div>
              </div>
            </div>
            <span className="theme-badge px-2.5 py-1 rounded-lg text-[10px] font-mono uppercase text-slate-300">
              HEAD {(telemetry.robot.head_pitch_deg ?? 15) >= 0 ? `+${telemetry.robot.head_pitch_deg ?? 15}` : telemetry.robot.head_pitch_deg}°
            </span>
          </div>

          {/* Card 3: Battery & Perception Telemetry */}
          <div className="theme-card rounded-2xl p-4 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="theme-icon-box w-10 h-10 rounded-xl flex items-center justify-center">
                <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="2" y="7" width="16" height="10" rx="2" />
                  <line x1="22" y1="11" x2="22" y2="13" />
                </svg>
              </div>
              <div>
                <div className="text-[11px] font-mono uppercase tracking-widest text-slate-400">BATTERY & PERCEPTION</div>
                <div className={`text-sm font-bold font-mono ${batteryColor}`}>
                  {telemetry.robot.battery_voltage.toFixed(2)}V · {cameraSource.toUpperCase()}
                </div>
              </div>
            </div>
            <span className="theme-badge px-2.5 py-1 rounded-lg text-[10px] font-mono uppercase text-slate-300">
              {wsConnected ? '20Hz STREAM' : 'OFFLINE'}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
};
