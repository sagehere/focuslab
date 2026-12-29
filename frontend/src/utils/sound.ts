// Gentle Web Audio synthesizer — strictly avoids harsh error buzzers that trigger frustration.

let audioCtx: AudioContext | null = null;

function getCtx(): AudioContext | null {
  if (typeof window === 'undefined') return null;
  if (!audioCtx) {
    const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (Ctx) audioCtx = new Ctx();
  }
  if (audioCtx && audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {});
  }
  return audioCtx;
}

function playTone(freq: number, durationMs: number, volume = 0.08, type: OscillatorType = 'sine') {
  const ctx = getCtx();
  if (!ctx) return;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.value = freq;
  const now = ctx.currentTime;
  gain.gain.setValueAtTime(0.0001, now);
  gain.gain.exponentialRampToValueAtTime(volume, now + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.0001, now + durationMs / 1000);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + durationMs / 1000 + 0.02);
}

export const sound = {
  // Soft warm marimba-like chime for correct response
  correct() {
    playTone(523.25, 110, 0.07, 'sine');
    setTimeout(() => playTone(659.25, 140, 0.06, 'sine'), 70);
  },
  // Soft muted wood tap for gentle correction (never a harsh buzzer)
  gentleHint() {
    playTone(310, 120, 0.05, 'triangle');
  },
  // Crisp short stop-signal cue
  stopCue() {
    playTone(440, 90, 0.07, 'triangle');
  },
  // Soft calm chime for breathing step
  breathe() {
    playTone(392, 260, 0.04, 'sine');
  },
};
