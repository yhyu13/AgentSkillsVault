---
name: hub-game-cg
description: Game CG, Blender, 3D modeling, game 3D environment, sculpting, rigging, UV, texture, hard-surface, lighting, rendering, VFX, animation, audio, procedural scenes. Use for game art/CG assets. Not for H5 gameplay (hub-game-h5) or GDD/design docs (hub-game-design).
version: 1.0.0
---

# Game CG, Blender, 3D art, and audio

## Use when
The task is game art, 3D/CG production, animation, VFX, lighting, or audio asset creation.

## Do not use for
Gameplay code, GDD/production planning, or marketing video editing.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 32

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>ai-3d-character-pipeline</code> | <code>SKILL/game-dev/tier2/ai-3d-character-pipeline/SKILL.md</code> | 用 AI 生产 3D 角色并接入动作的完整链路：T-pose 四视图 → Tripo Smart Mesh P2.0 （四边面拓扑、最高精度）→ 白模/贴图检查 → Blender Auto-Rig |
| <code>ai-3d-scene-pipeline</code> | <code>SKILL/game-dev/tier2/ai-3d-scene-pipeline/SKILL.md</code> | 用 AI 生产 3D 场景/关卡的完整链路：概念多视角参考图 → 资产拆解分流（Tripo 生成 vs Blender 代码搭建）→ Tripo 出高精度道具 → Opus 级模型驱动 Blender |
| <code>animation</code> | <code>SKILL/game-dev/tier2/animation/SKILL.md</code> | Game-ready animation in Blender including walk/run/idle cycles, combat, mechanical animation, camera |
| <code>blender-director</code> | <code>SKILL/game-dev/tier1/blender-director/SKILL.md</code> | Use when starting any Blender asset task, planning a production pipeline, coordinating multiple disc |
| <code>blender-game-assets-v2</code> | <code>SKILL/game-dev/tier2/blender-game-assets-v2/SKILL.md</code> | 在 Blender 里制作、检查、修改游戏美术资产或搭建场景时使用。触发场景：资产进引擎前的多视角一致性/穿插/材质/规格检查；根据参考图从零建模或摆放组合现有资产搭场景；Geometry Nodes |
| <code>blender-modeler</code> | <code>SKILL/game-dev/tier2/blender-modeler/SKILL.md</code> | Core Blender modeling specialist for Edit Mode, modifiers, collections, precision modeling, and scen |
| <code>collision-proxy</code> | <code>SKILL/game-dev/tier2/collision-proxy/SKILL.md</code> | Collision proxy authoring for games including UCX/UHX naming, convex hulls, capsules, and simple col |
| <code>compositing</code> | <code>SKILL/game-dev/tier2/compositing/SKILL.md</code> | Blender compositor workflows for beauty stacks, render passes, color grade, glare, and delivery outp |
| <code>environment-artist</code> | <code>SKILL/game-dev/tier2/environment-artist/SKILL.md</code> | AAA environment art for modular kits, buildings, terrain, vegetation, architecture, and scene compos |
| <code>game-art-director</code> | <code>SKILL/game-dev/tier3/game-art-director/SKILL.md</code> | 用于游戏美术方向与视觉表现任务：提炼视觉锚点、编写九节美术圣经、规划角色环境UI与动画、制定资产命名和格式尺寸预算、抽取实体并编制资产规格与AI提示词、对齐技术美术与渲染管线、审计孤立资产和缺失引用、 |
| <code>game-asset-art-direction</code> | <code>SKILL/game-dev/tier3/game-asset-art-direction/SKILL.md</code> | Direct AI asset generation for 2D games — per-archetype view/framing rules, animation and audio prom |
| <code>game-audio-director</code> | <code>SKILL/game-dev/tier2/game-audio-director/SKILL.md</code> | 游戏音频与声效设计技能。用于建立音乐基调、情感曲线和声音调色板，设计菜单、探索、战斗与高潮的听觉层级，编写交互音效事件清单、混音总线说明、中间件与实例池化策略、内存及同发语音预算、VO录制与本地化方向 |
| <code>geometry-nodes</code> | <code>SKILL/game-dev/tier2/geometry-nodes/SKILL.md</code> | Blender Geometry Nodes for procedural modeling, scatter systems, vegetation, buildings, pipes, cable |
| <code>hair-groom</code> | <code>SKILL/game-dev/tier2/hair-groom/SKILL.md</code> | Hair and fur grooming in Blender using curves, particle hair, geometry nodes, and game hair-card wor |
| <code>hard-surface</code> | <code>SKILL/game-dev/tier2/hard-surface/SKILL.md</code> | AAA hard surface modeling for sci-fi, industrial, military, vehicles, weapons, robotics, and mechani |
| <code>horror-style</code> | <code>SKILL/game-dev/tier2/horror-style/SKILL.md</code> | Psychological horror art direction for Blender assets inspired by Silent Hill, Resident Evil, Chilla |
| <code>lighting</code> | <code>SKILL/game-dev/tier2/lighting/SKILL.md</code> | Cinematic and game lighting in Blender including three-point lighting, HDRI, horror lighting, volume |
| <code>lod-pipeline</code> | <code>SKILL/game-dev/tier2/lod-pipeline/SKILL.md</code> | Dedicated LOD generation, naming, screen-size targets, and validation for game meshes in Blender via |
| <code>physics-sim</code> | <code>SKILL/game-dev/tier2/physics-sim/SKILL.md</code> | Rigid body, soft body, and destruction setups in Blender including constraints, cell fracture debris |
| <code>procedural-3d-scenes</code> | <code>SKILL/game-dev/tier2/procedural-3d-scenes/SKILL.md</code> | Orchestrate browser-based procedural 3D scenes with a clay-first delivery path and a separate fully |
| <code>prop-artist</code> | <code>SKILL/game-dev/tier2/prop-artist/SKILL.md</code> | Everyday and hero prop modeling for furniture, tools, household objects, kitbash parts, and readable |
| <code>reference-to-playable-3d</code> | <code>SKILL/game-dev/tier0/reference-to-playable-3d/SKILL.md</code> | Turn visual references into a playable 3D prototype with Blender and Unreal Engine. |
| <code>rendering</code> | <code>SKILL/game-dev/tier2/rendering/SKILL.md</code> | Blender rendering with Cycles and Eevee including sampling, denoising, camera setup, render passes, |
| <code>retopology</code> | <code>SKILL/game-dev/tier2/retopology/SKILL.md</code> | Production retopology for animation-ready, low-poly, quad-dominant meshes with proper edge loops and |
| <code>rigging</code> | <code>SKILL/game-dev/tier2/rigging/SKILL.md</code> | Production rigging in Blender with armatures, IK/FK, constraints, weight painting, mechanical rigs, |
| <code>scene-assembly</code> | <code>SKILL/game-dev/tier2/scene-assembly/SKILL.md</code> | Large scene layout in Blender with collections, linking, overrides, streaming-friendly organization, |
| <code>sculpting</code> | <code>SKILL/game-dev/tier2/sculpting/SKILL.md</code> | Blender sculpting for organic and hard surface detail using Dyntopo, multiresolution, brushes, alpha |
| <code>texture-workflow</code> | <code>SKILL/game-dev/tier2/texture-workflow/SKILL.md</code> | Production texture workflow for atlases, baking AO/curvature/normal/roughness maps, decals, and text |
| <code>three-clay-scenes</code> | <code>SKILL/game-dev/tier2/three-clay-scenes/SKILL.md</code> | Build or refactor fast Three.js white-model, clay, untextured monochrome 3D scenes with procedural g |
| <code>three-procedural-scenes</code> | <code>SKILL/game-dev/tier2/three-procedural-scenes/SKILL.md</code> | Build or upgrade Three.js scenes whose geometry, lighting environment, materials, and textures are a |
| <code>uv-workflow</code> | <code>SKILL/game-dev/tier2/uv-workflow/SKILL.md</code> | Production UV unwrapping for seam placement, UV packing, texel density, UDIM, lightmap UVs, and modu |
| <code>vfx-fx</code> | <code>SKILL/game-dev/tier2/vfx-fx/SKILL.md</code> | Cinematic and game VFX in Blender including smoke, fire, particles, trails, and Geometry Nodes FX se |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
