import React, { useState } from 'react';
import SemanticGridMap from './SemanticGridMap';
import Cozmo3DWorldMap from './Cozmo3DWorldMap';
import { CozmoHeroHeader } from './CozmoHeroHeader';
import { CozmoVisionPane } from './CozmoVisionPane';
import { CozmoPilotDeck } from './CozmoPilotDeck';
import { CozmoSpatialSidebar } from './CozmoSpatialSidebar';
import Header from '../../../shared/components/layout/Header';
import { useTheme } from '../../../shared/context/ThemeContext';
import { ThemeBackdrop } from '../../../shared/components/backgrounds';
import { useCozmoConnection } from '../hooks/useCozmoConnection';

export interface CozmoDashboardProps {
  onBackToChat?: () => void;
  onBackToLanding?: () => void;
}

/**
 * Cozmo Mission Control Dashboard
 *
 * Orchestrates live telemetry (useCozmoConnection), dual-pane DINO optical vision,
 * motor pilotage deck, 2D/3D spatial digital twin maps, and neural anchor memory.
 */
export const CozmoDashboard: React.FC<CozmoDashboardProps> = ({
  onBackToChat: _onBackToChat,
  onBackToLanding: _onBackToLanding,
}) => {
  const { theme } = useTheme();
  const isBlackIce = theme === 'black-ice';
  const isRoyal = theme === 'royal';
  const isIT = theme === 'it';
  const [mapViewMode, setMapViewMode] = useState<'2d' | '3d'>('3d');

  const {
    telemetry,
    wsConnected,
    isConnecting,
    cameraSource,
    webcamEnabled,
    streamUrl,
    statusMessage,
    setStatusMessage,
    pressedKeys,
    handleConnectCozmo,
    handleDisconnectCozmo,
    sendCommand,
    handleSetCameraSource,
    handleToggleWebcam,
    startContinuousDriving,
    stopContinuousDriving,
    refreshAnchors,
    handleDeleteAnchor,
    handleToggleAnchorLock,
    handlePlanPath,
    handleSimulateDock,
    handleSpawnBlock,
    handleDeleteBlock,
    handleResetBlocks,
    handleResetSimulation,
  } = useCozmoConnection();

  return (
    <div
      className={`relative w-full max-w-full min-h-screen ${
        isBlackIce ? 'bg-[#020407]' : isRoyal ? 'bg-[#030407]' : isIT ? 'bg-[#020503]' : 'bg-[#030407]'
      } text-slate-100 font-sans select-none overflow-x-hidden overflow-y-auto transition-colors duration-700`}
    >
      <ThemeBackdrop showRoyalOrbs itDotColor="rgba(0, 255, 102, 0.6)" />

      {/* 1. Global Navigation Bar */}
      <Header defaultActive="cozmo" />

      {/* 2. Hero Masthead & Telemetry Cards */}
      <CozmoHeroHeader
        telemetry={telemetry}
        wsConnected={wsConnected}
        isConnecting={isConnecting}
        cameraSource={cameraSource}
        statusMessage={statusMessage}
        onConnect={handleConnectCozmo}
        onDisconnect={handleDisconnectCozmo}
      />

      {/* 3. Neural Vision & Cockpit Pilotage */}
      <section className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mb-16">
        <div className="mb-6">
          <div className="relative inline-block mb-2">
            <h2 className="font-megrim text-3xl md:text-4xl text-white tracking-wider">
              Neural Vision &amp; Cockpit Pilotage
            </h2>
            <div className="brand-underline" />
          </div>
          <p className="text-slate-400 text-xs md:text-sm font-mono tracking-wider">
            REAL-TIME DUAL-PANE OPTICAL FEED · DINO ZERO-SHOT RETICLE · ROBOTIC MOTOR PILOTAGE
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
          <CozmoVisionPane
            telemetry={telemetry}
            cameraSource={cameraSource}
            webcamEnabled={webcamEnabled}
            streamUrl={streamUrl}
            onSetCameraSource={handleSetCameraSource}
            onToggleWebcam={handleToggleWebcam}
            sendCommand={sendCommand}
            refreshAnchors={refreshAnchors}
            setStatusMessage={setStatusMessage}
          />
          <CozmoPilotDeck
            telemetry={telemetry}
            pressedKeys={pressedKeys}
            onStartDrive={startContinuousDriving}
            onStopDrive={stopContinuousDriving}
            onTiltHead={(angleDeg) => sendCommand('tilt_head', { angle_deg: angleDeg })}
            onSimulateDock={handleSimulateDock}
          />
        </div>
      </section>

      {/* 4. Spatial Intelligence & Neural Memory */}
      <section className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-24">
        <div className="mb-6">
          <div className="relative inline-block mb-2">
            <h2 className="font-megrim text-3xl md:text-4xl text-white tracking-wider">
              Spatial Map &amp; Neural Memory
            </h2>
            <div className="brand-underline" />
          </div>
          <p className="text-slate-400 text-xs md:text-sm font-mono tracking-wider">
            3D PHOTOREALISTIC DIGITAL TWIN · 2D OCCUPANCY GRID · PERSISTENT ZERO-SHOT LANDMARKS
          </p>
        </div>

        <div className="flex flex-col lg:flex-row gap-6 w-full items-stretch">
          {/* 2/3 Width: World Map Viewport */}
          <div className="w-full lg:w-2/3 min-w-0 theme-card rounded-3xl overflow-hidden flex flex-col min-h-[580px] shadow-[0_24px_64px_rgba(0,0,0,0.85)]">
            <div className="h-14 bg-white/[0.02] border-b border-white/[0.08] px-5 flex items-center justify-between text-xs backdrop-blur-xl">
              <div className="flex items-center gap-3">
                <span className="font-bold text-white flex items-center gap-2 font-mono tracking-wider text-xs sm:text-sm">
                  <svg className="w-4 h-4 text-cyan-400" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6" />
                    <line x1="8" y1="2" x2="8" y2="18" />
                    <line x1="16" y1="6" x2="16" y2="22" />
                  </svg>
                  <span>{mapViewMode === '3d' ? '3D COZMO DIGITAL TWIN' : '2D SEMANTIC OCCUPANCY MAP'}</span>
                </span>

                <div className="dock-nav-bar ml-2">
                  <button
                    onClick={() => setMapViewMode('2d')}
                    className={`dock-btn h-7 px-3 ${mapViewMode === '2d' ? 'dock-btn-active' : ''}`}
                  >
                    2D GRID
                  </button>
                  <button
                    onClick={() => setMapViewMode('3d')}
                    className={`dock-btn h-7 px-3 ${mapViewMode === '3d' ? 'dock-btn-active' : ''}`}
                  >
                    <span className={`w-1.5 h-1.5 rounded-full ${mapViewMode === '3d' ? 'bg-black animate-pulse' : 'bg-cyan-400'}`} />
                    3D MAP
                  </button>
                </div>
              </div>

              <div className="flex items-center gap-3">
                <span className="theme-badge px-3 py-1 rounded-lg text-xs font-mono text-slate-300">
                  Pose: ({(telemetry.robot.x / 10).toFixed(1)}, {(telemetry.robot.y / 10).toFixed(1)})cm | Heading: {telemetry.robot.theta_deg.toFixed(0)}°
                </span>
              </div>
            </div>

            <div className="flex-1 relative min-h-[520px]">
              {mapViewMode === '2d' ? (
                <SemanticGridMap
                  robot={telemetry.robot}
                  anchors={telemetry.anchors}
                  obstacles={telemetry.obstacles}
                  blocks={telemetry.blocks || []}
                  path={telemetry.path}
                  onPointClick={(wx, wy) => {
                    sendCommand('drive', { target_x: wx, target_y: wy });
                  }}
                  onAnchorClick={(a) => {
                    if (a.label.toLowerCase().includes('charger') || a.label.toLowerCase().includes('dock')) {
                      handleSimulateDock();
                    }
                  }}
                />
              ) : (
                <Cozmo3DWorldMap
                  robot={telemetry.robot}
                  anchors={telemetry.anchors}
                  obstacles={telemetry.obstacles}
                  blocks={telemetry.blocks || []}
                  path={telemetry.path}
                  onPointClick={(wx, wy) => {
                    sendCommand('drive', { target_x: wx, target_y: wy });
                  }}
                  onAnchorClick={(a) => {
                    if (a.label.toLowerCase().includes('charger') || a.label.toLowerCase().includes('dock')) {
                      handleSimulateDock();
                    }
                  }}
                  onSimulateDock={handleSimulateDock}
                  onSpawnBlock={handleSpawnBlock}
                />
              )}
            </div>
          </div>

          {/* 1/3 Width: Cubes & Neural Memory Sidebar */}
          <CozmoSpatialSidebar
            telemetry={telemetry}
            onResetSimulation={handleResetSimulation}
            onResetBlocks={handleResetBlocks}
            onPlanPath={handlePlanPath}
            onDeleteBlock={handleDeleteBlock}
            onToggleAnchorLock={handleToggleAnchorLock}
            onSimulateDock={handleSimulateDock}
            onDeleteAnchor={handleDeleteAnchor}
          />
        </div>
      </section>
    </div>
  );
};

export default CozmoDashboard;
