import { useColorScheme } from 'react-native';

const light = {
  bg: '#F6F7F9',
  card: '#FFFFFF',
  text: '#101418',
  muted: '#5B6470',
  border: '#DDE1E6',
  primary: '#1F5FBF',
  primaryText: '#FFFFFF',
  good: '#1E7B3A',
  goodBg: '#E5F4EA',
  bad: '#B3261E',
  badBg: '#FBE7E6',
  warn: '#8A5A00',
  warnBg: '#FFF2D6',
  unknown: '#4A5360',
  unknownBg: '#ECEEF1',
};

const dark: typeof light = {
  bg: '#0E1115',
  card: '#181C22',
  text: '#EEF1F4',
  muted: '#9AA3AE',
  border: '#2A3038',
  primary: '#5B95F0',
  primaryText: '#0E1115',
  good: '#6FD08C',
  goodBg: '#16301F',
  bad: '#FF8A80',
  badBg: '#3A1A18',
  warn: '#F2C14E',
  warnBg: '#3A2E10',
  unknown: '#C2C9D2',
  unknownBg: '#262B33',
};

export type Palette = typeof light;

export function usePalette(): Palette {
  return useColorScheme() === 'dark' ? dark : light;
}

export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24 } as const;
