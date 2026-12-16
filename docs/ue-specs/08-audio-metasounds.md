# UE-AUDIO: Audio & MetaSounds Engineering Specification

- **Spec ID**: `UE-AUDIO`
- **Parent Index**: [INDEX.md](INDEX.md) | **Requires**: [01-core-architecture.md](01-core-architecture.md)
- **Scope**: `[ACT]` + `[RPG]` Audio engineering in UE 5.7: source asset mastering & loudness, streaming & compression, MetaSounds modular graph pyramid (`MSP_` / `MSS_` / Presets), concurrency & spatialization budgets, `Submix` / `AudioModulation` / `Quartz` interactive music, loop lifecycle safety, and Dedicated Server zero-audio isolation.
- **Orthogonal Boundary (Zero Duplication)**: Gameplay cue routing policy (local vs replicated `GameplayCue`) lives in [02-combat-gameplay.md](02-combat-gameplay.md); `SyncMarkers` footstep authoring lives in [07-animation-rigging.md](07-animation-rigging.md). `UE-AUDIO` governs **signal mastering, MetaSound graph architecture, voice concurrency, spatial attenuation, mixing, and audio memory/CPU budgets**.

---

## 1. Source Mastering, Channel Format & Memory Budgets (`SoundWave`)

1. **Authoring & Import Baseline**:
   - Source files MUST be lossless **16-bit Signed Little-Endian PCM WAV** (`48 kHz` for SFX & BGM; `24–48 kHz` for VO), trimmed of dead leading/trailing silence (zero latency offset on `[ACT]` hit impacts).
   - **3D Spatialization Mono Rule**: Every 3D spatialized sound effect (footsteps, swings, hits, explosions, projectiles, world mechanisms) MUST be authored and imported as **Mono (1 channel)**. Stereo files bypass/break UE 3D pan & attenuation curves and double memory cost. Reserve Stereo (2 channels) strictly for 2D UI, 2D stingers, BGM, and stereo ambient beds.
2. **Loudness Calibration (Consistent Mix Headroom)**:
   - Normalize source banks to consistent integrated loudness targets prior to import (eliminating wild volume hacks across 500+ assets):
     - Combat & Weapon SFX: `-14` to `-18 LUFS` (true peak `<= -1.0 dBTP`);
     - Dialogue / Announcer VO: `-16` to `-18 LUFS`;
     - UI Feedback: `-18` to `-22 LUFS`;
     - Background Music (BGM) & Ambient Beds: `-20` to `-24 LUFS`.
3. **Loading Behavior & Compression**:
   - **Latency-Critical Combat & UI SFX** (`< 3s` hit impacts, whooshes, parries, UI clicks): set `LoadingBehavior = RetainOnLoad` (resident in memory for 0ms trigger latency — never stream-stutter on a 1-frame parry).
   - **Long BGM, Ambience & Narrative VO**: set `LoadingBehavior = PrimeOnLoad` / `LoadOnDemand` with Stream Caching (`au.streamcache`) and platform codecs (`Bink Audio` / `ADPCM` / `Opus`).

---

## 2. MetaSounds Modular Pyramid (`MSP_` → `MSS_` → Presets)

UE 5.7 projects MUST author procedural & layered audio with **MetaSounds** rather than legacy `SoundCue`. Enforce the exact same reuse pyramid as Materials (`MF_ -> M_ -> MI_`):

```mermaid
flowchart TD
    MSP["MSP_* (Reusable MetaSound Patches)<br/>Anti-Machine-Gun Randomizer, Surface Switcher,<br/>Combo Pitch Escalation, Charge Ramp, Loop Crossfade"] --> MSS
    IFACE["Standard Parameter Interfaces<br/>(OnTrigger, OnStop, Intensity, SurfaceType, ComboStep, ChargeRatio)"] --> MSS
    MSS["MSS_* (Small Canonical Set of Master MetaSound Sources: <= 10-15)"] --> PRESET["MSI_* / MetaSound Presets & Wave Arrays<br/>(Data-Only Variations for 95%+ of Game Sounds)"]
```

### 2.1 Mandatory MetaSounds Rules
1. **Reuse via `MSP_*` Patches**: Shared DSP patterns (non-repeating shuffle + `±0.5–1.5 semitone` pitch & `±1–2 dB` volume randomization to eliminate "machine-gunning", `EPhysicalSurface` impact/footstep switchers, combo-count pitch escalation, velocity-scaled filters, charge-up continuous pitch ramps) MUST be authored once as **`UMetaSoundPatch` (`MSP_*`)**.
2. **Master Source Cap & Presets**: Author a small canonical set of Master **`UMetaSoundSource` (`MSS_*`)** templates (`MSS_CombatImpact_Master`, `MSS_WeaponSwing_Master`, `MSS_LoopingAura_Master`, `MSS_Footstep_Master`, `MSS_UI_Master`, `MSS_Music_Master`). Individual moves, weapons, and UI buttons MUST inherit via **MetaSound Presets** overriding only `WaveAsset` arrays and scalar parameters — NEVER duplicate a full MetaSound graph per skill.
3. **Standardized Parameter Interface Contract**: Expose stable typed inputs (`OnTrigger`, `OnStop`, `Intensity [0..1]`, `SurfaceType`, `ComboIndex`, `ChargeRatio [0..1]`, `bIsCrit`) so Gameplay/Anim/UI layers pass semantic values without coupling to internal DSP node topology.
4. **DSP CPU Hygiene**: Keep per-voice MetaSound graphs lightweight (avoid expensive per-instance convolution/reverb nodes inside `MSS_*`; route reverb strictly through shared `Submix` sends).

