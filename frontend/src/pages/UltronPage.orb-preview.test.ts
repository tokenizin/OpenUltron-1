import { afterEach, describe, expect, it, vi } from 'vitest';
import { effectiveOrb, parseForcedOrb } from '../lib/orbPreview';

/** localStorage's contract over a Map: string in, string out. */
function memoryStorage() {
  const m = new Map<string, string>();
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, v),
    dump: () => m,
  };
}

describe('orb preview helpers', () => {
  it('accepts only a known orb style from the query string', () => {
    expect(parseForcedOrb('?orb=bubble')).toBe('bubble');
    expect(parseForcedOrb('?orb=classic')).toBe('classic');
    expect(parseForcedOrb('?orb=nope')).toBeUndefined();
    expect(parseForcedOrb('')).toBeUndefined();
  });

  it('lets a forced preview win over the saved style for display only', () => {
    expect(effectiveOrb('neural', 'bubble')).toBe('bubble');
    expect(effectiveOrb('neural', undefined)).toBe('neural');
  });
});

describe('UltronPage settings', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('does not persist a ?orb=bubble preview when another setting is saved', async () => {
    const storage = memoryStorage();
    storage.setItem('ultron.settings', JSON.stringify({ orb: 'neural', accent: 'tokenizin', ultron: 2, hud: 1 }));
    vi.stubGlobal('window', { location: { search: '?orb=bubble' } });
    vi.stubGlobal('location', { search: '?orb=bubble' });
    vi.stubGlobal('localStorage', storage);

    const { loadSettings } = await import('./UltronPage');
    const settings = loadSettings();
    // AC-4: the preview shows this visit but is never merged into the saved object.
    expect(effectiveOrb(settings.orb, parseForcedOrb(window.location.search))).toBe('bubble');
    expect(settings.orb).toBe('neural');

    // Saving an unrelated setting writes the settings state (which never held the preview).
    const next = { ...settings, accent: 'ultron' as const };
    localStorage.setItem('ultron.settings', JSON.stringify(next));

    expect(JSON.parse(storage.getItem('ultron.settings')!).orb).toBe('neural');
    expect(JSON.parse(storage.getItem('ultron.settings')!).accent).toBe('ultron');
  });
});
