import { CameraView, useCameraPermissions } from 'expo-camera';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import { Image } from 'expo-image';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { Body, Button } from '@/components/ui';
import { useDraft } from '@/state/check-draft';
import { space, usePalette } from '@/theme';

const MAX_PHOTOS = 6;
const MAX_WIDTH = 1600;

/** Downscale and re-encode as JPEG. Re-encoding writes a fresh file rather than copying camera EXIF. */
async function prepare(uri: string, width: number) {
  const ctx = ImageManipulator.manipulate(uri);
  if (width > MAX_WIDTH) ctx.resize({ width: MAX_WIDTH, height: null });
  const rendered = await ctx.renderAsync();
  return rendered.saveAsync({ format: SaveFormat.JPEG, compress: 0.8 });
}

export default function Capture() {
  const c = usePalette();
  const { draft, addPhoto, removePhoto } = useDraft();
  const [permission, requestPermission] = useCameraPermissions();
  const camera = useRef<CameraView>(null);
  const [focused, setFocused] = useState(true);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Only one camera preview may be active; unmount it when this screen is not focused.
  useFocusEffect(
    useCallback(() => {
      setFocused(true);
      return () => {
        setFocused(false);
        setReady(false);
      };
    }, []),
  );

  const take = async () => {
    if (!camera.current || busy) return;
    setBusy(true);
    setError(null);
    try {
      const shot = await camera.current.takePictureAsync({ quality: 0.9, exif: false });
      if (!shot) throw new Error('No photo returned');
      const out = await prepare(shot.uri, shot.width);
      addPhoto({ uri: out.uri, width: out.width, height: out.height, capturedAt: new Date().toISOString() });
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not take the photo.');
    } finally {
      setBusy(false);
    }
  };

  if (!permission) return <View style={{ flex: 1, backgroundColor: c.bg }} />;

  if (!permission.granted) {
    return (
      <View style={[styles.centered, { backgroundColor: c.bg }]}>
        <Body>We need the camera to photograph the parking sign. Photos are only used to read the sign.</Body>
        {permission.canAskAgain ? (
          <Button title="Allow camera" onPress={requestPermission} />
        ) : (
          <Body muted>Camera access is turned off. Enable it for this app in your phone&apos;s Settings.</Body>
        )}
      </View>
    );
  }

  const full = draft.photos.length >= MAX_PHOTOS;

  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <View style={styles.cameraWrap}>
        {focused ? (
          <CameraView
            ref={camera}
            style={StyleSheet.absoluteFill}
            facing="back"
            mode="picture"
            onCameraReady={() => setReady(true)}
            onMountError={(e) => setError(e.message)}
          />
        ) : null}
        <View style={styles.hint}>
          <Text style={styles.hintText}>Fit the whole sign pole, top to bottom. Add a second photo if needed.</Text>
        </View>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Take photo"
          disabled={!ready || busy || full}
          onPress={take}
          style={({ pressed }) => [styles.shutter, { opacity: !ready || busy || full ? 0.4 : pressed ? 0.7 : 1 }]}
        />
      </View>

      <View style={styles.bottom}>
        {error ? <Text style={{ color: c.bad }}>{error}</Text> : null}
        <ScrollView horizontal contentContainerStyle={{ gap: space.sm }}>
          {draft.photos.map((p) => (
            <Pressable
              key={p.uri}
              accessibilityLabel="Remove photo"
              onPress={() => removePhoto(p.uri)}
              style={styles.thumbWrap}>
              <Image source={{ uri: p.uri }} style={styles.thumb} contentFit="cover" />
              <Text style={styles.remove}>✕</Text>
            </Pressable>
          ))}
        </ScrollView>
        <Body muted>
          {draft.photos.length === 0
            ? 'No photos yet.'
            : `${draft.photos.length} photo${draft.photos.length > 1 ? 's' : ''}. Tap one to remove it.`}
        </Body>
        <Button title="Continue" disabled={draft.photos.length === 0} onPress={() => router.push('/details')} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  centered: { flex: 1, padding: space.xl, gap: space.lg, justifyContent: 'center' },
  cameraWrap: { flex: 1, backgroundColor: '#000', justifyContent: 'flex-end', alignItems: 'center' },
  hint: { position: 'absolute', top: space.lg, left: space.lg, right: space.lg },
  hintText: {
    color: '#fff',
    backgroundColor: 'rgba(0,0,0,0.55)',
    padding: space.sm,
    borderRadius: 8,
    textAlign: 'center',
  },
  shutter: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: '#fff',
    borderWidth: 5,
    borderColor: 'rgba(255,255,255,0.5)',
    marginBottom: space.xl,
  },
  bottom: { padding: space.lg, gap: space.md },
  thumbWrap: { position: 'relative' },
  thumb: { width: 64, height: 64, borderRadius: 8 },
  remove: {
    position: 'absolute',
    top: 2,
    right: 4,
    color: '#fff',
    fontWeight: '800',
    textShadowColor: '#000',
    textShadowRadius: 3,
  },
});
