import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { DarkTheme, DefaultTheme, Stack, ThemeProvider } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useState } from 'react';
import { useColorScheme } from 'react-native';

import { DraftProvider } from '@/state/check-draft';

export default function RootLayout() {
  const scheme = useColorScheme();
  const [queryClient] = useState(
    () =>
      new QueryClient({
        // Never retry automatically: a check may incur model cost; the user retries explicitly.
        defaultOptions: { queries: { retry: 1, staleTime: Infinity }, mutations: { retry: 0 } },
      }),
  );
  return (
    <QueryClientProvider client={queryClient}>
      <DraftProvider>
        <ThemeProvider value={scheme === 'dark' ? DarkTheme : DefaultTheme}>
          <StatusBar style="auto" />
          <Stack>
            <Stack.Screen name="index" options={{ title: 'Parking Check' }} />
            <Stack.Screen name="capture" options={{ title: 'Photograph the sign' }} />
            <Stack.Screen name="details" options={{ title: 'Your stay' }} />
            <Stack.Screen name="result/[id]" options={{ title: 'Result' }} />
          </Stack>
        </ThemeProvider>
      </DraftProvider>
    </QueryClientProvider>
  );
}
