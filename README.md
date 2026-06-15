# Voxel Craft

A small Minecraft-inspired voxel world that runs entirely in the browser, built with [Three.js](https://threejs.org/).

## Features

- Procedurally generated terrain using seeded 2D simplex noise (rolling hills, beaches, and scattered trees)
- First-person movement with gravity, jumping, and collision against the voxel grid
- Block breaking and placing via raycasting, with a highlighted target block
- A hotbar with six block types (grass, dirt, stone, sand, wood, leaves) selectable with the number keys

## Running it

This is a static site with no build step, but it must be served over HTTP (not opened directly as a `file://` URL) so the ES module imports work. From the project root:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000> in your browser.

## Controls

| Input | Action |
|-------|--------|
| Click the screen | Lock the mouse and start playing |
| `W` `A` `S` `D` / arrow keys | Move |
| Mouse | Look around |
| `Space` | Jump |
| Left click | Break the targeted block |
| Right click | Place the selected block |
| `1`–`6` | Select a block type from the hotbar |
| `Esc` | Release the mouse |

## Project structure

```
index.html       Page shell, UI overlay, and Three.js import map
style.css        UI styling (crosshair, hotbar, instructions overlay)
js/main.js       Scene setup, input handling, and the render loop
js/world.js      Chunked voxel world, terrain generation, and mesh building
js/player.js     Player movement, gravity, and collision
js/raycast.js    Voxel ray traversal for block targeting
js/noise.js      Seeded 2D simplex noise
js/blocks.js     Block type definitions, colors, and face shading
```

## Legacy project

This repository previously contained a KML average-speed calculator. That tool has moved to [`kml-speed-calculator/`](kml-speed-calculator/) and is unchanged.
