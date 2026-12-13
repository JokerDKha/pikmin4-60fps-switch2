# Pikmin 4 — Nintendo Switch 2 Edition — 60 FPS Patch

An exefs patch that unlocks **Pikmin 4: Nintendo Switch 2 Edition + Dandori Academy** from its
locked 30 FPS to 60 FPS, with correct game speed.

The Switch 2 Edition raised the output resolution to 4K but kept the frame rate at 30 FPS.
This patch removes the three separate frame rate locks in the executable and rewires the
engine's clock so that rendering faster does not make the game run faster.

> **Trade-off:** this trades resolution for frame rate. The game's own dynamic resolution
> system is retargeted at 60 FPS, so in demanding scenes the internal render resolution will
> drop (down to 50% of 4K, i.e. 1920×1080, still output at 3840×2160).

---

## Demo

Captured in handheld mode with an on-screen overlay showing the NVN frame rate, 1% low,
internal resolution and frame time.

![Pikmin 4 title screen running at 60 FPS](screenshots/title-60fps.jpg)

> Title screen — **60 FPS**, 16.7 ms frame time, 1% low 58 FPS, 1920×1080

![Pikmin 4 gameplay running at 60 FPS](screenshots/gameplay-60fps.jpg)

> Gameplay — **60 FPS**, 16.8 ms frame time, 1% low 49 FPS, 1920×1080

---

## Compatibility

| | |
|---|---|
| Game | Pikmin 4 — Nintendo Switch 2 Edition + Dandori Academy |
| Version | 2.0.0 |
| Title ID | `0400B7C00933A000` |
| `main` NSO BuildID | `D3A417650133546A11EDFB4EF0FE70B9` |

The patch is tied to that BuildID. **A game update will change it and the patch will silently
stop applying.** If a new version ships, the offsets must be found again.

---

## Installation

### kaihen (console)

Copy the `kaihen` folder to the root of your SD card and merge it with the existing one:

```
sd:/kaihen/exefs_patches/pikmin4_60fps/D3A417650133546A11EDFB4EF0FE70B900000000000000000000000000000000.ips
```

Reboot into CFW. The patch only applies to games launched through Atmosphère.

### Emulators

Import the mod, then **make sure you tick its checkbox** in the game's Add-Ons / Mods list —
most emulators list a detected patch without enabling it. Restart the game afterwards; exefs
patches are only applied while the NSO is being loaded.

### The second patch folder

The patch ships as **two** folders, and you need both:

```
kaihen/exefs_patches/pikmin4_60fps/<BuildID>.ips          9 writes, classic IPS
kaihen/exefs_patches/pikmin4_60fps_delta3/<BuildID>.ips32 1 write,  IPS32
```

One of the three delta-time overrides sits at a file offset above 16 MB, which a classic IPS
record cannot address, so it needs IPS32 and lives in its own folder. Leaving it out makes
different subsystems disagree about how much time has passed — the game can still run at
double speed in places, and Pikmin may stand around instead of walking.

If after installing both the game drops back to 30 FPS, your loader ignored one of the files;
remove the `_delta3` folder and report it.

---

## What the patch changes

All offsets are file offsets in the decompressed NSO (virtual address + `0x100`).

