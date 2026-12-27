---
name: hub-video-3d
description: 3D video scenes, underwater/sky/terrain worlds, volumetric lighting, materials, water, sky, textures, camera tours, Three.js/Blender looks. Use for a 3D visual built for video. Not for game 3D assets (hub-game-cg) or 2D motion graphics (hub-video-code).
version: 1.0.0
---

# 3D video scenes and asset looks

## Use when
The deliverable is a procedural 3D flythrough, Three.js forest/terrain tour, scene, material look, or animation for video.

## Do not use for
Game systems, gameplay logic, or 2D code-to-video edits.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 16

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>3d-cloth-material</code> | <code>SKILL/video/tier3/3d-cloth-material/SKILL.md</code> | Build convincing woven cloth in Three.js, with a thread-level weave normal map, sheen and anisotropi |
| <code>3d-falling-leaves</code> | <code>SKILL/video/tier3/3d-falling-leaves/SKILL.md</code> | Build recognizable falling leaves in world space using instanced geometry, independent tumble, coupl |
| <code>3d-four-seasons</code> | <code>SKILL/video/tier2/3d-four-seasons/SKILL.md</code> | Add coordinated spring, summer, fall, and winter states to a 3D scene, blending foliage, sunlight, s |
| <code>3d-high-poly-models</code> | <code>SKILL/video/tier2/3d-high-poly-models/SKILL.md</code> | Create or integrate highly detailed 3D models with smooth silhouettes, shaped surfaces, believable b |
| <code>3d-high-resolution-textures</code> | <code>SKILL/video/tier3/3d-high-resolution-textures/SKILL.md</code> | Build sharp, physically coherent high-resolution materials for 3D rendering with appropriate PBR map |
| <code>3d-metal-material</code> | <code>SKILL/video/tier2/3d-metal-material/SKILL.md</code> | Build hyperrealistic PBR metal in Three.js: steel, brass, gold, copper and iron as true conductors ( |
| <code>3d-orbit-inspect-demo</code> | <code>SKILL/video/tier2/3d-orbit-inspect-demo/SKILL.md</code> | Make a 3D object lean around on hover and open a full inspect view on click. |
| <code>3d-paper-material</code> | <code>SKILL/video/tier3/3d-paper-material/SKILL.md</code> | Build a paper sheet in Three.js that reads as paper up close — washi, cotton rag or kraft with baked |
| <code>3d-retina-resolution</code> | <code>SKILL/video/tier3/3d-retina-resolution/SKILL.md</code> | Render a 3D canvas sharply on Retina and HiDPI displays, including explicit 200 percent resolution, |
| <code>3d-sky-background</code> | <code>SKILL/video/tier3/3d-sky-background/SKILL.md</code> | Create a camera-correct sky background for a 3D scene with a procedural atmosphere or panorama, hori |
| <code>3d-sky-rays</code> | <code>SKILL/video/tier3/3d-sky-rays/SKILL.md</code> | Add sun shafts and crepuscular rays to a Three.js or equivalent 3D scene, using scene occlusion, a p |
| <code>3d-ultra-realistic-water</code> | <code>SKILL/video/tier1/3d-ultra-realistic-water/SKILL.md</code> | Build an ultra-realistic open ocean in Three.js with a deep-water Gerstner spectrum shaded per pixel |
| <code>3d-underwater-god-rays</code> | <code>SKILL/video/tier2/3d-underwater-god-rays/SKILL.md</code> | Add volumetric underwater god rays to a Three.js scene, marching one drifting swell field along ever |
| <code>3d-virtual-tour</code> | <code>SKILL/video/tier3/3d-virtual-tour/SKILL.md</code> | Build guided and interactive virtual tours through a 3D environment with authored camera paths, room |
| <code>3d-wood-lighting-scorecard</code> | <code>SKILL/video/tier1/3d-wood-lighting-scorecard/SKILL.md</code> | Light carved wood in a dark room in three.js, with procedural grain and pores, one warm key through |
| <code>3d-wood-material</code> | <code>SKILL/video/tier3/3d-wood-material/SKILL.md</code> | Build convincing timber for Three.js as one procedural MeshPhysicalMaterial with growth rings, cathe |

### Related leaves (owned by another hub; open only when the task needs them)

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>three-clay-scenes</code> | <code>SKILL/game-dev/tier2/three-clay-scenes/SKILL.md</code> | Build or refactor fast Three.js white-model, clay, untextured monochrome 3D scenes with procedural g |
| <code>three-procedural-scenes</code> | <code>SKILL/game-dev/tier2/three-procedural-scenes/SKILL.md</code> | Build or upgrade Three.js scenes whose geometry, lighting environment, materials, and textures are a |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
