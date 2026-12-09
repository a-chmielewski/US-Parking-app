import Constants from 'expo-constants';
import { Platform } from 'react-native';

const API_PORT = 8000;

/**
 * Backend base URL.
 * 1. EXPO_PUBLIC_API_URL if set (e.g. a hosted POC).
 * 2. In development, the computer running the Expo dev server, on port 8000. A phone's "localhost" is the phone
 *    itself, so we reuse the LAN host Expo already connected to. Start the API with `--host 0.0.0.0`.
 */
export function apiBaseUrl(): string {
  const fromEnv = process.env.EXPO_PUBLIC_API_URL;
  if (fromEnv) return fromEnv.replace(/\/$/, '');
  if (Platform.OS === 'web' && typeof window !== 'undefined') {
    return `${window.location.protocol}//${window.location.hostname}:${API_PORT}`;
  }
  const hostUri = Constants.expoConfig?.hostUri; // e.g. "192.168.1.20:8081"
  const host = hostUri?.split(':')[0] ?? 'localhost';
  return `http://${host}:${API_PORT}`;
}
