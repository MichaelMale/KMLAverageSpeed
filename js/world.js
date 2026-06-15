import * as THREE from 'three';
import { SimplexNoise } from './noise.js';
import { BLOCK, BLOCK_COLORS, FACE_SHADE, isSolid } from './blocks.js';

export const CHUNK_SIZE = 16;
export const WORLD_HEIGHT = 48;
export const WORLD_SIZE_CHUNKS = 5;
export const WORLD_SIZE = WORLD_SIZE_CHUNKS * CHUNK_SIZE;

const SAND_LEVEL = 18;

// Each face: outward normal + 4 corner offsets (CCW order when viewed from outside).
const FACES = [
  { normal: [1, 0, 0], corners: [[1, 0, 0], [1, 1, 0], [1, 1, 1], [1, 0, 1]] }, // +x
  { normal: [-1, 0, 0], corners: [[0, 0, 1], [0, 1, 1], [0, 1, 0], [0, 0, 0]] }, // -x
  { normal: [0, 1, 0], corners: [[0, 1, 0], [0, 1, 1], [1, 1, 1], [1, 1, 0]] }, // +y (top)
  { normal: [0, -1, 0], corners: [[0, 0, 1], [0, 0, 0], [1, 0, 0], [1, 0, 1]] }, // -y (bottom)
  { normal: [0, 0, 1], corners: [[1, 0, 1], [1, 1, 1], [0, 1, 1], [0, 0, 1]] }, // +z
  { normal: [0, 0, -1], corners: [[0, 0, 0], [0, 1, 0], [1, 1, 0], [1, 0, 0]] }, // -z
];

export class World {
  constructor(scene, seed = 1337) {
    this.scene = scene;
    this.blocks = new Uint8Array(WORLD_SIZE * WORLD_HEIGHT * WORLD_SIZE);
    this.noise = new SimplexNoise(seed);
    this.chunkMeshes = new Map();

    this.generateTerrain();
    this.buildAllChunks();
  }

  index(x, y, z) {
    return (y * WORLD_SIZE + z) * WORLD_SIZE + x;
  }

  inBounds(x, y, z) {
    return x >= 0 && x < WORLD_SIZE && y >= 0 && y < WORLD_HEIGHT && z >= 0 && z < WORLD_SIZE;
  }

  getBlock(x, y, z) {
    if (!this.inBounds(x, y, z)) {
      // Below the world: treat as solid stone so chunks don't render an
      // open bottom and the player can't fall through. Outside the
      // horizontal bounds or above the world: treat as air.
      return y < 0 ? BLOCK.STONE : BLOCK.AIR;
    }
    return this.blocks[this.index(x, y, z)];
  }

  setBlock(x, y, z, id) {
    if (!this.inBounds(x, y, z)) return;
    this.blocks[this.index(x, y, z)] = id;
  }

  heightAt(x, z) {
    const n1 = this.noise.noise2D(x * 0.03, z * 0.03);
    const n2 = this.noise.noise2D(x * 0.08, z * 0.08) * 0.5;
    const h = (n1 + n2) / 1.5;
    return Math.max(2, Math.floor(20 + h * 10));
  }

  generateTerrain() {
    for (let x = 0; x < WORLD_SIZE; x++) {
      for (let z = 0; z < WORLD_SIZE; z++) {
        const h = this.heightAt(x, z);
        for (let y = 0; y <= h; y++) {
          let id;
          if (y === h) id = h <= SAND_LEVEL ? BLOCK.SAND : BLOCK.GRASS;
          else if (y >= h - 3) id = BLOCK.DIRT;
          else id = BLOCK.STONE;
          this.setBlock(x, y, z, id);
        }
      }
    }
    this.generateTrees();
  }

  generateTrees() {
    for (let x = 2; x < WORLD_SIZE - 2; x++) {
      for (let z = 2; z < WORLD_SIZE - 2; z++) {
        const h = this.heightAt(x, z);
        if (h <= SAND_LEVEL) continue;
        const r = this.noise.noise2D(x * 0.9 + 0.5, z * 0.9 + 0.5);
        if (r > 0.965) this.placeTree(x, h + 1, z);
      }
    }
  }

