import { router } from 'expo-router';
import { ScrollView, StyleSheet, Text } from 'react-native';

import { apiBaseUrl } from '@/api/config';
import { Body, Button, Card, Label } from '@/components/ui';
import { useDraft } from '@/state/check-draft';
import { space, usePalette } from '@/theme';

export default function Home() {
  const c = usePalette();
  const { reset } = useDraft();

  return (
    <ScrollView style={{ backgroundColor: c.bg }} contentContainerStyle={styles.content}>
      <Text style={[styles.title, { color: c.text }]}>Do I need to pay to park here?</Text>
      <Body muted>
        Photograph the parking sign, tell us how long you&apos;ll stay, and we&apos;ll explain whether you may park and
        whether you need to pay — and what we couldn&apos;t confirm.
      </Body>

      <Button
        title="Check where I parked"
        onPress={() => {
          reset();
          router.push('/capture');
        }}
      />

      <Card>
        <Label>How it works</Label>
        <Body>1. Photograph the whole sign pole, top to bottom.</Body>
        <Body>2. Confirm your location and how long you&apos;ll stay.</Body>
        <Body>3. Get separate answers for parking and payment.</Body>
      </Card>

      <Card>
        <Label>Prototype</Label>
        <Body muted>
          Answers are not legal advice. Always read the posted signs. Results marked “Simulated” are test data.
        </Body>
        <Body muted>Server: {apiBaseUrl()}</Body>
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { padding: space.lg, gap: space.lg },
  title: { fontSize: 28, fontWeight: '800', lineHeight: 34 },
});
