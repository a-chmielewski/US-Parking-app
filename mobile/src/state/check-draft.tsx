import { createContext, type ReactNode, useContext, useMemo, useState } from 'react';

import type { SideOfSign } from '@/api/types';

export type DraftPhoto = {
  /** Local, re-encoded JPEG (resized; EXIF not copied). */
  uri: string;
  width: number;
  height: number;
  capturedAt: string;
  /** Server id once uploaded, so a retry does not upload twice. */
  photoId?: string;
};

export type Draft = {
  /** When the check started; used as arrival time. Fixed so retries send an identical request. */
  arrivalIso: string;
  photos: DraftPhoto[];
  durationMinutes: number;
  sideOfSign: SideOfSign;
  permits: string;
  accessiblePlacard: boolean;
  onlySign: boolean;
  atVehicle: boolean;
  /** Reused across retries of the same submission so the server does not duplicate work. */
  idempotencyKey: string;
};

function newKey(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

const emptyDraft = (): Draft => {
  const now = new Date();
  now.setSeconds(0, 0);
  return {
  arrivalIso: now.toISOString(),
  photos: [],
  durationMinutes: 120,
  sideOfSign: 'unknown',
  permits: '',
  accessiblePlacard: false,
  onlySign: false,
  atVehicle: true,
  idempotencyKey: newKey(),
  };
};

type Ctx = {
  draft: Draft;
  update: (patch: Partial<Draft>) => void;
  addPhoto: (p: DraftPhoto) => void;
  removePhoto: (uri: string) => void;
  /** Record the server id after upload; does not change the idempotency key. */
  setPhotoId: (uri: string, photoId: string) => void;
  /** Call after any change that should produce a new decision (answers, photos). */
  renewKey: () => void;
  reset: () => void;
};

const DraftContext = createContext<Ctx | null>(null);

export function DraftProvider({ children }: { children: ReactNode }) {
  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const value = useMemo<Ctx>(
    () => ({
      draft,
      update: (patch) => setDraft((d) => ({ ...d, ...patch, idempotencyKey: newKey() })),
      addPhoto: (p) => setDraft((d) => ({ ...d, photos: [...d.photos, p], idempotencyKey: newKey() })),
      removePhoto: (uri) =>
        setDraft((d) => ({ ...d, photos: d.photos.filter((p) => p.uri !== uri), idempotencyKey: newKey() })),
      setPhotoId: (uri, photoId) =>
        setDraft((d) => ({ ...d, photos: d.photos.map((p) => (p.uri === uri ? { ...p, photoId } : p)) })),
      renewKey: () => setDraft((d) => ({ ...d, idempotencyKey: newKey() })),
      reset: () => setDraft(emptyDraft()),
    }),
    [draft],
  );
  return <DraftContext.Provider value={value}>{children}</DraftContext.Provider>;
}

export function useDraft(): Ctx {
  const ctx = useContext(DraftContext);
  if (!ctx) throw new Error('useDraft must be used inside DraftProvider');
  return ctx;
}
