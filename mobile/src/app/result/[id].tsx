import { useMutation, useQuery } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from 'react-native';

import { getCheck, sendFeedback } from '@/api/client';
import type { Decision, NextAction } from '@/api/types';
import { Body, Button, Card, Collapsible, Label } from '@/components/ui';
import { formatMoney, formatTime, parkingLook, paymentLook } from '@/lib/format';
import { useDraft } from '@/state/check-draft';
import { type Palette, space, usePalette } from '@/theme';

function StatusCard({ label, title, fg, bg }: { label: string; title: string; fg: string; bg: string }) {
  return (
    <View style={[styles.status, { backgroundColor: bg }]} accessible accessibilityLabel={`${label}: ${title}`}>
      <Text style={[styles.statusLabel, { color: fg }]}>{label}</Text>
      <Text style={[styles.statusTitle, { color: fg }]}>{title}</Text>
    </View>
  );
}

function Fact({ label, value }: { label: string; value: string | null | undefined }) {
  const c = usePalette();
  if (!value) return null;
  return (
    <View style={styles.fact}>
      <Text style={{ color: c.muted, fontSize: 15 }}>{label}</Text>
      <Text style={{ color: c.text, fontSize: 16, fontWeight: '700' }}>{value}</Text>
    </View>
  );
}

const ACTION_ICON: Record<NextAction['action'], string> = {
  pay: '💳',
  move_by: '⏰',
  confirm_location: '📍',
  take_photo: '📷',
  answer_question: '❓',
  check_condition: '🔎',
  none: '✓',
};

function Result({ d, c }: { d: Decision; c: Palette }) {
  const { renewKey } = useDraft();
  const tz = d.evaluated_interval.time_zone;
  const p = parkingLook[d.parking_status];
  const pay = paymentLook[d.payment_status];
  const feedback = useMutation({ mutationFn: (ok: boolean) => sendFeedback(d.decision_id, ok ? 'correct' : 'other') });

  return (
    <ScrollView style={{ backgroundColor: c.bg }} contentContainerStyle={styles.content}>
      {d.simulated ? (
        <View style={[styles.banner, { backgroundColor: c.warnBg }]}>
          <Text style={{ color: c.warn, fontWeight: '700' }}>
            Simulated result — test data, not a real reading of your sign.
          </Text>
        </View>
      ) : null}

      <View style={styles.statusRow}>
        <StatusCard
          label="Parking"
          title={
            d.parking_status === 'conditional' && d.must_leave_by
              ? `Until ${formatTime(d.must_leave_by, tz, false)}`
              : p.title
          }
          fg={c[p.fg]}
          bg={c[p.bg]}
        />
        <StatusCard label="Payment" title={pay.title} fg={c[pay.fg]} bg={c[pay.bg]} />
      </View>

      <Card>
        <Body>{d.explanation.replace(/^\[Simulated\] /, '')}</Body>
        <Fact label="Move by" value={d.must_leave_by ? formatTime(d.must_leave_by, tz) : null} />
        <Fact label="Estimated cost" value={formatMoney(d.total_price)} />
        <Fact label="Time limit" value={d.max_stay_minutes ? `${d.max_stay_minutes} min` : null} />
        <Fact label="Rules change at" value={d.recheck_at ? formatTime(d.recheck_at, tz) : null} />
        <Fact
          label="Your stay"
          value={`${formatTime(d.evaluated_interval.start, tz)} – ${formatTime(d.evaluated_interval.end, tz)}`}
        />
      </Card>

      <Card>
        <Label>What to do</Label>
        {(d.next_actions ?? []).map((a, i) => (
          <Body key={i}>
            {ACTION_ICON[a.action]} {a.prompt}
          </Body>
        ))}
      </Card>

      <Button
        title="Add a photo or answer and check again"
        variant="secondary"
        onPress={() => {
          renewKey();
          router.back();
        }}
      />

      <Collapsible title="Time breakdown">
        {(d.segments ?? []).map((s, i) => (
          <View key={i} style={{ gap: 2 }}>
            <Text style={{ color: c.text, fontWeight: '700' }}>
              {formatTime(s.interval.start, tz)} – {formatTime(s.interval.end, tz)}
            </Text>
            <Body muted>
              Parking: {parkingLook[s.parking_status].title} · Payment: {paymentLook[s.payment_status].title}
              {s.price_per_hour ? ` (${formatMoney(s.price_per_hour)}/h)` : ''}
            </Body>
          </View>
        ))}
      </Collapsible>

      <Collapsible title="What we read">
        {(d.evidence ?? []).length === 0 ? <Body muted>No sign text was read.</Body> : null}
        {(d.evidence ?? []).map((e) => (
          <Body key={e.evidence_id}>“{e.observed_text}”</Body>
        ))}
      </Collapsible>

      <Collapsible title={`What we couldn't confirm (${(d.missing_context ?? []).length})`}>
        {(d.missing_context ?? []).map((m, i) => (
          <Body key={i} muted>
            • {m.detail}
          </Body>
        ))}
      </Collapsible>

      <Collapsible title={`Confidence: ${d.confidence}`}>
        {(d.confidence_reasons ?? []).map((r, i) => (
          <Body key={i} muted>
            • {r}
          </Body>
        ))}
        <Body muted>Based on: {d.coverage.basis}</Body>
        <Body muted>
          Assumed vehicle: {d.assumptions.category}
          {d.assumptions.permits?.length ? `, permits: ${d.assumptions.permits.join(', ')}` : ', no permits'}
        </Body>
      </Collapsible>

      <Card>
        <Label>Was this right?</Label>
        {feedback.isSuccess ? (
          <Body muted>Thanks — noted.</Body>
        ) : (
          <View style={styles.statusRow}>
            <View style={{ flex: 1 }}>
              <Button title="Yes" variant="secondary" onPress={() => feedback.mutate(true)} />
            </View>
            <View style={{ flex: 1 }}>
              <Button title="No" variant="secondary" onPress={() => feedback.mutate(false)} />
            </View>
          </View>
        )}
      </Card>

      <Button title="New check" onPress={() => router.dismissTo('/')} />
      <Body muted>Not legal advice. Always read the posted signs.</Body>
    </ScrollView>
  );
}

export default function ResultScreen() {
  const c = usePalette();
  const { id } = useLocalSearchParams<{ id: string }>();
  const q = useQuery({ queryKey: ['check', id], queryFn: () => getCheck(id), enabled: !!id });

  if (q.isPending) {
    return (
      <View style={[styles.centered, { backgroundColor: c.bg }]}>
        <ActivityIndicator />
      </View>
    );
  }
  if (q.isError) {
    return (
      <View style={[styles.centered, { backgroundColor: c.bg }]}>
        <Body>{q.error instanceof Error ? q.error.message : 'Could not load the result.'}</Body>
        <Button title="Retry" onPress={() => q.refetch()} />
      </View>
    );
  }
  return <Result d={q.data} c={c} />;
}

const styles = StyleSheet.create({
  content: { padding: space.lg, gap: space.lg },
  centered: { flex: 1, padding: space.xl, gap: space.lg, justifyContent: 'center' },
  banner: { padding: space.md, borderRadius: 10 },
  statusRow: { flexDirection: 'row', gap: space.md },
  status: { flex: 1, borderRadius: 14, padding: space.lg, gap: 4 },
  statusLabel: { fontSize: 13, fontWeight: '700', textTransform: 'uppercase', letterSpacing: 0.5 },
  statusTitle: { fontSize: 20, fontWeight: '800' },
  fact: { flexDirection: 'row', justifyContent: 'space-between', gap: space.md },
});
