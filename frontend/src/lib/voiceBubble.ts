/**
 * Ultron's "voice bubble": a glossy black sphere covered in a halftone dot lattice.
 *
 * It is the analog-spectrum look. Every ring of dots, from the equator to the
 * poles, is one frequency band (lows at the equator, highs toward the poles), so
 * the bubble swells, brightens and ripples with the *shape* of the voice and not
 * just its loudness. Silence leaves a slowly turning, softly breathing sphere.
 *
 * Plain Canvas 2D: no WebGL needed, and ~3.5k dots are cheap to draw.
 */

const TAU = Math.PI * 2;
export const BUBBLE_BANDS = 24;

/** Fold an analyser's byte spectrum into log-spaced bands, 0..1, low pitch first. */
export function bandsFromSpectrum(
  bins: ArrayLike<number>,
  sampleRate: number,
  out: Float32Array,
  lo = 90,
  hi = 5500,
): Float32Array {
  const n = out.length;
  const binHz = sampleRate / (bins.length * 2);
  for (let b = 0; b < n; b++) {
    const f0 = lo * Math.pow(hi / lo, b / n);
    const f1 = lo * Math.pow(hi / lo, (b + 1) / n);
    const i0 = Math.min(bins.length - 1, Math.max(0, Math.floor(f0 / binHz)));
    const i1 = Math.min(bins.length - 1, Math.max(i0, Math.ceil(f1 / binHz) - 1));
    let s = 0;
    for (let i = i0; i <= i1; i++) s += bins[i];
    out[b] = s / (i1 - i0 + 1) / 255;
  }
  return out;
}

/**
 * A made-up voice spectrum for when no audio stream exists (browser voices, the
 * orb demo): three moving formant humps scaled by the level.
 */
export function synthBands(level: number, t: number, out: Float32Array): Float32Array {
  const n = out.length;
  const syl = 0.6 + 0.4 * Math.sin(t * 7.3);
  for (let b = 0; b < n; b++) {
    const x = b / (n - 1);
    const hump = (c: number, w: number, a: number) => a * Math.exp(-(((x - c) / w) ** 2));
    const shape = hump(0.16 + 0.04 * Math.sin(t * 2.1), 0.12, 1) + hump(0.45 + 0.05 * Math.sin(t * 1.7 + 1), 0.14, 0.7)
      + hump(0.74, 0.12, 0.42);
    const flutter = 0.55 + 0.45 * Math.sin(t * (5 + b * 0.9) + b * 1.7);
    out[b] = Math.min(1, Math.max(0, level * shape * flutter * syl * 1.25));
  }
  return out;
}

export type BubbleFrame = {
  /** CSS pixel size of the (square) canvas; the caller has set the dpr transform */
  size: number;
  /** seconds, and seconds since the last frame */
  t: number;
  dt: number;
  /** overall voice level 0..1 (0 when nobody is talking) */
  level: number;
  /** BUBBLE_BANDS values 0..1, or null for a quiet bubble */
  bands: Float32Array | null;
  /** accent colour '#rrggbb' that the loudest dots warm toward */
  accent: string;
};

const ROWS = 58;
const COLS = 116;
/** light from the upper left, towards the viewer */
const LIGHT = (() => {
  const v = [-0.5, 0.58, 0.64];
  const l = Math.hypot(v[0], v[1], v[2]);
  return v.map((x) => x / l) as [number, number, number];
})();

function sprite(rgb: string): HTMLCanvasElement {
  const c = document.createElement('canvas');
  c.width = c.height = 32;
  const g = c.getContext('2d')!;
  const grad = g.createRadialGradient(16, 16, 0, 16, 16, 16);
  grad.addColorStop(0, `rgba(${rgb},1)`);
  grad.addColorStop(0.35, `rgba(${rgb},0.55)`);
  grad.addColorStop(1, `rgba(${rgb},0)`);
  g.fillStyle = grad;
  g.fillRect(0, 0, 32, 32);
  return c;
}

const hexRgb = (hex: string) => {
  const n = parseInt(hex.replace('#', '').slice(0, 6), 16);
  return `${(n >> 16) & 255},${(n >> 8) & 255},${n & 255}`;
};

export class VoiceBubble {
  private readonly count = ROWS * COLS;
  private readonly nx = new Float32Array(this.count);
  private readonly ny = new Float32Array(this.count);
  private readonly nz = new Float32Array(this.count);
  private readonly phi = new Float32Array(this.count);
  /** 0 at the equator, 1 at the poles: picks the frequency band */
  private readonly lat = new Float32Array(this.count);
  private readonly e = new Float32Array(BUBBLE_BANDS);
  private readonly peak = new Float32Array(BUBBLE_BANDS).fill(0.3);
  private readonly white = sprite('255,255,255');
  private tinted = sprite('255,42,31');
  private tintedFor = '';
  private yaw = 0;
  private lvl = 0;

  constructor() {
    let i = 0;
    for (let r = 0; r < ROWS; r++) {
      const th = (Math.PI * (r + 0.5)) / ROWS;
      for (let c = 0; c < COLS; c++, i++) {
        const ph = (TAU * c) / COLS;
        this.nx[i] = Math.sin(th) * Math.cos(ph);
        this.ny[i] = Math.cos(th);
        this.nz[i] = Math.sin(th) * Math.sin(ph);
        this.phi[i] = ph;
        this.lat[i] = Math.abs(Math.cos(th));
      }
    }
  }