| File offset | Original | Patched | Purpose |
|---|---|---|---|
| `0x1FEC10` | `ldr x8,[x8,#0x768]` / `ldr s8,[x8,#4]` | `mov w8,#0x41850000` / `fmov s8,w8` | `r.DynamicRes.FrameTimeBudget` 33.3 ms → 16.625 ms |
| `0x3FA824` | `csinc w21,w9,wzr,ge` | `mov w21,#1` | NVN present interval → 1 |
| `0x3FE9BC` | `cbnz w23,#0x3fecd0` | `nop` | Skip the `FApp::UseFixedTimeStep` branch |
| `0x3FEA28` | `ldrb`/`ldr`/`tst`/`fcsel` | `mov w8,#0x42700000` / `fmov s8,w8` / `nop` / `nop` | Engine frame cap → 60.0 fps |
| `0x3FEBAC` | `tbz w8,#6,#0x3feac8` | `b #0x3feac8` | Skip `bUseFixedFrameRate` CurrentTime override |
| `0x3FED84` | `tbz w8,#6,#0x3feb1c` | `b #0x3feb1c` | Skip `bUseFixedFrameRate` branch |
| `0x3FEDFC` | `tbnz w8,#6,#0x3fee28` | `nop` | Skip fixed-delta LastTime override |
| `0xAE2BD0` | `fcsel s0,s1,s0,ne` | `nop` | Keep real delta time (world settings #1) |
| `0xAE2C20` | `fcsel s8,s1,s0,ne` | `fmov s8,s0` | Keep real delta time (world settings #2) |
| `0x50D8830` | `fcsel s0,s1,s0,ne` | `nop` | Keep real delta time (world settings #3) — *IPS32 only* |

---

## How it works

Pikmin 4 runs on Unreal Engine 4 (the internal project prefix in the binary is `C4`, for
"Carrot4"). Three independent mechanisms kept it at 30 FPS, and removing one only exposes
the next.

### 1. Vsync present interval

The game programs NVN with a present interval of 2 — the display only flips every second
scanout. The value comes from the `rhi.SyncInterval` console variable, clamped and passed to
`nvnWindowSetPresentInterval` and `nn::vi::SetLayerExtendedSwapInterval`. The patch forces the
final computed interval to 1.

### 2. Engine frame cap

`UEngine::UpdateTimeAndHandleMaxTickRate` picks a cap from either `GetMaxTickRate()` or
`FixedFrameRate` when `bUseFixedFrameRate` is set, then sleeps to hold it. The patch forces
that cap to `60.0f`.

### 3. Dynamic resolution

This is the one that is easy to miss. Dynamic resolution does not cap the frame rate — it
**raises the internal resolution until the GPU fills its frame time budget**, and that budget
defaults to 33.3 ms. With locks 1 and 2 removed, the game simply rendered at a higher
resolution and stayed at 30 FPS. Menus had no GPU load to scale against, which is why they hit
60 FPS while gameplay did not.

The patch sets the budget to 16.625 ms, so the heuristic now scales resolution *down* to hold
60 FPS. `r.DynamicRes.MinScreenPercentage` is 50, so the internal resolution can drop to half
of 4K before the frame rate starts to suffer.

### 4. Game speed (the double-speed problem)

Frame rate and simulation speed are separate axes. The game uses a **fixed timestep**: a
`UFixedFrameRateCustomTimeStep` set to `FPS_30` writes `FApp::FixedDeltaTime = 1/30`, and every
frame advances the world by exactly that much regardless of how much real time passed. Correct
at 30 FPS; at 60 FPS the world advances two seconds per second.

Delta time flows through two layers, and this is what makes it tricky:

```
  engine loop                        world tick
  ───────────                        ──────────
  FApp::DeltaTime  ───────────►  AWorldSettings::FixupDeltaSeconds  ───►  gameplay
         ▲                                      ▲
         │ UseFixedTimeStep?                    │ flag ? FApp::FixedDeltaTime : delta
         │ (0x3FE9BC)                           │ (the three fcsel)
```

Patching only the engine loop is not enough: `FixupDeltaSeconds` sits downstream and overwrites
the corrected value with `FApp::FixedDeltaTime` a step later. Each of the three variants of that
function ends in a single instruction:

```asm
fcsel s0, s1, s0, ne    ; s1 = (float)FApp::FixedDeltaTime (1/30), s0 = the real delta
```

The correct value is already in `s0` — the caller passed it in. Removing the `fcsel` is enough;
no constant needs to be loaded and no instruction needs to be inserted.

With real delta time, frame rate and game speed are fully decoupled: a frame rate dip shows up
as stutter rather than slow motion.

---

## pchtxt

For rebuilding or editing with IPSwitch-style tooling:

```
@nsobid-D3A417650133546A11EDFB4EF0FE70B9
# Pikmin 4 - Nintendo Switch 2 Edition - 60 FPS
@enabled
// r.DynamicRes.FrameTimeBudget 33.3ms -> 16.625ms
001FEC10 A830A8520801271E
// NVN present interval -> 1
003FA824 35008052
// skip FApp::UseFixedTimeStep branch
003FE9BC 1F2003D5
// engine frame cap -> 60.0f
003FEA28 084EA8520801271E1F2003D51F2003D5
// skip bUseFixedFrameRate CurrentTime override
003FEBAC 07000014
// skip bUseFixedFrameRate branch
003FED84 A6FFFF17
// skip fixed-delta LastTime override
003FEDFC 1F2003D5
// world settings delta override #1
00AE2BD0 1F2003D5
// world settings delta override #2
00AE2C20 0840201E
// world settings delta override #3 (requires IPS32)
050D8830 1F2003D5
```

---

## Known issues and notes

- **Resolution drops in heavy scenes.** Expected — that is the trade being made. If you prefer
  sharpness, raise the budget at `0x1FEC10` (e.g. `0x41A00000` = 20 ms targets roughly 50 FPS).
- **Not every area will hold a solid 60 FPS.** Once dynamic resolution hits its 50% floor, the
  frame rate drops instead.
- Only the main `main` NSO is patched. No game files are modified or redistributed.
- The patch was developed by static analysis of the executable. Back up your saves.

## Known limitations

This patch works at the engine level only. It unlocks the frame rate and makes the engine
measure real elapsed time, so anything that scales by delta behaves correctly. It does **not**
touch gameplay code that assumes a fixed 30 Hz step, and Pikmin 4 has a number of such places.

They were mapped out in detail by gallongg (milkywaysheriff) for
[Pikmin 4 – Eden Enhancements](https://github.com/milkywaysheriff/pikmin4-eden-enhancements),
whose "Pikmin Movement and Timers" patch fixes, among others:

- the Pikmin follow/path progress check and its recovery counter, which decays by a hardcoded
  1/60 per update
- RideOn — jumping onto and riding Oatchi — including a gravity term that decrements by a
  fixed per-30 Hz-step amount
- the Follow update and the contact helpers, which take no delta argument at all
- a target-speed estimate built on a hardcoded 30.0 factor

That work targets game version **1.1.1** (the Switch 1 build) and is implemented with
code-cave trampolines, so none of its offsets carry over to the 2.0.0 Switch 2 Edition binary
this patch targets. [Cristonimus/pikmin4-fps-switch2](https://github.com/Cristonimus/pikmin4-fps-switch2)
ports that mod to kaiHEN, also for 1.1.1 only.

Whether 2.0.0 still has all of these is **unverified**. The telltale constants are present in
this binary — the 29.999998 reciprocal of a 30 Hz step, several 1/60 floats, and 97 hardcoded
`fmov #30.0` instructions, though many of those are certainly unrelated. That is circumstantial
evidence, not a trace to the specific functions.

Testing so far: Pikmin follow and ride Oatchi normally, and combat works, over short sessions.
Not yet verified: long walks with a large squad, and carriers hauling objects over long routes
— the cases most likely to expose a per-frame progress check. Reports welcome.

---

## Credits

- Frame rate analysis and patches for 2.0.0: this repository.
- The gameplay timing analysis referenced under Known limitations is gallongg's
  (milkywaysheriff), from Pikmin 4 – Eden Enhancements. No code from that mod is included here.

---

## Disclaimer

For use with your own legally obtained copy of the game. This repository contains only a patch
file — no game code, assets, or keys. Not affiliated with or endorsed by Nintendo.
