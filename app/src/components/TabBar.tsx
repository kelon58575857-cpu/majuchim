// 하단 탭바 — [홈] [둘러보기] 두 개만. 새 라이브러리 없이 직접 만든다.
import { Pressable, StyleSheet, View } from 'react-native';
import AppText from './AppText';
import { colors, fontSize, spacing } from '../theme';
import Illustration from './Illustration';
import type { IllustrationName } from './Illustration';

export type TabKey = 'home' | 'select';

interface Props {
  current: TabKey;
  onChange: (tab: TabKey) => void;
}

const TABS: { key: TabKey; label: string; icon: IllustrationName }[] = [
  { key: 'home', label: '홈', icon: 'tab-home' },
  { key: 'select', label: '둘러보기', icon: 'tab-browse' },
];

export default function TabBar({ current, onChange }: Props) {
  return (
    <View style={styles.bar}>
      {TABS.map((tab) => {
        const active = tab.key === current;
        const color = active ? colors.primary : colors.textMuted;
        return (
          <Pressable
            key={tab.key}
            accessibilityRole="button"
            accessibilityLabel={tab.label}
            onPress={() => onChange(tab.key)}
            style={styles.tab}
          >
            <View style={!active && styles.inactiveIcon}>
              <Illustration name={tab.icon} size={22} color={color} />
            </View>
            <AppText style={[styles.label, { color }]}>{tab.label}</AppText>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: 'row',
    backgroundColor: colors.card,
    borderTopWidth: 1,
    borderTopColor: colors.border,
    paddingBottom: spacing.sm,
  },
  tab: { flex: 1, minHeight: 60, alignItems: 'center', justifyContent: 'center', gap: 2 },
  inactiveIcon: { opacity: 0.55 },
  label: { fontSize: fontSize.small, fontWeight: '700' },
});
