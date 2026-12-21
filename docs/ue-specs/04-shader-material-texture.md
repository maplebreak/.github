# UE-RENDER: Shader, Material & Texture Engineering Specification

- **Spec ID**: `UE-RENDER`
- **Parent Index**: [INDEX.md](INDEX.md)
- **Scope**: `[ACT]` + `[RPG]` Rendering baseline, PSO precaching, Master Material hierarchy, shader permutation & instruction budgets, HLSL governance, VFX/overlay shaders, and end-to-end texture compression/packing/streaming governance.

---

## 1. Rendering Pipeline Baseline & PSO Governance

1. **Genre Rendering Targets**:
   - **`[ACT]` (60fps+ Readability First)**: Disable motion blur (`r.DefaultFeature.MotionBlur=False`); prefer crisp AA without temporal smearing on high-frequency additive combat sparks (`FXAA` or tuned `TSR` with explicit responsive-AA masking); favor deterministic SSR/reflection captures over costly multi-bounce reflections when running dual-client local/split or high-action arenas; enforce unambiguous character-vs-background silhouette contrast.
   - **`[RPG]` (Scalable Vista + Performance)**: Establish explicit scalability tiers (`Low / Medium / High / Epic`) for Lumen GI/Reflections, Virtual Shadow Maps (`VSM`), Nanite, and Volumetric Fog; profile GPU frame budget (`<= 16.6ms` at target resolution for 60fps, `<= 33.3ms` for 30fps consoles).
2. **PSO Precaching (Zero Gameplay Hitching)**:
   - Production builds MUST enable `r.PSOPrecaching=1`, `r.ShaderPipelineCache.Enabled=1`, and D3D12 PSO disk caches (`r.D3D12.PSO.DiskCache=1`, `r.D3D12.PSO.DriverOptimizedDiskCache=1`).
   - Combat VFX, status overlays, and common equipment materials MUST be precached during match/level preload — never compiled synchronously on first hit frame.
3. **Dedicated Server Zero-Render Isolation**:
   - `NM_DedicatedServer` MUST NOT instantiate `UMaterialInstanceDynamic` (`MID`), bind material parameter updates, or hard-reference client-only VFX/cosmetic materials.

---

## 2. Material Architecture Pyramid (`M_` → `MF_` → `MI_` → `MPC_`)

```mermaid
flowchart TD
    MPC["MPC_* (Global World / Time / Lighting / Team Params)"] --> M
    MF["MF_* (Reusable Pure Math / Shading / Rim / Outline Functions)"] --> M
    M["M_* (Small Canonical Set of Master Materials: <= 12-18 per Project)"] --> MI["MI_* (Data-Only Artist Instances: 95%+ of All Surface Assets)"]
    MI --> CPD["CustomPrimitiveData / PerInstanceCustomData (Zero-Draw-Call-Split Variation)"]
```

### 2.1 Strict Hierarchy & Consolidation Rules
1. **Master Material Cap**: A project MUST maintain a small, tightly curated set of canonical Master Materials (`M_*`, target **<= 12–18** covering all surface/VFX/UI archetypes). Creating a bespoke `M_*` per map prop, per backdrop, per weapon, or per character skin is **prohibited** — use `MI_*` inheriting from the domain Master.
2. **Shared Math in `MF_*`**: Reusable shading blocks (stylized cel ramp, Fresnel rim, triplanar projection, UV flipbook/SubUV, dissolve edge, world-space wind, ACES-safe HDR tinting) MUST be factored into `UMaterialFunction` (`MF_*`) assets — zero copy-pasted node graphs across Masters.
3. **Global Parameters in `MPC_*`**: World-wide dynamic parameters (time-of-day tint, arena lighting bias, hitstop desaturation, fog/hazard alerts, player position for foliage bend) MUST use `UMaterialParameterCollection` (`MPC_*`) rather than iterating every actor's `MID`.
4. **Canonical Master Archetypes (`ACT` & `RPG`)**:

