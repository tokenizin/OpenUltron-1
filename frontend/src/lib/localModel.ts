// The HUD's "local only" brain model, sent to /v1/chat/completions when the
// user picks "Local only" instead of the cloud-first Ultron brain.
//
// The previous default (qwen3.5:2b) is not present on the hosted Ollama
// (https://ollama.tokenizin.com), so that route always failed there. The
// default is now qwen3:8b, which that host advertises with tool support.
// Override at build time with VITE_ULTRON_LOCAL_MODEL=<model-on-your-Ollama>.
export const LOCAL_MODEL: string =
  import.meta.env.VITE_ULTRON_LOCAL_MODEL || 'qwen3:8b';

// Settings saved by older builds still carry this value; migrate them so a
// saved "Local only" pick keeps meaning local-only after the default moves.
export const LEGACY_LOCAL_MODEL = 'qwen3.5:2b';

export function migrateLocalModel(savedModel: unknown): string | undefined {
  if (savedModel === LEGACY_LOCAL_MODEL) return LOCAL_MODEL;
  return typeof savedModel === 'string' && savedModel ? savedModel : undefined;
}
