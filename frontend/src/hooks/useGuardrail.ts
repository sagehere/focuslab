import { useCallback, useRef, useState } from 'react';

export interface GuardrailState {
  calmOpen: boolean;
  calmReason: string;
  calmBreaksUsed: number;
  rageClickEvents: number;
  registerClick: () => void;
  openCalmBreak: (reason: string) => void;
  closeCalmBreak: () => void;
}

/**
 * Full-site anti-crash emotional guardrail:
 * - Detects rapid rage-clicking (>4 clicks within 1000ms)
 * - Supports voluntary SOS pause or adaptive consecutive-error trigger
 * - Tracks calm_breaks_used & rage_click_events for session reporting
 */
export function useGuardrail(): GuardrailState {
  const [calmOpen, setCalmOpen] = useState(false);
  const [calmReason, setCalmReason] = useState('');
  const [calmBreaksUsed, setCalmBreaksUsed] = useState(0);
  const [rageClickEvents, setRageClickEvents] = useState(0);
  const clickTimestamps = useRef<number[]>([]);

  const openCalmBreak = useCallback((reason: string) => {
    setCalmReason(reason);
    setCalmOpen(true);
    setCalmBreaksUsed((c) => c + 1);
  }, []);

  const closeCalmBreak = useCallback(() => {
    setCalmOpen(false);
  }, []);

  const registerClick = useCallback(() => {
    const now = performance.now();
    clickTimestamps.current = clickTimestamps.current.filter((t) => now - t < 1000);
    clickTimestamps.current.push(now);
    if (clickTimestamps.current.length >= 5) {
      clickTimestamps.current = [];
      setRageClickEvents((r) => r + 1);
      openCalmBreak('检测到连续快速点击，手和大脑都有点着急了。我们先深呼吸 30 秒，稳住节奏！');
    }
  }, [openCalmBreak]);

  return {
    calmOpen,
    calmReason,
    calmBreaksUsed,
    rageClickEvents,
    registerClick,
    openCalmBreak,
    closeCalmBreak,
  };
}
