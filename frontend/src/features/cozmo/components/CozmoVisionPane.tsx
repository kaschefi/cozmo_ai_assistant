import React, { useState, useEffect, useRef, useCallback } from 'react';
import type { TelemetryData } from '../types';

export interface CozmoVisionPaneProps {
  telemetry: TelemetryData;
  cameraSource: 'cozmo' | 'webcam';
  webcamEnabled: boolean;
  streamUrl: string;
  onSetCameraSource: (source: 'cozmo' | 'webcam') => void;
  onToggleWebcam: () => void;
  sendCommand: (action: string, params?: Record<string, unknown>) => Promise<unknown>;
  refreshAnchors: () => Promise<void>;
  setStatusMessage: (msg: string) => void;
}

export const CozmoVisionPane: React.FC<CozmoVisionPaneProps> = ({
  telemetry,
  cameraSource,
  webcamEnabled,
  streamUrl,
  onSetCameraSource,
  onToggleWebcam,
  sendCommand,
  refreshAnchors,
  setStatusMessage,
}) => {
  const [teachLabel, setTeachLabel] = useState<string>('');
  const [isNamingSelectedObject, setIsNamingSelectedObject] = useState<boolean>(false);
  const [clickPos, setClickPos] = useState<{ x: number; y: number } | null>(null);

  const imgRef = useRef<HTMLImageElement | null>(null);
  const teachInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (isNamingSelectedObject) {
      const timer = setTimeout(() => {
        teachInputRef.current?.focus();
      }, 60);
      return () => clearTimeout(timer);
    }
  }, [isNamingSelectedObject]);

  const handleVideoClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const container = e.currentTarget;
    const rect = container.getBoundingClientRect();
    const img = imgRef.current;
    let normX = 0.5;
    let clickY = 0.5;

    if (img && img.naturalWidth && img.naturalHeight) {
      const naturalRatio = img.naturalWidth / img.naturalHeight;
      const containerRatio = rect.width / rect.height;
      let renderedW = rect.width;
      let renderedH = rect.height;
      let padX = 0;
      let padY = 0;

      if (containerRatio > naturalRatio) {
        renderedH = rect.height;
        renderedW = renderedH * naturalRatio;
        padX = (rect.width - renderedW) / 2;
      } else {
        renderedW = rect.width;
        renderedH = renderedW / naturalRatio;
        padY = (rect.height - renderedH) / 2;
      }

      const normTotalX = Math.max(0, Math.min(1, (e.clientX - rect.left - padX) / Math.max(1, renderedW)));
      clickY = Math.max(0, Math.min(1, (e.clientY - rect.top - padY) / Math.max(1, renderedH)));
      normX = normTotalX < 0.5 ? normTotalX * 2.0 : (normTotalX - 0.5) * 2.0;
    } else {
      const rawClickX = (e.clientX - rect.left) / rect.width;
      clickY = (e.clientY - rect.top) / rect.height;
      normX = rawClickX < 0.5 ? rawClickX * 2.0 : (rawClickX - 0.5) * 2.0;
    }

    const clampedX = Math.max(0, Math.min(1, normX));
    const clampedY = Math.max(0, Math.min(1, clickY));
    setClickPos({ x: clampedX, y: clampedY });
    sendCommand('select_point', { click_x: clampedX, click_y: clampedY });
    setIsNamingSelectedObject(true);
    setStatusMessage('Object selected! Confirm purple box on stream, enter label below, and press Enter.');
  };

  const handleCancelTeach = useCallback(() => {
    sendCommand('clear_selection');
    setIsNamingSelectedObject(false);
    setTeachLabel('');
    setStatusMessage('Object selection cleared.');
  }, [sendCommand, setStatusMessage]);

  const handleSaveTeach = useCallback(async () => {
    if (!teachLabel.trim()) return;
    const label = teachLabel.trim();
    setStatusMessage(`Teaching visual anchor '${label}'...`);
    const res = (await sendCommand('teach', {
      label,
      click_x: clickPos?.x,
      click_y: clickPos?.y,
    })) as { status?: string } | undefined;
    if (res && res.status === 'success') {
      setStatusMessage(`Learned landmark '${label}'! Now tracking in real-time.`);
      await refreshAnchors();
    }
    setTeachLabel('');
    setIsNamingSelectedObject(false);
  }, [teachLabel, clickPos, sendCommand, refreshAnchors, setStatusMessage]);

  return (
    <div className="lg:col-span-7 flex flex-col">
      <div className="theme-card rounded-3xl overflow-hidden shadow-[0_24px_64px_rgba(0,0,0,0.85)] flex flex-col flex-1">
        {/* Monitor Header */}
        <div className="min-h-14 py-2 px-5 bg-white/[0.02] border-b border-white/[0.08] flex flex-wrap items-center justify-between gap-3 text-xs backdrop-blur-xl">
          <div className="flex items-center gap-2.5">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_8px_#34d399]" />
            <span className="font-bold text-white font-mono tracking-wider text-xs sm:text-sm">
              {cameraSource === 'cozmo' ? 'COZMO DUAL-PANE OPTICAL' : 'WEBCAM DUAL-PANE OPTICAL'}
            </span>
            <span className="theme-badge px-2 py-0.5 rounded-md text-[10px] font-mono uppercase font-bold text-emerald-300 border-emerald-500/40">
              RAW + DINO
            </span>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[11px] text-slate-400 font-mono hidden sm:inline">SOURCE:</span>
            <div className="dock-nav-bar">
              <button
                onClick={() => onSetCameraSource('cozmo')}
                className={`dock-btn ${cameraSource === 'cozmo' ? 'dock-btn-active' : ''}`}
                title="Switch to Cozmo robot camera"
              >
                <span className={`w-1.5 h-1.5 rounded-full ${cameraSource === 'cozmo' ? 'bg-black animate-ping' : 'bg-slate-500'}`} />
                Cozmo Cam
              </button>
              <button
                onClick={() => onSetCameraSource('webcam')}
                className={`dock-btn ${cameraSource === 'webcam' ? 'dock-btn-active' : ''}`}
                title="Switch to PC webcam"
              >
                <span className={`w-1.5 h-1.5 rounded-full ${cameraSource === 'webcam' ? 'bg-black animate-ping' : 'bg-slate-500'}`} />
                PC Webcam
              </button>
            </div>
          </div>
        </div>

        {/* Video Stream Canvas */}
        <div
          className="relative aspect-[16/8] md:aspect-[16/7] min-h-[280px] sm:min-h-[340px] w-full bg-black/95 flex items-center justify-center cursor-crosshair overflow-hidden group select-none"
          onClick={handleVideoClick}
          onContextMenu={(e) => {
            e.preventDefault();
            handleCancelTeach();
          }}
        >
          <img
            ref={imgRef}
            src={streamUrl}
            alt="Cozmo Optical & DINO Stream"
            className="w-full h-full object-contain pointer-events-none select-none"
            onError={(e) => {
              (e.target as HTMLImageElement).src =
                'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480" viewBox="0 0 640 480"><rect width="640" height="480" fill="%23030407"/><text x="50%" y="50%" fill="%23e4e4e7" font-family="monospace" font-size="14" text-anchor="middle" dominant-baseline="middle">CONNECTING TO VIDEO STREAM...</text></svg>';
            }}
          />

          {telemetry.detections &&
            telemetry.detections.length > 0 &&
            (cameraSource === 'webcam' ? webcamEnabled : telemetry.robot.is_connected) && (
              <div className="absolute top-3 left-3 bg-emerald-950/85 border border-emerald-500/50 text-emerald-300 px-3 py-1.5 rounded-xl text-xs backdrop-blur-md shadow-xl flex items-center gap-2 pointer-events-none font-mono">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
                <span>
                  RECOGNIZED: {telemetry.detections.map((d) => `${d.label.toUpperCase()} (${(d.confidence * 100).toFixed(0)}%)`).join(', ')}
                </span>
              </div>
            )}

          {(cameraSource === 'webcam' ? webcamEnabled : telemetry.robot.is_connected) && (
            <div className="absolute top-3 right-3 opacity-0 group-hover:opacity-100 transition-opacity bg-black/75 border border-white/10 text-slate-300 px-3 py-1.5 rounded-xl text-[11px] font-mono pointer-events-none backdrop-blur-md">
              {isNamingSelectedObject ? 'Target acquired · Enter label below' : 'Click object to select · Right-click to clear'}
            </div>
          )}

          {cameraSource === 'cozmo' && !telemetry.robot.is_connected && (
            <div className="absolute inset-0 flex flex-col items-center justify-center p-6 text-center select-none pointer-events-none">
              <span className="text-sm sm:text-base font-bold text-white font-mono tracking-wider mb-2 uppercase">
                COZMO NOT CONNECTED
              </span>
              <p className="text-xs text-slate-400 font-mono">Cannot connect to Cozmo robot.</p>
              <p className="text-[11px] text-slate-500 font-mono mt-1">
                Please connect to Cozmo Wi-Fi or switch to PC Webcam.
              </p>
            </div>
          )}

          {cameraSource === 'webcam' && !webcamEnabled && (
            <div className="absolute inset-0 flex flex-col items-center justify-center p-6 text-center select-none pointer-events-none">
              <span className="text-sm sm:text-base font-bold text-white font-mono tracking-wider mb-2 uppercase">
                WEBCAM DISABLED
              </span>
              <p className="text-xs text-slate-400 font-mono">Webcam device closed &amp; DINO stopped.</p>
              <p className="text-[11px] text-slate-500 font-mono mt-1">
                Click &apos;Inference (OFF)&apos; button below to re-enable.
              </p>
            </div>
          )}
        </div>

        {/* Inline Landmark Registration Bar */}
        {isNamingSelectedObject && (
          <div className="p-3 bg-gradient-to-r from-fuchsia-950/50 via-purple-950/40 to-black/80 border-t border-fuchsia-500/40 backdrop-blur-xl flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3 text-xs animate-in fade-in duration-200">
            <div className="flex items-center gap-2.5 min-w-0">
              <span className="relative flex h-2.5 w-2.5 shrink-0">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-fuchsia-400 opacity-75" />
                <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-fuchsia-500" />
              </span>
              <div className="flex flex-col min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] font-bold text-fuchsia-300 uppercase tracking-wider">
                    Target Selected (Purple Box)
                  </span>
                  <span className="text-[10px] text-slate-400 font-mono hidden sm:inline">
                    · Verify bounding box on stream above
                  </span>
                </div>
                <span className="text-[11px] text-slate-300 truncate">
                  Type landmark name &amp; press <strong className="text-white font-mono">Enter</strong> to register neural anchor
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <input
                ref={teachInputRef}
                type="text"
                value={teachLabel}
                onChange={(e) => setTeachLabel(e.target.value)}
                placeholder="e.g. ME, ChargingDock, CoffeeMug..."
                className="bg-black/80 border border-fuchsia-500/50 rounded-xl px-3 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-fuchsia-400 focus:ring-1 focus:ring-fuchsia-400 font-mono w-48 sm:w-60 shadow-inner"
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleSaveTeach();
                  } else if (e.key === 'Escape') {
                    e.preventDefault();
                    handleCancelTeach();
                  }
                }}
              />
              <button
                onClick={handleSaveTeach}
                disabled={!teachLabel.trim()}
                className="dock-btn dock-btn-active bg-fuchsia-600 hover:bg-fuchsia-500 text-white font-mono text-xs px-3.5 py-1.5 disabled:opacity-40 disabled:pointer-events-none"
                title="Register object anchor (Enter)"
              >
                <span>Save (↵)</span>
              </button>
              <button
                onClick={handleCancelTeach}
                className="dock-btn hover:bg-white/10 text-slate-300 font-mono text-xs px-2.5 py-1.5"
                title="Clear selection (Esc)"
              >
                <span>Cancel (Esc)</span>
              </button>
            </div>
          </div>
        )}

        {/* Bottom Integrated Vision Deck */}
        <div className="p-3 bg-white/[0.02] border-t border-white/[0.08] flex flex-wrap items-center justify-between gap-3 text-xs backdrop-blur-xl">
          <div className="flex items-center gap-2">
            <button
              onClick={() => sendCommand('headlight')}
              className={`dock-btn ${telemetry.robot.headlight_on ? 'dock-btn-amber dock-btn-active' : ''}`}
              title="Toggle Cozmo LED headlights"
            >
              <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <circle cx="12" cy="12" r="5" />
                <line x1="12" y1="1" x2="12" y2="3" />
                <line x1="12" y1="21" x2="12" y2="23" />
              </svg>
              <span>Headlights ({telemetry.robot.headlight_on ? 'ON' : 'OFF'})</span>
            </button>

            <button
              onClick={onToggleWebcam}
              className={`dock-btn ${webcamEnabled ? 'dock-btn-emerald dock-btn-active' : 'dock-btn-rose'}`}
              title="Toggle PC Webcam Inference Engine"
            >
              <span className={`w-1.5 h-1.5 rounded-full ${webcamEnabled ? 'bg-black animate-ping' : 'bg-rose-400'}`} />
              <span>Inference ({webcamEnabled ? 'ON' : 'OFF'})</span>
            </button>
          </div>

          <div className="flex items-center gap-1.5">
            <span className="text-[10px] text-slate-400 font-mono uppercase">BRIGHT:</span>
            <button onClick={() => sendCommand('brightness', { delta: -10 })} className="dock-btn h-7 px-2 text-[10px]" title="Dim video stream">
              -10
            </button>
            <button onClick={() => sendCommand('brightness', { delta: 10 })} className="dock-btn h-7 px-2 text-[10px]" title="Brighten video stream">
              +10
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
