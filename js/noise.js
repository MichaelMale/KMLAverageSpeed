// Seeded 2D simplex noise (based on the public-domain reference algorithm by
// Stefan Gustavson). Used for procedural terrain generation.

export class SimplexNoise {
  constructor(seed = 0) {
    const p = new Uint8Array(256);
    for (let i = 0; i < 256; i++) p[i] = i;

    // mulberry32 PRNG for a deterministic, seeded shuffle.
    let a = (seed >>> 0) || 1;
    const rand = () => {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };

    for (let i = 255; i > 0; i--) {
      const j = Math.floor(rand() * (i + 1));
      const tmp = p[i];
      p[i] = p[j];
      p[j] = tmp;
    }

    this.perm = new Uint8Array(512);
    for (let i = 0; i < 512; i++) this.perm[i] = p[i & 255];
  }

  static grad(hash, x, y) {
    const h = hash & 7;
    const u = h < 4 ? x : y;
    const v = h < 4 ? y : x;
    return (h & 1 ? -u : u) + (h & 2 ? -2 * v : 2 * v);
  }

  noise2D(xin, yin) {
    const F2 = 0.5 * (Math.sqrt(3) - 1);
    const G2 = (3 - Math.sqrt(3)) / 6;

    const s = (xin + yin) * F2;
    const i = Math.floor(xin + s);
    const j = Math.floor(yin + s);
    const t = (i + j) * G2;
    const x0 = xin - (i - t);
    const y0 = yin - (j - t);

    let i1, j1;
    if (x0 > y0) {
      i1 = 1;
      j1 = 0;
    } else {
      i1 = 0;
      j1 = 1;
    }

    const x1 = x0 - i1 + G2;
    const y1 = y0 - j1 + G2;
    const x2 = x0 - 1 + 2 * G2;
    const y2 = y0 - 1 + 2 * G2;

    const ii = i & 255;
    const jj = j & 255;
    const gi0 = this.perm[ii + this.perm[jj]];
    const gi1 = this.perm[ii + i1 + this.perm[jj + j1]];
    const gi2 = this.perm[ii + 1 + this.perm[jj + 1]];

    let n0 = 0.5 - x0 * x0 - y0 * y0;
    n0 = n0 < 0 ? 0 : Math.pow(n0, 4) * SimplexNoise.grad(gi0, x0, y0);

    let n1 = 0.5 - x1 * x1 - y1 * y1;
    n1 = n1 < 0 ? 0 : Math.pow(n1, 4) * SimplexNoise.grad(gi1, x1, y1);

    let n2 = 0.5 - x2 * x2 - y2 * y2;
    n2 = n2 < 0 ? 0 : Math.pow(n2, 4) * SimplexNoise.grad(gi2, x2, y2);

    return 70 * (n0 + n1 + n2);
  }
}
