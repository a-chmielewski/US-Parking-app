import { useMutation, useQueryClient } from '@tanstack/react-query';
import * as Location from 'expo-location';
import { router } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, TextInput } from 'react-native';

import { createCheck, uploadPhoto } from '@/api/client';
import type { CheckRequest, SideOfSign } from '@/api/types';
import { Body, Button, Card, Chips, Label, Toggle } from '@/components/ui';
import { deviceTimeZone, formatDuration, formatTime } from '@/lib/format';
import { useDraft } from '@/state/check-draft';
import { space, usePalette } from '@/theme';

type Fix = { lat: number; lon: number; accuracy: number | null; at: string };
type FixState = { kind: 'loading' } | { kind: 'ok'; fix: Fix } | { kind: 'unavailable'; reason: string };

const DURATIONS = [30, 60, 120, 180, 240, 480].map((m) => ({ value: m, label: formatDuration(m) }));
const SIDES: { value: SideOfSign; label: string }[] = [
  { value: 'left', label: 'Left of pole' },
  { value: 'right', label: 'Right of pole' },
  { value: 'unknown', label: 'Not sure' },
];

async function readFix(): Promise<FixState> {
  try {
    const perm = await Location.requestForegroundPermissionsAsync();
    if (!perm.granted) {
      return { kind: 'unavailable', reason: 'Location permission not granted. We will use the photos only.' };
    }
    const loc = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High });
    return {
      kind: 'ok',
      fix: {
        lat: loc.coords.latitude,
        lon: loc.coords.longitude,
        accuracy: loc.coords.accuracy,
        at: new Date(loc.timestamp).toISOString(),
      },
    };
  } catch (e) {
    return { kind: 'unavailable', reason: e instanceof Error ? e.message : 'Location unavailable.' };
  }
}

export default function Details() {
  const c = usePalette();
  const queryClient = useQueryClient();
  const { draft, update, setPhotoId, renewKey } = useDraft();
  const [fix, setFix] = useState<FixState>({ kind: 'loading' });
  const timeZone = deviceTimeZone();

  const applyFix = useCallback(
    (next: FixState) => {
      setFix(next);
      if (next.kind === 'ok') renewKey(); // the request body changed, so it must not reuse the old key
    },
    [renewKey],
  );

  const retryLocate = () => {
    setFix({ kind: 'loading' });
    readFix().then(applyFix);
  };

  // Locate once on entry. `renewKey` changes identity with the draft, so it's deliberately not a dependency.
  useEffect(() => {
    let cancelled = false;
    readFix().then((next) => {
      if (!cancelled) applyFix(next);
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const departure = new Date(new Date(draft.arrivalIso).getTime() + draft.durationMinutes * 60_000).toISOString();

  const submit = useMutation({
    mutationFn: async () => {
      const ids: string[] = [];
      for (const p of draft.photos) {
        if (p.photoId) {
          ids.push(p.photoId);
          continue;
        }
        const uploaded = await uploadPhoto(p.uri);
        setPhotoId(p.uri, uploaded.photo_id);
        ids.push(uploaded.photo_id);
      }
      const point = fix.kind === 'ok' ? { lat: fix.fix.lat, lon: fix.fix.lon } : null;
      const body: CheckRequest = {
        photos: draft.photos.map((p, i) => ({ photo_id: ids[i], role: 'sign_stack_wide', captured_at: p.capturedAt })),
        device_fix:
          fix.kind === 'ok' && point
            ? { point, accuracy_m: fix.fix.accuracy ?? undefined, captured_at: fix.fix.at }
            : undefined,
        vehicle_location:
          draft.atVehicle && point ? { point, street_side: 'unknown', user_confirmed: true } : undefined,
        stay: { start: draft.arrivalIso, end: departure, time_zone: timeZone },
        vehicle: {
          category: 'passenger',
          permits: draft.permits
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean),
          accessible_parking_placard: draft.accessiblePlacard,
        },
        side_of_sign: draft.sideOfSign,
        user_confirms_only_signs: draft.onlySign,
      };
      return createCheck(body, draft.idempotencyKey);
    },
    onSuccess: (decision) => {
      queryClient.setQueryData(['check', decision.decision_id], decision);
      router.push({ pathname: '/result/[id]', params: { id: decision.decision_id } });
    },
  });

  return (
    <ScrollView style={{ backgroundColor: c.bg }} contentContainerStyle={styles.content}>
      <Card>
        <Label>Location</Label>
        {fix.kind === 'loading' ? <Body muted>Finding your location…</Body> : null}
        {fix.kind === 'ok' ? (
          <>
            <Body>
              {fix.fix.lat.toFixed(5)}, {fix.fix.lon.toFixed(5)}
              {fix.fix.accuracy != null ? `  (±${Math.round(fix.fix.accuracy)} m)` : ''}
            </Body>
            {fix.fix.accuracy != null && fix.fix.accuracy > 30 ? (
              <Body muted>Location is approximate. That&apos;s OK — the sign photo matters most.</Body>
            ) : null}
            <Toggle
              label="I'm standing at my car"
              hint="Turn off if you walked away from the vehicle to photograph the sign."
              value={draft.atVehicle}
              onChange={(v) => update({ atVehicle: v })}
            />
          </>
        ) : null}
        {fix.kind === 'unavailable' ? (
          <>
            <Body muted>{fix.reason}</Body>
            <Button title="Try again" variant="secondary" onPress={retryLocate} />
          </>
        ) : null}
      </Card>

      <Card>
        <Label>How long will you stay?</Label>
        <Chips options={DURATIONS} value={draft.durationMinutes} onChange={(v) => update({ durationMinutes: v })} />
        <Body muted>
          Arrived {formatTime(draft.arrivalIso, timeZone)} · leaving {formatTime(departure, timeZone)}
        </Body>
      </Card>

      <Card>
        <Label>Facing the sign, where is your car?</Label>
        <Body muted>Arrows on signs limit which side they apply to.</Body>
        <Chips options={SIDES} value={draft.sideOfSign} onChange={(v) => update({ sideOfSign: v })} />
      </Card>

      <Card>
        <Label>About you</Label>
        <Body muted>Assumed: ordinary passenger car, no local parking permit.</Body>
        <TextInput
          value={draft.permits}
          onChangeText={(t) => update({ permits: t })}
          placeholder="Permits you hold, e.g. Area R (optional)"
          placeholderTextColor={c.muted}
          autoCapitalize="words"
          accessibilityLabel="Parking permits you hold"
          style={[styles.input, { color: c.text, borderColor: c.border, backgroundColor: c.card }]}
        />
        <Toggle
          label="Accessible parking placard"
          value={draft.accessiblePlacard}
          onChange={(v) => update({ accessiblePlacard: v })}
        />
        <Toggle
          label="This is the only sign for my space"
          hint="I checked along the block and no other sign applies. Without this we can't say parking is free or allowed."
          value={draft.onlySign}
          onChange={(v) => update({ onlySign: v })}
        />
      </Card>

      {submit.isError ? (
        <Text style={{ color: c.bad }}>{submit.error instanceof Error ? submit.error.message : 'Failed.'}</Text>
      ) : null}
      <Button
        title={submit.isError ? 'Try again' : 'Check parking'}
        loading={submit.isPending}
        disabled={fix.kind === 'loading' || draft.photos.length === 0}
        onPress={() => submit.mutate()}
      />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { padding: space.lg, gap: space.lg },
  input: { borderWidth: 1, borderRadius: 10, padding: space.md, fontSize: 16 },
});
