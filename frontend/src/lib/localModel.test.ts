import { describe, expect, it } from 'vitest';
import { LEGACY_LOCAL_MODEL, LOCAL_MODEL, migrateLocalModel } from './localModel';

describe('LOCAL_MODEL', () => {
  it('defaults to a tool-capable hosted-Ollama model, not the absent legacy one', () => {
    // Vitest does not set VITE_ULTRON_LOCAL_MODEL, so this is the shipped default.
    expect(LOCAL_MODEL).toBe('qwen3:8b');
    expect(LOCAL_MODEL).not.toBe(LEGACY_LOCAL_MODEL);
  });
});

describe('migrateLocalModel', () => {
  it('moves a saved legacy local pick onto the current local model', () => {
    expect(migrateLocalModel('qwen3.5:2b')).toBe(LOCAL_MODEL);
  });

  it('leaves other saved picks untouched', () => {
    expect(migrateLocalModel('ultron-free')).toBe('ultron-free');
    expect(migrateLocalModel('some-other-model')).toBe('some-other-model');
  });

  it('drops missing or non-string values', () => {
    expect(migrateLocalModel(undefined)).toBeUndefined();
    expect(migrateLocalModel(null)).toBeUndefined();
    expect(migrateLocalModel(42)).toBeUndefined();
    expect(migrateLocalModel('')).toBeUndefined();
  });
});
