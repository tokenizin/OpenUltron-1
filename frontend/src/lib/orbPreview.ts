// The orb style shown on the voice page: neural = v3 particle orb (WebGL),
// classic = filament web, bubble = black halftone sphere driven by the voice
// spectrum. Mirrors the `orb` field of the persisted Ultron settings.
export type OrbStyle = 'neural' | 'classic' | 'bubble';

/**
 * Parse a forced orb preview from a URL query string (e.g. `?orb=bubble`).
 * Returns undefined for a missing or unrecognised value. The result is a
 * display-only preview: it must never be merged into the persisted settings,
 * or the next save of any unrelated setting would write it back.
 */
export function parseForcedOrb(search: string): OrbStyle | undefined {
  const forced = new URLSearchParams(search).get('orb');
  return forced === 'neural' || forced === 'classic' || forced === 'bubble' ? forced : undefined;
}

/** The orb style to render: a forced preview wins over the saved setting. */
export function effectiveOrb(saved: OrbStyle, forced: OrbStyle | undefined): OrbStyle {
  return forced ?? saved;
}
