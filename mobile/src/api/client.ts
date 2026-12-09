import { Platform } from 'react-native';

import { apiBaseUrl } from './config';
import type { CheckRequest, Decision, FeedbackVerdict, PhotoUploaded } from './types';

const TIMEOUT_MS = 30_000;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let res: Response;
  try {
    res = await fetch(`${apiBaseUrl()}${path}`, { ...init, signal: controller.signal });
  } catch (e) {
    const aborted = e instanceof Error && e.name === 'AbortError';
    throw new ApiError(
      aborted
        ? 'The server took too long to respond.'
        : `Can't reach the server at ${apiBaseUrl()}. Check your connection.`,
    );
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch {
      // keep statusText
    }
    throw new ApiError(`Server error (${res.status}): ${detail}`, res.status);
  }
  return (await res.json()) as T;
}

export async function uploadPhoto(uri: string): Promise<PhotoUploaded> {
  const form = new FormData();
  if (Platform.OS === 'web') {
    const blob = await (await fetch(uri)).blob();
    form.append('file', blob, 'sign.jpg');
  } else {
    // React Native's FormData accepts a file descriptor object for local URIs.
    form.append('file', { uri, name: 'sign.jpg', type: 'image/jpeg' } as unknown as Blob);
  }
  return request<PhotoUploaded>('/v1/photos', { method: 'POST', body: form });
}

export function createCheck(body: CheckRequest, idempotencyKey: string): Promise<Decision> {
  return request<Decision>('/v1/checks', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey },
    body: JSON.stringify(body),
  });
}

export function getCheck(id: string): Promise<Decision> {
  return request<Decision>(`/v1/checks/${encodeURIComponent(id)}`, { method: 'GET' });
}

export function sendFeedback(id: string, verdict: FeedbackVerdict, comment?: string): Promise<unknown> {
  return request(`/v1/checks/${encodeURIComponent(id)}/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ verdict, comment }),
  });
}
