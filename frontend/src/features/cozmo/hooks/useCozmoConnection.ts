import { useState, useEffect, useRef, useCallback } from 'react';
import { getApiBaseUrl, getWsBaseUrl, getMokaToken } from '../../../shared/utils';
import { INITIAL_TELEMETRY, type TelemetryData } from '../types';

export function useCozmoConnection() {
  const [telemetry, setTelemetry] = useState<TelemetryData>(INITIAL_TELEMETRY);
  const [wsConnected, setWsConnected] = useState<boolean>(false);
  const [isConnecting, setIsConnecting] = useState<boolean>(false);
  const [cameraSource, setCameraSource] = useState<'cozmo' | 'webcam'>('cozmo');
  const [webcamEnabled, setWebcamEnabled] = useState<boolean>(true);
  const [streamKey, setStreamKey] = useState<number>(Date.now());
  const [statusMessage, setStatusMessage] = useState<string>('Telemetry stream standby...');
  const [pressedKeys, setPressedKeys] = useState<Set<string>>(new Set());

  const wsRef = useRef<WebSocket | null>(null);
  const userForcedDisconnectRef = useRef<boolean>(false);
  const activeKeysRef = useRef<Set<string>>(new Set());
  const activePadDirectionRef = useRef<string | null>(null);
  const headPitchRef = useRef<number>(telemetry.robot.head_pitch_deg ?? 15);

  useEffect(() => {
    headPitchRef.current = telemetry.robot.head_pitch_deg ?? 15;
  }, [telemetry.robot.head_pitch_deg]);

  const apiBaseUrl = getApiBaseUrl();
  const wsBaseUrl = getWsBaseUrl();
  const mokaToken = getMokaToken();
  const tokenQuery = mokaToken ? `&token=${encodeURIComponent(mokaToken)}` : '';
  const wsTokenQuery = mokaToken ? `?token=${encodeURIComponent(mokaToken)}` : '';
  const streamUrl = `${apiBaseUrl}/api/cozmo/video_feed?source=${cameraSource}&v=${streamKey}${tokenQuery}`;
  const wsUrl = `${wsBaseUrl}/ws/cozmo/telemetry${wsTokenQuery}`;

  const getAuthHeaders = useCallback((includeJson = false): HeadersInit => {
    const headers: Record<string, string> = {};
    if (includeJson) headers['Content-Type'] = 'application/json';
    const activeToken = getMokaToken();
    if (activeToken) headers['X-Moka-Token'] = activeToken;
    return headers;
  }, []);

  // Sync initial status on mount
  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const res = await fetch(`${apiBaseUrl}/api/cozmo/status`, {
          headers: getAuthHeaders(),
        });
        if (res.ok) {
          const data = await res.json();
          if (typeof data.webcam_enabled === 'boolean') {
            setWebcamEnabled(data.webcam_enabled);
          }
          if (data.camera_source === 'cozmo' || data.camera_source === 'webcam') {
            setCameraSource(data.camera_source);
          }
          if (typeof data.is_connected === 'boolean') {
            const isConn = userForcedDisconnectRef.current ? false : data.is_connected;
            const isConnProg = userForcedDisconnectRef.current ? false : Boolean(data.is_connecting);
            setTelemetry((prev) => ({
              ...prev,
              robot: {
                ...prev.robot,
                is_connected: isConn,
                is_connecting: isConnProg,
              },
            }));
            if (isConnProg) setIsConnecting(true);
          }
        }
      } catch {
        // ignore if offline
      }
    };
    fetchStatus();
  }, [apiBaseUrl, getAuthHeaders]);

  // Establish WebSocket Connection (20Hz telemetry)
  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimeout: ReturnType<typeof setTimeout> | null = null;
    let isCancelled = false;

    const connectWs = () => {
      if (isCancelled) return;
      ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        if (isCancelled) {
          ws?.close();
          return;
        }
        setWsConnected(true);
        setStatusMessage('Telemetry Stream Active (20Hz WebSocket)');
      };

      ws.onmessage = (event) => {
        if (isCancelled) return;
        try {
          const data = JSON.parse(event.data) as TelemetryData;
          if (userForcedDisconnectRef.current && data.robot) {
            data.robot.is_connected = false;
            data.robot.is_connecting = false;
          }
          setTelemetry(data);
          if (data.robot?.is_connected) {
            setIsConnecting(false);
          } else if (typeof data.robot?.is_connecting === 'boolean' && !userForcedDisconnectRef.current) {
            setIsConnecting(data.robot.is_connecting);
          }
          if (typeof data.robot?.webcam_enabled === 'boolean') {
            setWebcamEnabled(data.robot.webcam_enabled);
          } else if (typeof data.webcam_enabled === 'boolean') {
            setWebcamEnabled(data.webcam_enabled);
          }
          if (data.robot?.camera_source === 'cozmo' || data.robot?.camera_source === 'webcam') {
            setCameraSource(data.robot.camera_source);
          } else if (data.camera_source === 'cozmo' || data.camera_source === 'webcam') {
            setCameraSource(data.camera_source);
          }
          if (!data.robot?.is_connected && !data.robot?.is_connecting && data.robot?.last_error) {
            setStatusMessage(String(data.robot.last_error));
          }
        } catch {
          // ignore malformed JSON
        }
      };

      ws.onclose = () => {
        if (isCancelled) return;
        setWsConnected(false);
        setStatusMessage('Telemetry stream offline. Reconnecting...');
        reconnectTimeout = setTimeout(connectWs, 2000);
      };

      ws.onerror = () => {
        if (isCancelled) return;
        setWsConnected(false);
      };
    };

    connectWs();

    return () => {
      isCancelled = true;
      if (reconnectTimeout) clearTimeout(reconnectTimeout);
      if (ws) ws.close();
    };
  }, [wsUrl]);

  // Active polling while connection handshake is in progress
  useEffect(() => {
    if (!isConnecting) return;
    let attempts = 0;
    const maxAttempts = 25;
    const interval = setInterval(async () => {
      attempts += 1;
      try {
        const res = await fetch(`${apiBaseUrl}/api/cozmo/status`, {
          headers: getAuthHeaders(),
        });
        if (res.ok) {
          const data = await res.json();
          if (data.is_connected) {
            setIsConnecting(false);
            setStatusMessage('Cozmo connected! Hardware link active.');
            setStreamKey(Date.now());
            clearInterval(interval);
            return;
          }
          if (!data.is_connecting && attempts > 3) {
            setIsConnecting(false);
            setStatusMessage(data.last_error || 'Cozmo connection failed or timed out. Check robot battery & Wi-Fi.');
            clearInterval(interval);
            return;
          }
        }
      } catch {
        // network issue
      }
      if (attempts >= maxAttempts) {
        setIsConnecting(false);
        setStatusMessage('Cozmo connection attempt timed out.');
        clearInterval(interval);
      }
    }, 1000);

    return () => clearInterval(interval);
  }, [isConnecting, apiBaseUrl, getAuthHeaders]);

  const handleConnectCozmo = useCallback(async () => {
    userForcedDisconnectRef.current = false;
    setIsConnecting(true);
    setStatusMessage('Initiating Cozmo Wi-Fi handshake... Ensure PC is linked to Cozmo_XXXXXX');
    try {
      const res = await fetch(`${apiBaseUrl}/api/cozmo/connect`, {
        method: 'POST',
        headers: getAuthHeaders(true),
        body: JSON.stringify({ start_voice: false }),
      });
      const data = await res.json();
      if (data.status === 'connecting') {
        setStatusMessage('Awaiting robot Wi-Fi link handshake...');
      }
    } catch (e) {
      console.error('Failed to initiate Cozmo connection:', e);
      setStatusMessage('Error contacting backend to connect to Cozmo.');
      setIsConnecting(false);
    }
  }, [apiBaseUrl, getAuthHeaders]);

  const handleDisconnectCozmo = useCallback(async () => {
    userForcedDisconnectRef.current = true;
    setIsConnecting(false);
    setTelemetry((prev) => ({
      ...prev,
      robot: { ...prev.robot, is_connected: false, is_connecting: false },
    }));
    setStatusMessage('Cozmo robot disconnected.');
    setStreamKey(Date.now());

    try {
      await fetch(`${apiBaseUrl}/api/cozmo/disconnect`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
    } catch {
      // ignore
    }
  }, [apiBaseUrl, getAuthHeaders]);

  const sendCommand = useCallback(async (action: string, params: Record<string, unknown> = {}) => {
    if (['drive', 'stop', 'tilt_head', 'lift', 'headlight', 'reset_simulation'].includes(action)) {
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        try {
          wsRef.current.send(JSON.stringify({ action, ...params }));
          return { status: 'success', action };
        } catch {
          // fallback to HTTP
        }
      }
    }

    try {
      const res = await fetch(`${apiBaseUrl}/api/cozmo/command`, {
        method: 'POST',
        headers: getAuthHeaders(true),
        body: JSON.stringify({ action, ...params }),
      });
      return await res.json();
    } catch (e) {
      console.error('Command failed:', e);
    }
  }, [apiBaseUrl, getAuthHeaders]);

  const handleSetCameraSource = useCallback(async (newSource: 'cozmo' | 'webcam') => {
    setCameraSource(newSource);
    await sendCommand('set_camera_source', { source: newSource });
    setStreamKey(Date.now());
  }, [sendCommand]);

  const handleToggleWebcam = useCallback(async () => {
    const targetState = !webcamEnabled;
    setWebcamEnabled(targetState);
    try {
      const res = await sendCommand('toggle_webcam', { enabled: targetState });
      if (res && typeof res.webcam_enabled === 'boolean') {
        setWebcamEnabled(res.webcam_enabled);
      }
    } catch (err) {
      console.error('Toggle webcam failed:', err);
    }
    setStreamKey(Date.now());
  }, [webcamEnabled, sendCommand]);

  const startContinuousDriving = useCallback((direction: string) => {
    activePadDirectionRef.current = direction;
  }, []);

  const stopContinuousDriving = useCallback(() => {
    activePadDirectionRef.current = null;
    sendCommand('stop');
  }, [sendCommand]);

  // 20Hz Driving Controller Loop
  useEffect(() => {
    const loopInterval = setInterval(() => {
      const keys = activeKeysRef.current;
      const pad = activePadDirectionRef.current;
      let speed = 0.0;
      let steer = 0.0;

      if (keys.has('w') || keys.has('arrowup')) speed += 85.0;
      if (keys.has('s') || keys.has('arrowdown')) speed -= 85.0;
      if (keys.has('a') || keys.has('arrowleft')) steer += 65.0;
      if (keys.has('d') || keys.has('arrowright')) steer -= 65.0;

      if (pad === 'forward') speed += 85.0;
      if (pad === 'backward') speed -= 85.0;
      if (pad === 'left') steer += 65.0;
      if (pad === 'right') steer -= 65.0;

      if (speed !== 0.0 || steer !== 0.0) {
        sendCommand('drive', { speed_mms: speed, turn_rate: steer });
      }
    }, 50);

    return () => clearInterval(loopInterval);
  }, [sendCommand]);

  // Keyboard Listeners
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      const key = e.key.toLowerCase();

      if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(key)) {
        activeKeysRef.current.add(key);
        setPressedKeys(new Set(activeKeysRef.current));
      } else if (key === ' ' || key === 'x') {
        activeKeysRef.current.clear();
        activePadDirectionRef.current = null;
        setPressedKeys(new Set());
        sendCommand('stop');
      } else if (key === 'i') {
        sendCommand('tilt_head', { angle_deg: Math.min(44, headPitchRef.current + 6) });
      } else if (key === 'k') {
        sendCommand('tilt_head', { angle_deg: Math.max(-25, headPitchRef.current - 6) });
      } else if (key === 'o' || key === 'p') {
        sendCommand('headlight');
      }
    };

    const handleKeyUp = (e: KeyboardEvent) => {
      const key = e.key.toLowerCase();
      if (activeKeysRef.current.has(key)) {
        activeKeysRef.current.delete(key);
        setPressedKeys(new Set(activeKeysRef.current));
        if (activeKeysRef.current.size === 0 && !activePadDirectionRef.current) {
          sendCommand('stop');
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('keyup', handleKeyUp);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('keyup', handleKeyUp);
    };
  }, [sendCommand]);

  const refreshAnchors = useCallback(async () => {
    try {
      const anchorsRes = await fetch(`${apiBaseUrl}/api/cozmo/anchors`, {
        headers: getAuthHeaders(),
      });
      if (anchorsRes.ok) {
        const anchorsData = await anchorsRes.json();
        const list = Array.isArray(anchorsData) ? anchorsData : anchorsData?.anchors;
        if (Array.isArray(list)) {
          setTelemetry((prev) => ({ ...prev, anchors: list }));
        }
      }
    } catch {
      // ignore network error
    }
  }, [apiBaseUrl, getAuthHeaders]);

  const handleDeleteAnchor = useCallback(async (label: string) => {
    try {
      const res = await fetch(`${apiBaseUrl}/api/cozmo/anchors/${encodeURIComponent(label)}`, {
        method: 'DELETE',
        headers: getAuthHeaders(),
      });
      if (!res.ok) {
        setStatusMessage(`Failed to delete anchor '${label}' (${res.status}).`);
        return;
      }
      setTelemetry((prev) => ({
        ...prev,
        anchors: prev.anchors.filter((a) => a.label !== label),
      }));
      setStatusMessage(`Deleted anchor '${label}'.`);
    } catch (e) {
      console.error('Delete anchor failed:', e);
    }
  }, [apiBaseUrl, getAuthHeaders]);

  const handleToggleAnchorLock = useCallback(async (label: string, isLocked: boolean) => {
    const action = isLocked ? 'unlock' : 'lock';
    try {
      await fetch(`${apiBaseUrl}/api/cozmo/anchors/${encodeURIComponent(label)}/${action}`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      setStatusMessage(`Charger coordinates ${action === 'lock' ? 'locked' : 'unlocked'}.`);
    } catch (e) {
      console.error('Toggle anchor lock failed:', e);
    }
  }, [apiBaseUrl, getAuthHeaders]);

  const handlePlanPath = useCallback(async () => {
    try {
      setStatusMessage('Calculating Two-Way A* Docking Path (50mm buffer)...');
      const res = await fetch(`${apiBaseUrl}/api/cozmo/plan_dock_path`, {
        method: 'POST',
        headers: getAuthHeaders(true),
        body: JSON.stringify({ clearance_mm: 50.0 }),
      });
      const data = await res.json();
      if (data.status === 'success') {
        setStatusMessage(
          `Computed 2-Way A* Path: ${data.plan?.waypoints_count} waypoints (${data.plan?.total_length_mm?.toFixed(0)}mm) in ${data.plan?.execution_time_ms}ms`
        );
      } else {
        setStatusMessage(data.detail || 'Path planning failed.');
      }
    } catch (e) {
      console.error('Plan path request failed:', e);
    }
  }, [apiBaseUrl, getAuthHeaders]);

  const handleSimulateDock = useCallback(async () => {
    try {
      setStatusMessage('Locking charger & calculating Two-Way A* path (50mm clearance)...');
      const res = await fetch(`${apiBaseUrl}/api/cozmo/simulation/dock`, {
        method: 'POST',
        headers: getAuthHeaders(true),
        body: JSON.stringify({ clearance_mm: 50.0 }),
      });
      const data = await res.json();
      if (data.status === 'success') {
        setStatusMessage(
          telemetry.robot.is_connected
            ? 'Autonomous Docking Active: Real Cozmo navigating to charger with 5cm clearance!'
            : 'Simulation Active: Cozmo returning to charger avoiding cubes with 5cm clearance!'
        );
      } else {
        setStatusMessage(data.detail || 'Docking request failed.');
      }
    } catch (e) {
      console.error('Docking request failed:', e);
    }
  }, [apiBaseUrl, getAuthHeaders, telemetry.robot.is_connected]);

  const handleSpawnBlock = useCallback(async (x: number, y: number) => {
    try {
      const blockId = `cube_${Date.now() % 10000}`;
      await fetch(`${apiBaseUrl}/api/cozmo/blocks`, {
        method: 'POST',
        headers: getAuthHeaders(true),
        body: JSON.stringify({
          id: blockId,
          x,
          y,
          radius: 25.0,
          clearance_mm: 50.0,
          label: `Cube ${blockId.slice(-3)}`,
        }),
      });
      setStatusMessage(`Spawned Light Cube at (${(x / 10).toFixed(1)}, ${(y / 10).toFixed(1)})cm.`);
      handlePlanPath();
    } catch (e) {
      console.error('Spawn block failed:', e);
    }
  }, [apiBaseUrl, getAuthHeaders, handlePlanPath]);

  const handleDeleteBlock = useCallback(async (blockId: string) => {
    try {
      await fetch(`${apiBaseUrl}/api/cozmo/blocks/${encodeURIComponent(blockId)}`, {
        method: 'DELETE',
        headers: getAuthHeaders(),
      });
      setStatusMessage(`Deleted block ${blockId}`);
      handlePlanPath();
    } catch (e) {
      console.error('Delete block failed:', e);
    }
  }, [apiBaseUrl, getAuthHeaders, handlePlanPath]);

  const handleResetBlocks = useCallback(async () => {
    try {
      await fetch(`${apiBaseUrl}/api/cozmo/blocks/reset`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      setStatusMessage('Reset blocks to default 3-cube layout.');
      handlePlanPath();
    } catch (e) {
      console.error('Reset blocks failed:', e);
    }
  }, [apiBaseUrl, getAuthHeaders, handlePlanPath]);

  const handleResetSimulation = useCallback(async () => {
    try {
      await fetch(`${apiBaseUrl}/api/cozmo/simulation/reset`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      setStatusMessage('Simulation reset: Cozmo pose returned to origin (0, 0, 0°).');
    } catch (e) {
      console.error('Reset simulation failed:', e);
    }
  }, [apiBaseUrl, getAuthHeaders]);

  return {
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
  };
}
