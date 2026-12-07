/**
 * API client for LivestockGuard mobile app.
 * Same endpoints as the web dashboard.
 */

import axios from 'axios';
import AsyncStorage from '@react-native-async-storage/async-storage';

import { Platform } from 'react-native';
import Constants from 'expo-constants';

// Determine API URL:
// - In dev: Android emulator uses 10.0.2.2, iOS uses localhost
//   If running via QEMU or non-standard emulator, the debuggerHost
//   from Expo gives us the actual Metro host IP which also works for the API.
// - In prod: use the production URL
function getApiBaseUrl(): string {
  if (!__DEV__) return 'https://api.livestockguard.co.za';

  // Expo provides the host IP that Metro is running on — works for any emulator
  const debuggerHost = Constants.expoConfig?.hostUri
    ?? Constants.manifest2?.extra?.expoGo?.debuggerHost
    ?? (Constants as any).manifest?.debuggerHost;

  if (debuggerHost) {
    const hostIp = debuggerHost.split(':')[0];
    return `http://${hostIp}:8000`;
  }

  // Fallback: standard emulator mappings
  if (Platform.OS === 'android') return 'http://10.0.2.2:8000';
  return 'http://localhost:8000';
}

const API_BASE_URL = getApiBaseUrl();

/** The resolved API base URL. Exported so the UI can surface it in network-error messages. */
export const apiBaseUrl = API_BASE_URL;

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 15000,
});

// Attach auth token to every request
api.interceptors.request.use(async (config) => {
  const token = await AsyncStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Handle 401 responses — clear stale tokens so the app returns to login
let logoutCallback: (() => void) | null = null;

export function setLogoutCallback(cb: () => void) {
  logoutCallback = cb;
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (error.response?.status === 401) {
      // Token expired or invalid — clear stored auth and trigger logout
      await AsyncStorage.removeItem('auth_token');
      await AsyncStorage.removeItem('user_role');
      if (logoutCallback) logoutCallback();
    }
    return Promise.reject(error);
  }
);

// Auth functions
export async function login(email: string, password: string) {
  const resp = await api.post('/api/auth/login', { email, password });
  const { access_token, user } = resp.data;
  await AsyncStorage.setItem('auth_token', access_token);
  await AsyncStorage.setItem('user_role', user?.role || 'viewer');
  return resp.data;
}

export async function logout() {
  await AsyncStorage.removeItem('auth_token');
  await AsyncStorage.removeItem('user_role');
}

export async function getToken() {
  return AsyncStorage.getItem('auth_token');
}

export async function getUserRole() {
  return AsyncStorage.getItem('user_role');
}

// Farm functions

export interface Farm {
  id: string;
  name: string;
  location?: string;
  latitude?: number;
  longitude?: number;
}

/** Fetch farms accessible to the current user */
export async function getMyFarms(): Promise<Farm[]> {
  const resp = await api.get('/api/v1/assignments/me/farms');
  // Map API response shape {farm_id, farm_name, latitude, longitude} to our Farm interface
  return resp.data.map((f: any) => ({
    id: f.farm_id,
    name: f.farm_name,
    location: f.role_at_farm,
    latitude: f.latitude,
    longitude: f.longitude,
  }));
}

/** Get the last selected farm ID from local storage */
export async function getSelectedFarmId(): Promise<string | null> {
  return AsyncStorage.getItem('selected_farm_id');
}

/** Persist the selected farm ID to local storage */
export async function setSelectedFarmId(farmId: string): Promise<void> {
  await AsyncStorage.setItem('selected_farm_id', farmId);
}

// ─── Robotic Herdsman ────────────────────────────────────────────────────────
// Mirrors the /api/v1/robots surface. A herding robot is a mobile, non-animal
// device (typically 4 per farm) that keeps cattle inside their boundary.

export interface Robot {
  id: string;
  farm_id: string;
  serial_number: string;
  name: string;
  model: string;                 // 'wheeled' | 'quadruped' | 'humanoid' | 'drone'
  status: string;                // idle | patrolling | enroute | shepherding | charging | fault | offline
  last_latitude?: number;
  last_longitude?: number;
  heading_deg?: number;
  battery_pct?: number;
  current_job_id?: string;
  home_latitude?: number;
  home_longitude?: number;
  max_speed_mps: number;
  last_seen?: string;
}

export interface HerdingStatus {
  farm_id: string;
  robots_total: number;
  robots_active: number;   // enroute or shepherding
  robots_charging: number;
  active_jobs: number;
}

/** Fetch the herding-robot fleet for a farm. */
export async function getRobots(farmId: string): Promise<Robot[]> {
  const resp = await api.get(`/api/v1/robots?farm_id=${farmId}`);
  return resp.data;
}

/** Fleet + job containment summary for a farm (for the Herding panel). */
export async function getHerdingStatus(farmId: string): Promise<HerdingStatus> {
  const resp = await api.get(`/api/v1/robots/herding/status?farm_id=${farmId}`);
  return resp.data;
}

/**
 * Issue a manual override to one robot. `move_to`/`shepherd` need target coords.
 * Published to the same MQTT topic the orchestrator uses.
 */
export async function sendRobotCommand(
  serial: string,
  command: 'move_to' | 'return_home' | 'stop' | 'patrol' | 'shepherd',
  target?: { latitude: number; longitude: number },
): Promise<void> {
  await api.post(`/api/v1/robots/${serial}/command`, {
    command,
    latitude: target?.latitude,
    longitude: target?.longitude,
  });
}

/** Emergency stop: halt every robot on a farm. Returns count published. */
export async function stopAllRobots(farmId: string): Promise<{ robots: number; commands_published: number }> {
  const resp = await api.post(`/api/v1/robots/herding/stop-all?farm_id=${farmId}`);
  return resp.data;
}
