import type { VisualAnchorData, ObstacleData, RobotPose, BlockData } from './components/SemanticGridMap';

export interface TelemetryData {
  camera_source?: 'cozmo' | 'webcam';
  webcam_enabled?: boolean;
  robot: RobotPose & {
    battery_voltage: number;
    headlight_on: boolean;
    show_heatmap?: boolean;
    webcam_enabled?: boolean;
    camera_source?: 'cozmo' | 'webcam';
    state: string;
    action: string;
    lift_height_mm: number;
    is_connecting?: boolean;
    last_error?: string | null;
  };
  anchors: VisualAnchorData[];
  obstacles: ObstacleData[];
  blocks?: BlockData[];
  path_info?: {
    success?: boolean;
    total_length_mm?: number;
    min_obstacle_distance_mm?: number;
    clearance_buffer_mm?: number;
    approach_point?: [number, number];
    approach_heading_deg?: number;
    nodes_expanded?: number;
    execution_time_ms?: number;
    waypoints_count?: number;
    message?: string;
  };
  simulation?: {
    is_active?: boolean;
    stage?: string;
  };
  detections: Array<{
    label: string;
    confidence: number;
    world_x: number;
    world_y: number;
    distance_mm: number;
  }>;
  path: number[][];
}

export const INITIAL_TELEMETRY: TelemetryData = {
  robot: {
    x: 0,
    y: 0,
    theta_deg: 0,
    head_pitch_deg: 15,
    lift_height_mm: 32,
    battery_voltage: 4.10,
    headlight_on: false,
    is_connected: false,
    is_connecting: false,
    webcam_enabled: true,
    state: 'STANDBY',
    action: 'IDLE',
    camera_source: 'cozmo',
  },
  camera_source: 'cozmo',
  anchors: [],
  obstacles: [],
  blocks: [],
  detections: [],
  path: [],
};