  /** Ease the band energies toward this frame's spectrum: fast attack, slower release. */
  private follow(bands: Float32Array | null, dt: number) {
    const up = 1 - Math.exp(-dt / 0.035), down = 1 - Math.exp(-dt / 0.16);
    for (let b = 0; b < BUBBLE_BANDS; b++) {
      let target = 0;
      if (bands) {
        // per-band auto gain, so quiet highs move as much as booming lows
        this.peak[b] = Math.max(this.peak[b] * Math.pow(0.97, dt * 60 * 0.1), bands[b], 0.18);
        target = Math.min(1, Math.max(0, (bands[b] - 0.05) / (this.peak[b] - 0.05)));
      }
      const k = target > this.e[b] ? up : down;
      this.e[b] += (target - this.e[b]) * k;
    }
  }

  render(g: CanvasRenderingContext2D, f: BubbleFrame) {
    const { size, t } = f;
    const dt = Math.min(Math.max(f.dt, 0), 0.1);
    this.follow(f.bands, dt);
    this.lvl += (f.level - this.lvl) * (1 - Math.exp(-dt / 0.07));
    const lvl = this.lvl;
    this.yaw += (0.12 + 0.55 * lvl) * dt;
    if (this.tintedFor !== f.accent) {
      this.tinted = sprite(hexRgb(f.accent));
      this.tintedFor = f.accent;
    }

    const cx = size / 2, cy = size / 2;
    const R = size * 0.34 * (1 + 0.012 * Math.sin(t * 1.3) + 0.05 * lvl);

    // faint voice aura behind the body
    if (lvl > 0.02) {
      const aura = g.createRadialGradient(cx, cy, R * 0.9, cx, cy, R * (1.35 + 0.4 * lvl));
      aura.addColorStop(0, `rgba(${hexRgb(f.accent)},${0.16 * Math.min(1, lvl * 1.5)})`);
      aura.addColorStop(1, `rgba(${hexRgb(f.accent)},0)`);
      g.fillStyle = aura;
      g.fillRect(0, 0, size, size);
    }

    // glossy black body with an edge that just catches the light
    const body = g.createRadialGradient(cx - R * 0.3, cy - R * 0.36, R * 0.05, cx, cy, R * 1.02);
    body.addColorStop(0, '#242424');
    body.addColorStop(0.45, '#0c0c0c');
    body.addColorStop(1, '#010101');
    g.fillStyle = body;
    g.beginPath();
    g.arc(cx, cy, R * 1.015, 0, TAU);
    g.fill();
    const rim = g.createLinearGradient(cx - R, cy - R, cx + R, cy + R);
    rim.addColorStop(0, 'rgba(255,255,255,0.22)');
    rim.addColorStop(0.4, 'rgba(255,255,255,0.04)');
    rim.addColorStop(1, 'rgba(255,255,255,0.0)');
    g.strokeStyle = rim;
    g.lineWidth = Math.max(1, size / 380);
    g.beginPath();
    g.arc(cx, cy, R * 1.015, 0, TAU);
    g.stroke();

    // the dot lattice
    const cosY = Math.cos(this.yaw), sinY = Math.sin(this.yaw);
    const pitch = 0.26, cosP = Math.cos(pitch), sinP = Math.sin(pitch);
    const dotBase = size * 0.0068;
    const idle = 0.03;
    g.globalCompositeOperation = 'lighter';
    for (let i = 0; i < this.count; i++) {
      const x0 = this.nx[i], y0 = this.ny[i], z0 = this.nz[i];
      const x1 = x0 * cosY + z0 * sinY;
      const z1 = -x0 * sinY + z0 * cosY;
      const y2 = y0 * cosP - z1 * sinP;
      const z2 = y0 * sinP + z1 * cosP;
      if (z2 < -0.02) continue; // back of the sphere

      const bf = this.lat[i] * (BUBBLE_BANDS - 1);
      const b0 = Math.floor(bf), b1 = Math.min(BUBBLE_BANDS - 1, b0 + 1), w = bf - b0;
      const quiet = idle * (0.5 + 0.5 * Math.sin(t * 0.9 + this.lat[i] * 5));
      const e = Math.min(1, this.e[b0] * (1 - w) + this.e[b1] * w + quiet);
      // a ripple that travels round the sphere, strongest where the band is loud
      const wave = 0.5 + 0.5 * Math.sin(3 * this.phi[i] - t * 5 + this.lat[i] * 6);
      const r = R * (1 + 0.15 * e * (0.5 + 0.5 * wave));
      const sx = cx + x1 * r;
      const sy = cy - y2 * r;

      const facing = Math.max(0, z2);
      const diff = Math.max(0, x1 * LIGHT[0] + y2 * LIGHT[1] + z2 * LIGHT[2]);
      const spec = Math.pow(diff, 16);
      const lit = (0.07 + 0.3 * diff * diff + 0.95 * spec) * (0.35 + 0.65 * facing) + 0.95 * e * facing;
      const alpha = Math.min(1, lit);
      if (alpha < 0.02) continue;
      const d = dotBase * (0.4 + 0.6 * facing) * (1 + 1.5 * e) * 2.4;
      g.globalAlpha = alpha;
      g.drawImage(this.white, sx - d / 2, sy - d / 2, d, d);
      if (e > 0.22) {
        g.globalAlpha = Math.min(1, (e - 0.2) * 1.1) * facing * 0.85;
        g.drawImage(this.tinted, sx - d / 2, sy - d / 2, d, d);
      }
    }
    g.globalAlpha = 1;
    g.globalCompositeOperation = 'source-over';
  }
}