| Archetype | Master Example | Shading / Blend | Key Rules |
|---|---|---|---|
| **Character Surface** | `M_Char_Stylized_Master` / `M_Char_PBR_Master` | `Opaque` / `Masked` (`DefaultLit` or custom cel) | `bUsedWithSkeletalMesh=true`; single-pass skin/cloth/metal driven via Mask/ORM + `MI_` |
| **Character Face / Eye / Hair** | `M_Char_ModularFace`, `M_Char_Hair` | `Opaque` / `Masked` | Supports texture-atlas/UV-offset facial expressions without swapping full materials per frame |
| **Equipment / Weapon / Prop** | `M_Prop_Master`, `M_Prop_Masked` | `Opaque` / `Masked` | Shared across all weapons/accessories/world items via `MI_` |
| **Environment Architecture** | `M_Env_Opaque_Master`, `M_Env_Trim_Master`, `M_Env_Foliage` | `Opaque` / `Masked` | World-aligned / trim-sheet / vertex-blend driven; `bUsedWithInstancedStaticMeshes=true` for PCG `ISM`/`HISM` |
| **VFX & Ribbons** | `M_VFX_Additive_Master`, `M_VFX_Translucent_Master`, `M_VFX_Ribbon_Master` | `Additive` / `Translucent` (`Unlit`) | Parameterized SubUV, soft depth fade, Fresnel, erosion, ACES-safe HDR gain (`<= 1.35` multi-layer additive) |
| **Combat Status Overlay** | `M_Status_Overlay_Master` | `Opaque` (`TwoSided`) or `Translucent` | `bUsedWithSkeletalMesh=true`; low-poly/stylized meshes MUST prefer `Opaque`/`TwoSided` or depth-tested overlays where thin translucent shells suffer depth culling |
| **UI & 3D Preview** | `M_UI_Base`, `M_UI_PreviewViewport` | `UserInterface` domain | Strictly isolated in `UI/` and never referenced by gameplay domains |

---

## 3. Shader Permutation Control, `CPD` vs `MID`, & HLSL Governance

1. **Permutation Explosion Control**:
   - Every `StaticSwitchParameter` doubles compiled shader permutations ($2^N$). A single Master Material MUST NOT exceed **6–8 active static switches** (`<= 64–256` permutations).
   - Never expose artist-tweakable switches for trivial numeric flags (e.g., `bUseEmissive` when `EmissiveStrength = 0` suffices, or `bTintColor` when multiplying by white `(1,1,1)` is free).
   - Uncheck all unused `Material Usage` flags (`bUsedWithNiagaraSprites`, `bUsedWithLandscape`, `bUsedWithSplineMeshes`, etc.) — every enabled flag multiplies shader permutations.
2. **Zero-Allocation Instance Variation (`CPD` before `MID`)**:
   - Per-instance dynamic tint, hit-flash intensity, damage wear, dissolve progress, or team color on static/skeletal/instanced meshes MUST prefer **`CustomPrimitiveData` (`SetCustomPrimitiveDataFloat`)** or **`PerInstanceCustomData`** on `ISM`/`HISM` to preserve Mesh Draw Command batching and avoid `UMaterialInstanceDynamic` allocation churn.
   - When `MID` IS required (e.g., swapping runtime textures or pooled VFX bursts): pool the `MID` with its actor and MUST call **`DynMat->ClearParameterValues()`** on reuse to prevent stale parameter leakage across effects.
3. **HLSL & Custom Node Governance**:
   - Prefer native Material nodes and `MF_*` over `Custom` HLSL nodes (Custom nodes bypass Engine constant-folding and cross-platform translation checks).
   - Multi-line HLSL (`> 10` lines) MUST live in versioned `Shaders/Private/*.ush` files included via plugin/project shader directory mappings (`AddShaderSourceDirectoryMapping`) — never buried as unreadable one-line strings inside `.uasset` Custom nodes.
   - Avoid dynamic branching (`if`) on divergent per-pixel values inside fragment shaders unless skipping expensive multi-tap texture samples; document instruction budgets.
