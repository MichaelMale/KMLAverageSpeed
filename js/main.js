import * as THREE from 'three';
import { PointerLockControls } from './vendor/PointerLockControls.js';
import { World, WORLD_SIZE, WORLD_HEIGHT } from './world.js';
import { Player, EYE_HEIGHT } from './player.js';
import { raycastVoxels } from './raycast.js';
import { BLOCK, BLOCK_COLORS, BLOCK_NAMES, HOTBAR_BLOCKS } from './blocks.js';

const REACH = 6; // max block interaction distance

// --- Scene setup ---------------------------------------------------------

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x9fd4f5);
scene.fog = new THREE.Fog(0x9fd4f5, 48, 110);

const camera = new THREE.PerspectiveCamera(
  75,
  window.innerWidth / window.innerHeight,
  0.1,
  1000,
);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
document.body.appendChild(renderer.domElement);

scene.add(new THREE.AmbientLight(0xffffff, 0.65));
const sun = new THREE.DirectionalLight(0xffffff, 0.75);
sun.position.set(80, 140, 60);
scene.add(sun);

// --- World & player --------------------------------------------------------

const world = new World(scene);

const spawn = new THREE.Vector3(
  Math.floor(WORLD_SIZE / 2) + 0.5,
  WORLD_HEIGHT,
  Math.floor(WORLD_SIZE / 2) + 0.5,
);
for (let y = WORLD_HEIGHT - 1; y >= 0; y--) {
  if (world.getBlock(Math.floor(spawn.x), y, Math.floor(spawn.z)) !== BLOCK.AIR) {
    spawn.y = y + 1;
    break;
  }
}

const player = new Player(world, spawn);

const controls = new PointerLockControls(camera, renderer.domElement);
scene.add(controls.getObject());
controls.getObject().position.set(player.position.x, player.position.y + EYE_HEIGHT, player.position.z);

// --- Target block highlight -------------------------------------------------

const highlightEdges = new THREE.EdgesGeometry(new THREE.BoxGeometry(1.001, 1.001, 1.001));
const highlight = new THREE.LineSegments(
  highlightEdges,
  new THREE.LineBasicMaterial({ color: 0x000000 }),
);
highlight.visible = false;
scene.add(highlight);

// --- UI ----------------------------------------------------------------

const overlay = document.getElementById('overlay');
const hotbar = document.getElementById('hotbar');

let selectedBlockIndex = 0;

function rgbToCss([r, g, b]) {
  return `rgb(${Math.round(r * 255)}, ${Math.round(g * 255)}, ${Math.round(b * 255)})`;
}

function renderHotbar() {
  hotbar.innerHTML = '';
  HOTBAR_BLOCKS.forEach((blockId, i) => {
    const slot = document.createElement('div');
    slot.className = 'hotbar-slot' + (i === selectedBlockIndex ? ' selected' : '');

    const swatch = document.createElement('div');
    swatch.className = 'hotbar-swatch';
    swatch.style.backgroundColor = rgbToCss(BLOCK_COLORS[blockId]);
    slot.appendChild(swatch);

    const label = document.createElement('span');
    label.className = 'hotbar-label';
    label.textContent = `${i + 1} ${BLOCK_NAMES[blockId]}`;
    slot.appendChild(label);

    hotbar.appendChild(slot);
  });
}
renderHotbar();

overlay.addEventListener('click', () => controls.lock());
controls.addEventListener('lock', () => overlay.classList.add('hidden'));
controls.addEventListener('unlock', () => overlay.classList.remove('hidden'));

// --- Input ----------------------------------------------------------------

const KEY_TO_INPUT = {
  KeyW: 'forward',
  ArrowUp: 'forward',
  KeyS: 'backward',
  ArrowDown: 'backward',
  KeyA: 'left',
  ArrowLeft: 'left',
  KeyD: 'right',
  ArrowRight: 'right',
  Space: 'jump',
};

document.addEventListener('keydown', (e) => {
  const action = KEY_TO_INPUT[e.code];
  if (action) player.input[action] = true;

  const digitMatch = e.code.match(/^Digit([1-6])$/);
  if (digitMatch) {
    selectedBlockIndex = Number(digitMatch[1]) - 1;
    renderHotbar();
  }
});

document.addEventListener('keyup', (e) => {
  const action = KEY_TO_INPUT[e.code];
  if (action) player.input[action] = false;
});

renderer.domElement.addEventListener('contextmenu', (e) => e.preventDefault());

function blockIntersectsPlayer(x, y, z) {
  const p = player.position;
  const minX = p.x - 0.3;
  const maxX = p.x + 0.3;
  const minY = p.y;
  const maxY = p.y + 1.8;
  const minZ = p.z - 0.3;
  const maxZ = p.z + 0.3;
  return x < maxX && x + 1 > minX && y < maxY && y + 1 > minY && z < maxZ && z + 1 > minZ;
}

let currentTarget = null;

renderer.domElement.addEventListener('mousedown', (e) => {
  if (!controls.isLocked || !currentTarget) return;

  if (e.button === 0) {
    // Break the targeted block.
    const [x, y, z] = currentTarget.position;
    world.updateBlock(x, y, z, BLOCK.AIR);
  } else if (e.button === 2) {
    // Place the selected block against the targeted face.
    const [x, y, z] = currentTarget.placePosition;
    if (world.getBlock(x, y, z) === BLOCK.AIR && !blockIntersectsPlayer(x, y, z)) {
      world.updateBlock(x, y, z, HOTBAR_BLOCKS[selectedBlockIndex]);
    }
  }
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// --- Main loop --------------------------------------------------------

const clock = new THREE.Clock();
const direction = new THREE.Vector3();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.1);

  if (controls.isLocked) {
    player.update(dt, camera);

    const eye = controls.getObject().position;
    eye.set(player.position.x, player.position.y + EYE_HEIGHT, player.position.z);

    camera.getWorldDirection(direction);
    currentTarget = raycastVoxels(world, eye, direction, REACH);

    if (currentTarget) {
      const [bx, by, bz] = currentTarget.position;
      highlight.position.set(bx + 0.5, by + 0.5, bz + 0.5);
      highlight.visible = true;
    } else {
      highlight.visible = false;
    }
  }

  renderer.render(scene, camera);
}

animate();
