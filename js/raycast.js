import { BLOCK } from './blocks.js';

// Voxel ray traversal (Amanatides & Woo DDA). Returns the first solid block
// hit within maxDistance, the face normal that was struck, and the position
// where a new block would be placed against that face.
export function raycastVoxels(world, origin, direction, maxDistance) {
  let x = Math.floor(origin.x);
  let y = Math.floor(origin.y);
  let z = Math.floor(origin.z);

  const stepX = Math.sign(direction.x);
  const stepY = Math.sign(direction.y);
  const stepZ = Math.sign(direction.z);

  const tDeltaX = stepX !== 0 ? Math.abs(1 / direction.x) : Infinity;
  const tDeltaY = stepY !== 0 ? Math.abs(1 / direction.y) : Infinity;
  const tDeltaZ = stepZ !== 0 ? Math.abs(1 / direction.z) : Infinity;

  let tMaxX = stepX !== 0
    ? (stepX > 0 ? (x + 1 - origin.x) : (origin.x - x)) * tDeltaX
    : Infinity;
  let tMaxY = stepY !== 0
    ? (stepY > 0 ? (y + 1 - origin.y) : (origin.y - y)) * tDeltaY
    : Infinity;
  let tMaxZ = stepZ !== 0
    ? (stepZ > 0 ? (z + 1 - origin.z) : (origin.z - z)) * tDeltaZ
    : Infinity;

  let normal = [0, 0, 0];
  let t = 0;

  while (t <= maxDistance) {
    if (world.getBlock(x, y, z) !== BLOCK.AIR) {
      return {
        position: [x, y, z],
        normal: normal.slice(),
        placePosition: [x - normal[0], y - normal[1], z - normal[2]],
      };
    }

    if (tMaxX < tMaxY && tMaxX < tMaxZ) {
      t = tMaxX;
      tMaxX += tDeltaX;
      x += stepX;
      normal = [-stepX, 0, 0];
    } else if (tMaxY < tMaxZ) {
      t = tMaxY;
      tMaxY += tDeltaY;
      y += stepY;
      normal = [0, -stepY, 0];
    } else {
      t = tMaxZ;
      tMaxZ += tDeltaZ;
      z += stepZ;
      normal = [0, 0, -stepZ];
    }
  }

  return null;
}