4. **Instruction, Sampler & Overdraw Budgets**:
   - **Base Pass Pixel Instructions**: Opaque Environment `<= 140`, Character `<= 180` (Stylized/NPR `<= 120`), Masked Foliage/Hair `<= 160`, Unlit VFX `<= 80`.
   - **Texture Samplers**: `<= 8` per Master Material (`Shared: Wrap` / `Shared: Clamp` sampler source mandatory to stay within D3D12/Vulkan sampler caps).
   - **Translucent / Additive Overdraw (`[ACT]` critical)**: Keep combat hit/aura VFX quad bounds tight around opaque alpha regions (use Mesh Cutout / tight particle meshes instead of full-screen 90%-transparent quads); cap stacked full-screen translucent layers `<= 3` and clamp multi-layer additive `hdr_gain <= 1.35`, `peak_opacity <= 1.10` to prevent ACES white-blowout and bloom clipping.
5. **Procedural Material vs. Baked Texture Boundary (AI/LLM Authoring Contract)**:
   - Restrict procedural UI/effect materials authored by automated tools or LLMs to deterministic, low-node primitives: (a) simple UV pan/flipbook/sheen sweeps, (b) radial/linear masks & progress clips, (c) tint/desaturation/hit-flash overlays, (d) stylized cel-ramp & depth/normal outlines, and (e) lightweight screen-space noise/grain.
   - **Out-of-Scope (Reject & Downgrade)**: Complex sculptural UI hardware shells, 3-state beveled buttons, tactile keycaps, speech bubbles, and character debuff portraits MUST NEVER be procedurally synthesized in Material Graphs or Python pixel-drawing scripts — downgrade to **baked art textures + UMG/C++ lightweight tweens** (for UI controls) or **real-time 3D skeletal/material preview viewports** (for character combat states).

---

## 4. Texture Management, Packing, Compression & Streaming Spec

### 4.1 Naming & Suffix Taxonomy
Format: `T_<Domain>_<AssetName>_<Suffix>` (PascalCase, ASCII only, zero spaces):

| Suffix | Channel Layout | Color Space (`sRGB`) | Compression Settings |
|---|---|---|---|
| `_D` / `_BC` | Base Color (`RGB`), optional Opacity Mask (`A`) | **`sRGB = True`** | `TC_Default` (`BC1`/`DXT1` no alpha; `BC3`/`DXT5` or `BC7` with alpha) |
| `_N` | Tangent-Space Normal (`XY`, `Z` reconstructed) | **`sRGB = False`** | `TC_Normalmap` (`BC5`) |
| `_ORM` / `_ARM` | Packed Linear Masks: `R = AO`, `G = Roughness`, `B = Metallic` | **`sRGB = False`** | `TC_Masks` (`BC1`/`BC7` linear) |
| `_E` | Emissive Color (`RGB`) | **`sRGB = True`** | `TC_Default` |
| `_M` / `_MSK` | Packed Grayscale Masks (up to 4 masks in `RGBA`) | **`sRGB = False`** | `TC_Masks` (or `TC_Grayscale` single-channel `BC4`) |
| `_UI` / `_Icon` | 2D HUD / Menu / 9-Slice / Badge | **`sRGB = True`** | `TC_UserInterface2D` (`BC7` or uncompressed RGBA only when gradient banding proven) |
| `_VFX` / `_SubUV` | Particle sprite / flipbook / noise / ramp | Match shader expectation (`False` for LUT/Noise/Data, `True` for Color) | `TC_Default` / `TC_Masks` / `TC_Grayscale` |

### 4.2 Hard Texture Invariants
1. **Mandatory Channel Packing**: Storing separate grayscale textures for `AO`, `Roughness`, and `Metallic` is **prohibited**; pack them into a single linear `_ORM` (`TC_Masks`) texture (cuts sampler count and VRAM by ~66%).
2. **Power-of-Two & MipGen**:
   - All 3D world/character/prop/VFX textures MUST be Power-of-Two (`128, 256, 512, 1024, 2048`) with Mipmaps enabled (`TMGS_FromTextureGroup`) so texture streaming and anisotropic filtering work cleanly.
   - UI textures MUST use `TextureGroup = TEXTUREGROUP_UI`, `MipGenSettings = TMGS_NoMipmaps`, `NeverStream = true`.
   - **Small Texture Streaming Rule**: All textures `<= 512×512` used in active combat/characters/VFX SHOULD set `NeverStream = true` (streaming overhead exceeds savings and risks visible 1-frame blurry pops during rapid ACT combos).