  placeTree(x, y, z) {
    const trunkHeight = 4;
    for (let i = 0; i < trunkHeight; i++) {
      this.setBlock(x, y + i, z, BLOCK.WOOD);
    }
    for (let dx = -2; dx <= 2; dx++) {
      for (let dz = -2; dz <= 2; dz++) {
        for (let dy = 0; dy <= 2; dy++) {
          if (Math.abs(dx) + Math.abs(dz) + dy > 4) continue;
          const lx = x + dx;
          const ly = y + trunkHeight - 1 + dy;
          const lz = z + dz;
          if (this.getBlock(lx, ly, lz) === BLOCK.AIR) {
            this.setBlock(lx, ly, lz, BLOCK.LEAVES);
          }
        }
      }
    }
  }

  chunkKey(cx, cz) {
    return `${cx},${cz}`;
  }

  buildAllChunks() {
    for (let cx = 0; cx < WORLD_SIZE_CHUNKS; cx++) {
      for (let cz = 0; cz < WORLD_SIZE_CHUNKS; cz++) {
        this.buildChunk(cx, cz);
      }
    }
  }

  buildChunk(cx, cz) {
    const key = this.chunkKey(cx, cz);
    const existing = this.chunkMeshes.get(key);
    if (existing) {
      this.scene.remove(existing);
      existing.geometry.dispose();
    }

    const positions = [];
    const normals = [];
    const colors = [];

    const startX = cx * CHUNK_SIZE;
    const startZ = cz * CHUNK_SIZE;

    for (let lx = 0; lx < CHUNK_SIZE; lx++) {
      for (let lz = 0; lz < CHUNK_SIZE; lz++) {
        const x = startX + lx;
        const z = startZ + lz;
        for (let y = 0; y < WORLD_HEIGHT; y++) {
          const id = this.getBlock(x, y, z);
          if (id === BLOCK.AIR) continue;

          const color = BLOCK_COLORS[id];

          for (let f = 0; f < FACES.length; f++) {
            const { normal, corners } = FACES[f];
            const nx = x + normal[0];
            const ny = y + normal[1];
            const nz = z + normal[2];
            if (isSolid(this.getBlock(nx, ny, nz))) continue;

            const shade = FACE_SHADE[f];
            const verts = [corners[0], corners[1], corners[2], corners[0], corners[2], corners[3]];
            for (const c of verts) {
              positions.push(x + c[0], y + c[1], z + c[2]);
              normals.push(normal[0], normal[1], normal[2]);
              colors.push(color[0] * shade, color[1] * shade, color[2] * shade);
            }
          }
        }
      }
    }

    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));

    const material = new THREE.MeshLambertMaterial({ vertexColors: true });
    const mesh = new THREE.Mesh(geometry, material);
    this.scene.add(mesh);
    this.chunkMeshes.set(key, mesh);
  }

  // Sets a block and rebuilds whichever chunks could be affected by the change.
  updateBlock(x, y, z, id) {
    this.setBlock(x, y, z, id);

    const affected = new Set();
    const addChunkFor = (bx, bz) => {
      const cx = Math.floor(bx / CHUNK_SIZE);
      const cz = Math.floor(bz / CHUNK_SIZE);
      if (cx >= 0 && cx < WORLD_SIZE_CHUNKS && cz >= 0 && cz < WORLD_SIZE_CHUNKS) {
        affected.add(this.chunkKey(cx, cz));
      }
    };

    addChunkFor(x, z);
    addChunkFor(x - 1, z);
    addChunkFor(x + 1, z);
    addChunkFor(x, z - 1);
    addChunkFor(x, z + 1);

    for (const key of affected) {
      const [cx, cz] = key.split(',').map(Number);
      this.buildChunk(cx, cz);
    }
  }
}