---

## 3. Concurrency, Voice Budgets & Spatial Attenuation

1. **Global Voice Cap (`MaxChannels`)**: Configure explicit platform voice limits (`32–48` concurrent voices typical for `[ACT]`/`[RPG]`) to prevent audio thread underruns and clipping during 8-player clashes or RPG AoE hordes.
2. **Mandatory `USoundConcurrency` (`SConc_*`)**:
   - Every combat, explosion, footstep, ambient, and UI sound MUST assign a shared `SoundConcurrency` asset — zero unbounded voice spawning.
   - **Same-Frame Multi-Hit Protection (`[ACT]` critical)**: Combat impact categories MUST enforce tight concurrency (`MaxCount = 2–4`, `ResolutionRule = StopQuietest` or `PreventNew`, plus voice-steal ducking or `>= 30–50ms` retrigger gate) so hitting 4 targets on one frame NEVER causes `+12 dB` digital clipping.
3. **Shared `USoundAttenuation` (`SA_*`) Archetypes**:
   - Maintain a small curated table of attenuation presets (`SA_CombatMelee3D`, `SA_Projectile3D`, `SA_Explosion3D`, `SA_Ambient3D`, `SA_Dialogue3D`) defining inner radius, falloff distance, logarithmic/natural curve, and `Submix` reverb send level.
   - Gate expensive real-time **Occlusion / Raycast** tracing to hero/priority sound classes only (disable per-footstep occlusion traces on crowds).

---

## 4. Mix Bus Architecture, `AudioModulation` & `Quartz` Interactive Music

1. **Canonical `SoundClass` (`SC_*`) & `USoundSubmix` (`Submix_*`) Hierarchy**:
   - `SC_Master` → `SC_Music`, `SC_SFX_Combat`, `SC_SFX_World`, `SC_SFX_Ambient`, `SC_VO`, `SC_UI`.
   - Attach shared **Master Limiter** (preventing `> 0 dBFS` output clipping) and shared **Send Reverb Submix** at the Submix bus level — zero per-sound reverb instances.
2. **Dynamic Mixing via `AudioModulation` (`ControlBus` / `ControlBusMix`)**:
   - Use **`USoundControlBus` (`CB_*`)** and **`USoundControlBusMix`** for ALL runtime volume/filter modulation:
     - Player Settings Menu sliders (`Master / BGM / SFX / VO / UI`);
     - Dynamic Sidechain / Ducking (e.g., Ultimate/Contextual Finisher, Announcer `K.O.!`, RPG Dialogue, or Pause Menu smoothly ducks `CB_Music` by `-6` to `-12 dB` with deterministic release time).
   - Hardcoding scattered `SetVolumeMultiplier` hacks across widgets and gameplay classes is prohibited.
3. **Interactive Music via `Quartz` (`[RPG]` + `[ACT]` Endgame)**:
   - Multi-state soundtracks (RPG `Explore <-> Combat <-> Boss`; ACT `Normal <-> Endgame Collapse/Countdown -> Victory/Defeat Stinger`) MUST synchronize bar/beat transitions via **`UQuartzSubsystem`** (`UQuartzClockHandle`) + MetaSound triggers so music layers and stingers never cut off-beat.

---

## 5. Runtime Lifecycle Safety & Dedicated Server Isolation

1. **Dedicated Server Zero-Audio Isolation**:
   - `NM_DedicatedServer` runs with `-nosound` / null audio device. Gameplay `L0–L4` C++ classes MUST NEVER hold hard `TObjectPtr<USoundBase>` references that force audio banks into DS memory; wrap sound references in `TSoftObjectPtr<USoundBase>` under `AssetBundles = "Client"` or keep them exclusively inside client-only `GameplayCue` / `AnimNotify` / Presentation DataAssets.
2. **Looping Audio Handle Discipline**:
   - Every looping sound (charge hum, burning/shock status loop, moving platform motor, flying projectile whistle) MUST be owned by an explicit `UAudioComponent` (or `AGameplayCueNotify_Actor` managed component) that executes deterministic `FadeOut` / `Stop` on `EndAbility`, `EndPlay`, `OnDeactivate`, and actor-pool recycle — zero fire-and-forget looping sounds (`PlaySoundAtLocation` with looping wave is prohibited).
3. **Automated Audio Verification Gates (`UEditorValidatorBase`)**:
   - Reject non-16-bit-PCM / corrupted WAV imports;
   - Reject Stereo `SoundWave`s assigned a 3D `SoundAttenuation`;
   - Reject combat/VFX `SoundWave` / `MSS_` assets missing both `SoundClass` and `SoundConcurrency`;
   - Audit DS load logs to confirm zero audio asset warnings/errors under headless `-nullrhi`.
