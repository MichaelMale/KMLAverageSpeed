import * as THREE from 'three';
import { BLOCK } from './blocks.js';

const GRAVITY = -28;
const JUMP_SPEED = 9;
const MOVE_SPEED = 5.2;
const PLAYER_WIDTH = 0.6;
const PLAYER_HEIGHT = 1.8;
const MAX_FALL_SPEED = -40;
const MAX_STEP = 0.05; // collision-resolution substep size

export const EYE_HEIGHT = 1.62;

export class Player {
  constructor(world, spawnPosition) {
    this.world = world;
    this.position = spawnPosition.clone(); // feet position
    this.velocity = new THREE.Vector3();
    this.onGround = false;
    this.input = { forward: false, backward: false, left: false, right: false, jump: false };
  }

  // Does the player's axis-aligned bounding box at `pos` (feet position)
  // overlap any solid block?
  collides(pos) {
    const minX = pos.x - PLAYER_WIDTH / 2;
    const maxX = pos.x + PLAYER_WIDTH / 2;
    const minY = pos.y;
    const maxY = pos.y + PLAYER_HEIGHT;
    const minZ = pos.z - PLAYER_WIDTH / 2;
    const maxZ = pos.z + PLAYER_WIDTH / 2;

    const x0 = Math.floor(minX);
    const x1 = Math.floor(maxX - 1e-6);
    const y0 = Math.floor(minY);
    const y1 = Math.floor(maxY - 1e-6);
    const z0 = Math.floor(minZ);
    const z1 = Math.floor(maxZ - 1e-6);

    for (let x = x0; x <= x1; x++) {
      for (let y = y0; y <= y1; y++) {
        for (let z = z0; z <= z1; z++) {
          if (this.world.getBlock(x, y, z) !== BLOCK.AIR) return true;
        }
      }
    }
    return false;
  }

  update(dt, camera) {
    const forward = new THREE.Vector3();
    camera.getWorldDirection(forward);
    forward.y = 0;
    forward.normalize();
    const right = new THREE.Vector3(-forward.z, 0, forward.x);

    let moveX = 0;
    let moveZ = 0;
    if (this.input.forward) {
      moveX += forward.x;
      moveZ += forward.z;
    }
    if (this.input.backward) {
      moveX -= forward.x;
      moveZ -= forward.z;
    }
    if (this.input.right) {
      moveX += right.x;
      moveZ += right.z;
    }
    if (this.input.left) {
      moveX -= right.x;
      moveZ -= right.z;
    }

    const len = Math.hypot(moveX, moveZ);
    if (len > 0) {
      moveX = (moveX / len) * MOVE_SPEED;
      moveZ = (moveZ / len) * MOVE_SPEED;
    }

    this.velocity.x = moveX;
    this.velocity.z = moveZ;

    this.velocity.y = Math.max(this.velocity.y + GRAVITY * dt, MAX_FALL_SPEED);

    if (this.input.jump && this.onGround) {
      this.velocity.y = JUMP_SPEED;
      this.onGround = false;
    }

    this.moveAxis('x', this.velocity.x * dt);
    this.moveAxis('z', this.velocity.z * dt);
    this.onGround = false;
    this.moveAxis('y', this.velocity.y * dt);
  }

  // Moves along one axis in small substeps, stopping at the first collision
  // so the player comes to rest flush against blocks instead of floating.
  moveAxis(axis, delta) {
    if (delta === 0) return;

    let remaining = delta;
    while (remaining !== 0) {
      const step = Math.sign(remaining) * Math.min(Math.abs(remaining), MAX_STEP);
      this.position[axis] += step;

      if (this.collides(this.position)) {
        this.position[axis] -= step;
        if (axis === 'y') {
          if (remaining < 0) this.onGround = true;
          this.velocity.y = 0;
        } else {
          this.velocity[axis] = 0;
        }
        return;
      }

      remaining -= step;
    }
  }
}
