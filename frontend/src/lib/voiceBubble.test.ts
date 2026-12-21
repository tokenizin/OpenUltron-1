import { describe, expect, it } from 'vitest';
import { BUBBLE_BANDS, bandsFromSpectrum, synthBands } from './voiceBubble';

describe('bandsFromSpectrum', () => {
  const rate = 48000;
  const bins = (hz: number) => {
    const a = new Uint8Array(512); // fftSize 1024
    a[Math.round(hz / (rate / 1024))] = 255;
    return a;
  };

  it('puts low pitches in low bands and high pitches in high bands', () => {
    const peakBand = (hz: number) => {
      const out = bandsFromSpectrum(bins(hz), rate, new Float32Array(BUBBLE_BANDS));
      return out.indexOf(Math.max(...out));
    };
    expect(peakBand(150)).toBeLessThan(peakBand(1000));
    expect(peakBand(1000)).toBeLessThan(peakBand(4000));
  });

  it('stays within 0..1 and is silent for silence', () => {
    const out = bandsFromSpectrum(new Uint8Array(512), rate, new Float32Array(BUBBLE_BANDS));
    expect(Math.max(...out)).toBe(0);
    const loud = bandsFromSpectrum(new Uint8Array(512).fill(255), rate, new Float32Array(BUBBLE_BANDS));
    expect(Math.max(...loud)).toBeLessThanOrEqual(1);
  });
});

describe('synthBands', () => {
  it('is quiet at level 0 and bounded at level 1', () => {
    const out = new Float32Array(BUBBLE_BANDS);
    synthBands(0, 1.2, out);
    expect(Math.max(...out)).toBe(0);
    for (let t = 0; t < 5; t += 0.07) {
      synthBands(1, t, out);
      for (const v of out) {
        expect(v).toBeGreaterThanOrEqual(0);
        expect(v).toBeLessThanOrEqual(1);
      }
    }
  });
});
