import React, { useRef, useEffect, useState, useCallback } from 'react';

export interface RobotPose {
  x: number;
  y: number;
  theta_deg: number;
  head_pitch_deg?: number;
  head_angle_deg?: number;
  lift_height_mm?: number;
  is_connected?: boolean;
}

export interface VisualAnchorData {
  label: string;
  x: number;
  y: number;
  theta_deg?: number;
  is_locked?: boolean;
  confidence_threshold?: number;
  is_permanent?: boolean;
  observation_count?: number;
  last_seen_at?: number;
}

export interface ObstacleData {
  id: string;
  x: number;
  y: number;
  radius: number;
  confidence?: number;
}

export interface BlockData {
  id: string;
  x: number;
  y: number;
  radius?: number;
  clearance_mm?: number;
  label: string;
}

export interface SemanticGridMapProps {
  robot: RobotPose;
  anchors: VisualAnchorData[];
  obstacles: ObstacleData[];
  blocks?: BlockData[];
  path?: number[][];
  onPointClick?: (worldX: number, worldY: number) => void;
  onAnchorClick?: (anchor: VisualAnchorData) => void;
  onBlockClick?: (block: BlockData) => void;
  className?: string;
}

export const SemanticGridMap: React.FC<SemanticGridMapProps> = ({
  robot,
  anchors,
  obstacles,
  blocks = [],
  path = [],
  onPointClick,
  onAnchorClick,
  onBlockClick: _onBlockClick,
  className = '',
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [scale, setScale] = useState<number>(0.65); // pixels per mm
  const [offset, setOffset] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const [dragStart, setDragStart] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [trail, setTrail] = useState<{ x: number; y: number }[]>([]);

  // Track robot breadcrumbs
  useEffect(() => {
    if (robot.x !== 0 || robot.y !== 0) {
      setTrail((prev) => {
        const last = prev[prev.length - 1];
        if (!last || Math.hypot(last.x - robot.x, last.y - robot.y) > 15) {
          const nextTrail = [...prev, { x: robot.x, y: robot.y }];
          return nextTrail.slice(-120); // Keep last 120 points
        }
        return prev;
      });
    }
  }, [robot.x, robot.y]);

  // Center on Cozmo
  const handleRecenter = useCallback(() => {
    setOffset({ x: 0, y: 0 });
    setScale(0.65);
  }, []);

  // Main Canvas Render Loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    const centerX = width / 2 + offset.x;
    const centerY = height / 2 + offset.y;

    // 1. Clear background (Dark blueprint theme)
    ctx.fillStyle = '#0a0d14';
    ctx.fillRect(0, 0, width, height);

    // 2. Draw 2D Coordinate Grid
    const gridSizeMm = 100; // 10 cm major grid
    const gridPixelSize = gridSizeMm * scale;

    ctx.save();
    ctx.lineWidth = 1;

    // Minor grid (50mm)
    const minorPixelSize = (gridSizeMm / 2) * scale;
    if (minorPixelSize > 15) {
      ctx.strokeStyle = 'rgba(30, 45, 75, 0.4)';
      const startX = (centerX % minorPixelSize);
      const startY = (centerY % minorPixelSize);
      ctx.beginPath();
      for (let x = startX; x < width; x += minorPixelSize) {
        ctx.moveTo(x, 0);
        ctx.lineTo(x, height);
      }
      for (let y = startY; y < height; y += minorPixelSize) {
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
      }
      ctx.stroke();
    }

    // Major grid (100mm)
    ctx.strokeStyle = 'rgba(0, 180, 255, 0.15)';
    const majorStartX = (centerX % gridPixelSize);
    const majorStartY = (centerY % gridPixelSize);
    ctx.beginPath();
    for (let x = majorStartX; x < width; x += gridPixelSize) {
      ctx.moveTo(x, 0);
      ctx.lineTo(x, height);
    }
    for (let y = majorStartY; y < height; y += gridPixelSize) {
      ctx.moveTo(0, y);
      ctx.lineTo(width, y);
    }
    ctx.stroke();

    // Origin Axes (0,0)
    ctx.strokeStyle = 'rgba(0, 240, 255, 0.5)';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(centerX, 0);
    ctx.lineTo(centerX, height);
    ctx.moveTo(0, centerY);
    ctx.lineTo(width, centerY);
    ctx.stroke();
    ctx.restore();

    // Transform World coordinates to Canvas pixels
    const worldToCanvas = (wx: number, wy: number) => ({
      cx: centerX + wx * scale,
      cy: centerY - wy * scale, // Invert Y so +Y is forward/up
    });

    // 3. Draw Robot Breadcrumbs / Odometry Trail
    if (trail.length > 1) {
      ctx.save();
      ctx.strokeStyle = 'rgba(0, 255, 200, 0.4)';
      ctx.lineWidth = 2;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      const first = worldToCanvas(trail[0].x, trail[0].y);
      ctx.moveTo(first.cx, first.cy);
      for (let i = 1; i < trail.length; i++) {
        const pt = worldToCanvas(trail[i].x, trail[i].y);
        ctx.lineTo(pt.cx, pt.cy);
      }
      ctx.stroke();
      ctx.restore();
    }

    // 4. Draw Planned Navigation Path
    if (path.length > 1) {
      ctx.save();
      ctx.strokeStyle = '#00ff88';
      ctx.lineWidth = 3;
      ctx.shadowColor = '#00ff88';
      ctx.shadowBlur = 8;
      ctx.beginPath();
      const firstP = worldToCanvas(path[0][0], path[0][1]);
      ctx.moveTo(firstP.cx, firstP.cy);
      for (let i = 1; i < path.length; i++) {
        const pt = worldToCanvas(path[i][0], path[i][1]);
        ctx.lineTo(pt.cx, pt.cy);
      }
      ctx.stroke();
      ctx.restore();
    }

    // 5. Draw Interactive Cozmo Light Blocks with 5cm Safety Clearance Zone
    blocks.forEach((blk) => {
      const { cx, cy } = worldToCanvas(blk.x, blk.y);
      const cubeSizePix = 44 * scale;
      const clearanceRadiusPix = ((blk.radius || 25) + (blk.clearance_mm || 50)) * scale;

      ctx.save();
      // 5cm Safety Clearance Ring
      ctx.fillStyle = 'rgba(239, 68, 68, 0.12)';
      ctx.strokeStyle = '#ef4444';
      ctx.lineWidth = 1.5;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.arc(cx, cy, clearanceRadiusPix, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.setLineDash([]);

      // 44mm Physical Cube Body
      ctx.fillStyle = '#1e293b';
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 2;
      ctx.fillRect(cx - cubeSizePix / 2, cy - cubeSizePix / 2, cubeSizePix, cubeSizePix);
      ctx.strokeRect(cx - cubeSizePix / 2, cy - cubeSizePix / 2, cubeSizePix, cubeSizePix);

      // Corner Glowing LEDs
      ctx.fillStyle = '#00f0ff';
      const cOffset = cubeSizePix * 0.35;
      [
        [-cOffset, -cOffset],
        [cOffset, -cOffset],
        [-cOffset, cOffset],
        [cOffset, cOffset],
      ].forEach(([dx, dy]) => {
        ctx.fillRect(cx + dx - 2, cy + dy - 2, 4, 4);
      });

      // Label
      ctx.font = 'bold 10px monospace';
      ctx.fillStyle = '#f87171';
      ctx.textAlign = 'center';
      ctx.fillText(`${blk.label} (5cm Buffer)`, cx, cy - clearanceRadiusPix - 4);
      ctx.restore();
    });

    // 5b. Draw Unnamed Ground Obstacles
    obstacles.forEach((obs) => {
      const { cx, cy } = worldToCanvas(obs.x, obs.y);
      const rPix = Math.max(12, obs.radius * scale);

      ctx.save();
      ctx.fillStyle = 'rgba(255, 80, 40, 0.25)';
      ctx.strokeStyle = 'rgba(255, 100, 50, 0.85)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(cx, cy, rPix, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      // Obstacle Center Dot
      ctx.fillStyle = '#ff4422';
      ctx.beginPath();
      ctx.arc(cx, cy, 3, 0, Math.PI * 2);
      ctx.fill();

      ctx.fillStyle = '#ff9988';
      ctx.font = '10px sans-serif';
      ctx.fillText('OBSTACLE', cx - 24, cy - rPix - 4);
      ctx.restore();
    });

    // 6. Draw Named Visual Anchors (ChargingDock, DeskLamp, Me, etc.)
    anchors.forEach((a) => {
      const { cx, cy } = worldToCanvas(a.x, a.y);
      const isDock = a.label.toLowerCase().includes('charger') || a.label.toLowerCase().includes('dock');

      ctx.save();
      const color = isDock ? '#10b981' : '#00e5ff';

      if (isDock) {
        // 2D Charging Dock Footprint with U-Shaped Physical Barrier
        const dockW = 48 * scale;
        const dockH = 42 * scale;

        // 5cm Safety Clearance U-Shape Barrier (Back & Sides)
        // Barrier surrounds the rear (+X) and sides, leaving front entrance open on left (-X)
        const clearR = (48 + 50) * scale * 0.5;
        ctx.save();
        ctx.strokeStyle = 'rgba(16, 185, 129, 0.45)';
        ctx.lineWidth = 1.5;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.arc(cx, cy, clearR, -Math.PI * 0.45, Math.PI * 0.45, false);
        ctx.stroke();
        ctx.restore();

        // U-Shaped Cradle Body
        ctx.fillStyle = 'rgba(16, 185, 129, 0.18)';
        ctx.strokeStyle = a.is_locked ? '#f59e0b' : '#10b981';
        ctx.lineWidth = 2;
        ctx.shadowColor = a.is_locked ? '#f59e0b' : '#10b981';
        ctx.shadowBlur = 8;

        // Draw physical U-shape housing (Back wall on right, sides top/bottom, open on left -X)
        ctx.beginPath();
        ctx.moveTo(cx - dockW * 0.4, cy - dockH * 0.5); // Top-left (front edge)
        ctx.lineTo(cx + dockW * 0.5, cy - dockH * 0.5); // Top-right (rear corner)
        ctx.lineTo(cx + dockW * 0.5, cy + dockH * 0.5); // Bottom-right (rear corner)
        ctx.lineTo(cx - dockW * 0.4, cy + dockH * 0.5); // Bottom-left (front edge)
        ctx.stroke();

        ctx.fillRect(cx - dockW * 0.4, cy - dockH * 0.5, dockW * 0.9, dockH);

        // Gold charging pin indicators (near back wall on right)
        ctx.fillStyle = '#ffd700';
        ctx.shadowColor = '#ffd700';
        ctx.shadowBlur = 4;
        ctx.beginPath();
        ctx.arc(cx + dockW * 0.25, cy - dockH * 0.22, 2.5, 0, Math.PI * 2);
        ctx.arc(cx + dockW * 0.25, cy + dockH * 0.22, 2.5, 0, Math.PI * 2);
        ctx.fill();

        // Dock Center Power Icon
        ctx.fillStyle = a.is_locked ? '#f59e0b' : '#10b981';
        ctx.font = 'bold 10px monospace';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(a.is_locked ? '🔒' : 'DOCK', cx + dockW * 0.05, cy);
      } else {
        // Outer Pulse Ring
        ctx.strokeStyle = color;
        ctx.shadowColor = color;
        ctx.shadowBlur = 10;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(cx, cy, 14, 0, Math.PI * 2);
        ctx.stroke();

        // Inner Icon Circle
        ctx.fillStyle = 'rgba(0, 229, 255, 0.3)';
        ctx.beginPath();
        ctx.arc(cx, cy, 10, 0, Math.PI * 2);
        ctx.fill();

        // Anchor Center Point
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.arc(cx, cy, 3.5, 0, Math.PI * 2);
        ctx.fill();
      }

      // Anchor Label Badge
      ctx.font = 'bold 11px sans-serif';
      ctx.shadowBlur = 0;
      const displayLabel = isDock
        ? (a.is_locked ? 'CHARGER [LOCKED]' : 'CHARGER')
        : a.label.toUpperCase();
      const textWidth = ctx.measureText(displayLabel).width;
      ctx.fillStyle = 'rgba(15, 20, 30, 0.9)';
      ctx.fillRect(cx - textWidth / 2 - 6, cy + 18, textWidth + 12, 18);
      ctx.strokeStyle = isDock && a.is_locked ? '#f59e0b' : color;
      ctx.lineWidth = 1;
      ctx.strokeRect(cx - textWidth / 2 - 6, cy + 18, textWidth + 12, 18);

      ctx.fillStyle = isDock && a.is_locked ? '#fcd34d' : color;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(displayLabel, cx, cy + 27);
      ctx.restore();
    });

    // 7. Draw Cozmo Robot Avatar with Glowing Camera Field-of-View Cone
    const radHeading = (robot.theta_deg * Math.PI) / 180;
    const robCx = centerX + robot.x * scale;
    const robCy = centerY - robot.y * scale;

    ctx.save();
    ctx.translate(robCx, robCy);
    // Align avatar so theta = 0 points +X (Right / Forward into open desk)
    ctx.rotate(-radHeading + Math.PI / 2);

    // Camera FOV Cone (~60 degrees horizontal FOV, 220mm length)
    const fovLen = 220 * scale;
    const fovHalfAngle = (30 * Math.PI) / 180;
    const grad = ctx.createRadialGradient(0, 0, 10, 0, 0, fovLen);
    grad.addColorStop(0, 'rgba(0, 255, 200, 0.35)');
    grad.addColorStop(0.8, 'rgba(0, 255, 200, 0.08)');
    grad.addColorStop(1, 'rgba(0, 255, 200, 0)');

    ctx.fillStyle = grad;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(fovLen * Math.sin(fovHalfAngle), -fovLen * Math.cos(fovHalfAngle));
    ctx.arc(0, 0, fovLen, -Math.PI / 2 - fovHalfAngle, -Math.PI / 2 + fovHalfAngle);
    ctx.closePath();
    ctx.fill();

    // Robot Body (Chassis: 55mm x 72mm)
    const bodyW = 55 * scale;
    const bodyH = 72 * scale;

    // Tread Tracks
    ctx.fillStyle = '#1e2430';
    ctx.strokeStyle = '#00f0ff';
    ctx.lineWidth = 1.5;
    ctx.fillRect(-bodyW / 2 - 6, -bodyH / 2, 6, bodyH);
    ctx.strokeRect(-bodyW / 2 - 6, -bodyH / 2, 6, bodyH);
    ctx.fillRect(bodyW / 2, -bodyH / 2, 6, bodyH);
    ctx.strokeRect(bodyW / 2, -bodyH / 2, 6, bodyH);

    // Main Chassis
    ctx.fillStyle = '#0f172a';
    ctx.fillRect(-bodyW / 2, -bodyH / 2, bodyW, bodyH);
    ctx.strokeRect(-bodyW / 2, -bodyH / 2, bodyW, bodyH);

    // Head / Display Screen
    ctx.fillStyle = '#00e5ff';
    ctx.shadowColor = '#00e5ff';
    ctx.shadowBlur = 8;
    ctx.fillRect(-bodyW / 4, -bodyH / 2 + 4, bodyW / 2, 12);

    // Directional Pointer Arrow
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.moveTo(0, -bodyH / 2 - 8);
    ctx.lineTo(6, -bodyH / 2 + 2);
    ctx.lineTo(-6, -bodyH / 2 + 2);
    ctx.closePath();
    ctx.fill();

    ctx.restore();

    // 8. On-Canvas HUD Coordinates & Scale Indicator
    ctx.save();
    ctx.fillStyle = 'rgba(10, 15, 25, 0.85)';
    ctx.strokeStyle = 'rgba(0, 200, 255, 0.3)';
    ctx.lineWidth = 1;
    ctx.fillRect(10, 10, 180, 50);
    ctx.strokeRect(10, 10, 180, 50);

    ctx.fillStyle = '#00f0ff';
    ctx.font = 'bold 11px monospace';
    ctx.fillText(`COZMO POSE:`, 18, 26);
    ctx.fillStyle = '#ffffff';
    ctx.fillText(`X: ${(robot.x / 10).toFixed(1)}cm  Y: ${(robot.y / 10).toFixed(1)}cm`, 18, 40);
    ctx.fillText(`HDG: ${robot.theta_deg.toFixed(1)}°`, 18, 52);
    ctx.restore();

  }, [robot, anchors, obstacles, blocks, path, scale, offset, trail]);

  const dragOriginRef = useRef<{ x: number; y: number } | null>(null);
  const didDragRef = useRef(false);

  // Mouse Interaction: Pan & Drag
  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    setIsDragging(true);
    dragOriginRef.current = { x: e.clientX, y: e.clientY };
    didDragRef.current = false;
    setDragStart({ x: e.clientX - offset.x, y: e.clientY - offset.y });
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (isDragging) {
      if (dragOriginRef.current && Math.hypot(e.clientX - dragOriginRef.current.x, e.clientY - dragOriginRef.current.y) > 4) {
        didDragRef.current = true;
      }
      setOffset({
        x: e.clientX - dragStart.x,
        y: e.clientY - dragStart.y,
      });
    }
  };

  const handleMouseUp = () => setIsDragging(false);

  // Non-passive wheel zoom listener so preventDefault() stops page scrolling
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const zoomFactor = e.deltaY < 0 ? 1.15 : 0.85;
      setScale((prev) => Math.max(0.15, Math.min(2.5, prev * zoomFactor)));
    };
    canvas.addEventListener('wheel', onWheel, { passive: false });
    return () => canvas.removeEventListener('wheel', onWheel);
  }, []);

  // Click on Map to Command Cozmo to Drive to (X, Y)
  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (didDragRef.current) {
      didDragRef.current = false;
      return;
    }
    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return;
    const mouseX = (e.clientX - rect.left) * (canvas.width / rect.width);
    const mouseY = (e.clientY - rect.top) * (canvas.height / rect.height);

    const centerX = canvas.width / 2 + offset.x;
    const centerY = canvas.height / 2 + offset.y;

    const worldX = (mouseX - centerX) / scale;
    const worldY = (centerY - mouseY) / scale;

    // Check if clicked an anchor
    const clickedAnchor = anchors.find(
      (a) => Math.hypot(a.x - worldX, a.y - worldY) < 35
    );

    if (clickedAnchor && onAnchorClick) {
      onAnchorClick(clickedAnchor);
    } else if (onPointClick) {
      onPointClick(Math.round(worldX), Math.round(worldY));
    }
  };

  return (
    <div className={`relative w-full h-full overflow-hidden bg-black/60 rounded-2xl border border-white/[0.08] ${className}`}>
      <canvas
        ref={canvasRef}
        width={750}
        height={500}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onClick={handleCanvasClick}
        className="w-full h-full cursor-crosshair block"
      />

      {/* Top-Right Canvas Controls (Dock Style) */}
      <div className="absolute top-3 right-3 flex items-center gap-1.5 dock-nav-bar">
        <button
          onClick={() => setScale((s) => Math.min(2.5, s * 1.2))}
          className="dock-btn w-7 h-7 p-0 font-bold text-sm"
          title="Zoom In"
        >
          +
        </button>
        <button
          onClick={() => setScale((s) => Math.max(0.15, s * 0.8))}
          className="dock-btn w-7 h-7 p-0 font-bold text-sm"
          title="Zoom Out"
        >
          -
        </button>
        <button
          onClick={handleRecenter}
          className="dock-btn h-7 px-2.5 font-mono"
          title="Center on Robot"
        >
          Recenter
        </button>
      </div>

      {/* Bottom Hint */}
      <div className="absolute bottom-2 left-3 text-[11px] text-slate-400 font-mono pointer-events-none select-none">
        Click on map to drive Cozmo to coordinate | Drag to Pan | Scroll to Zoom
      </div>
    </div>
  );
};

export default SemanticGridMap;