3. **Resolution Budgets (Max Texture Size)**:

| Asset Role | `[ACT]` Stylized / Arena Budget | `[RPG]` High-Detail Budget | Notes |
|---|---|---|---|
| **Hero Character Body / Face** | `512–1024` (Face `256–512`) | `2048` (Face `1024–2048`) | Enforce `MaxTextureSize` override, never ship un-clamped 4K source textures |
| **Weapon / Accessory / Pickup** | `256–512` | `1024` | Shared atlas or trim where possible |
| **Environment Modular / Trim** | `512–1024` | `2048` (`SVT` for 4K hero/landscape) | Maintain consistent texel density (e.g., `5.12–10.24 px/cm`) |
| **VFX Flipbooks & Noise** | `256–512` (atlas `<= 1024`) | `512–1024` | Trim empty alpha border |
| **UI Icons / Portraits / 9-Slice** | `64–256` (Full-screen BG `<= 1920×1080`) | `64–256` | Pack small icons into atlases or async-stream soft refs |

4. **Virtual Texturing (`SVT` / `RVT`) & Streaming Pool**:
   - `[RPG]` Large-world terrain blending (`RVT`) and 4K tiled hero/environment sheets (`SVT`) SHOULD enable Virtual Texturing explicitly per asset; never toggle `VirtualTextureStreaming` globally without auditing UI/VFX/Normal compatibility.
   - Monitor `stat streaming` in automated visual/perf runs: `Required Pool` MUST remain within target `r.Streaming.PoolSize` (zero sustained `TEXTURE STREAMING POOL OVER ...` budget warnings).
5. **UI Sprite Sourcing & Zero-Script-Drawing Invariant (Rule 0)**:
   - 100% of production UI art textures (buttons, panels, headers, keycaps, badges, rank icons, speaker vents, progress bars) MUST originate from real artist or curated generative orthographic sprite sheets archived under versioned raw-art directories.
   - Content pipeline scripts MUST ONLY perform **lossless cropping, chroma/backdrop keying, alpha defringing, 1× logical resampling (`LANCZOS`), and UE5 import** — procedurally painting UI art with `PIL.ImageDraw` / vector-canvas scripts is **prohibited** and MUST be blocked by an AST-level static pre-commit/CI gate.
   - Stretchable 9-slice UI textures MUST respect UE5 `ElementBatcher` 1× logical dimensions (see [03-ui-architecture.md](03-ui-architecture.md) §4.5) and hard-lock `LODGroup = TEXTUREGROUP_UI`, `CompressionSettings = TC_EditorIcon` (or `TC_UserInterface2D`), `MipGenSettings = TMGS_NoMipmaps`, `NeverStream = true`, `SRGB = true`.

---

## 5. Automated Shader & Texture Verification Gates

1. **Real-RHI Visual Audit Mandatory**: Any material, shader, or texture created or modified under headless `-NullRHI` automation MUST be compiled and visually verified under real D3D12/Vulkan (`-RenderOffScreen` or Editor PIE) to catch black/default-grid fallback shaders, uninspected Alpha/SubUV quadrant layouts, and sRGB/Linear mismatches.
2. **Pre-Submit Asset Validator & Static Pipeline Gates (`UEditorValidatorBase` + CI)**:
   - Reject non-Power-of-Two 3D textures;
   - Reject `_N` without `TC_Normalmap` / `sRGB=False`;
   - Reject `_ORM` / `_M` with `sRGB=True`;
   - Reject SkeletalMesh materials missing `bUsedWithSkeletalMesh=true`;
   - Reject new `M_*` Master Materials created outside approved shared `Materials/Master/` directories without architecture review;
   - Reject any non-legacy content pipeline script importing/invoking `PIL.ImageDraw` to synthesize UI art (`SR-14` AST gate) and reject out-of-spec 1× UI 9-slice texture dimensions (e.g., oversized pill progress bar textures causing pinched tips or undersized shells causing corner collapse).
