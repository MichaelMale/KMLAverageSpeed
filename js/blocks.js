// Block type definitions for the voxel world.

export const BLOCK = {
  AIR: 0,
  GRASS: 1,
  DIRT: 2,
  STONE: 3,
  SAND: 4,
  WOOD: 5,
  LEAVES: 6,
};

// Base RGB color (0-1 range) for each block type.
export const BLOCK_COLORS = {
  [BLOCK.GRASS]: [0.36, 0.68, 0.27],
  [BLOCK.DIRT]: [0.55, 0.38, 0.23],
  [BLOCK.STONE]: [0.55, 0.55, 0.55],
  [BLOCK.SAND]: [0.86, 0.8, 0.58],
  [BLOCK.WOOD]: [0.45, 0.32, 0.17],
  [BLOCK.LEAVES]: [0.3, 0.55, 0.2],
};

// Human-readable names, used for the hotbar.
export const BLOCK_NAMES = {
  [BLOCK.GRASS]: 'Grass',
  [BLOCK.DIRT]: 'Dirt',
  [BLOCK.STONE]: 'Stone',
  [BLOCK.SAND]: 'Sand',
  [BLOCK.WOOD]: 'Wood',
  [BLOCK.LEAVES]: 'Leaves',
};

// Per-face shading multiplier, indexed to match world.js FACES order:
// [+x, -x, +y (top), -y (bottom), +z, -z]
export const FACE_SHADE = [0.8, 0.8, 1.0, 0.55, 0.7, 0.7];

// Block types selectable in the hotbar, in display order.
export const HOTBAR_BLOCKS = [
  BLOCK.GRASS,
  BLOCK.DIRT,
  BLOCK.STONE,
  BLOCK.SAND,
  BLOCK.WOOD,
  BLOCK.LEAVES,
];

export function isSolid(id) {
  return id !== BLOCK.AIR;
}
