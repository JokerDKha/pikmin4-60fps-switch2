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

### Full patch set (optional)

The `.ips` above carries 11 of the 26 patches — everything needed for 60 FPS at the correct
game speed. The remaining 15, which fix Pikmin movement, sit at file offsets above 16 MB and a
classic IPS record cannot address them.

To apply all 26, patch the executable directly with `tools/patch_pikmin4_main.py`:

```sh
python3 tools/patch_pikmin4_main.py /path/to/original/main -o main
```

No dependencies — the LZ4 decoder is built in. Drop the resulting `main` into the mod's `exefs`
folder (and remove the `.ips`, or they will both be applied). The script verifies the BuildID
and every site's original bytes, and writes nothing if anything does not match.
`pikmin4-60fps.pchtxt` carries the same 26 patches for loaders that read that format.

---

## What the patch changes

Offsets are file offsets in the decompressed NSO (virtual address + `0x100`).
The first eleven are in the `.ips`; the rest need the patcher script.

| File offset | Purpose |
|---|---|
| `0x1FEC10` | `r.DynamicRes.FrameTimeBudget` 33.3 ms → 16.625 ms |
| `0x3FA824` | NVN present interval → 1 |
| `0x3FE96C` | `UEngine` ignores its CustomTimeStep, so the engine clock runs |
| `0x3FE9BC` | Skip the `FApp::UseFixedTimeStep` branch |
| `0x3FEA28` | Engine frame cap → 60 fps |
| `0x3FEBAC`, `0x3FED84`, `0x3FEDFC` | Skip the `bUseFixedFrameRate` time overrides |
| `0x3FEFE4` | **Break the frozen-delta loop** (see below) |
| `0xAE2BD0`, `0xAE2C20` | `AWorldSettings` keeps the real delta |
| `0x50D8830` | The third delta override |
| `0x1F44`, `0x30E8`, `0x34E04`, `0x1BC644` | Trampolines, written into inter-function padding |
| `0x31F6208` … `0x3200C08` | Seven stuck-timers: `+= 1/30` per frame → `+= real delta` |
| `0x31F64B4`, `0x31F676C`, `0x3200BF4` | Three stuck thresholds scaled by `(30·dt)²` |

---|---|---|---|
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

Frame rate and simulation speed are separate axes, and this is where the game put up the most
resistance. It ships a `UFixedFrameRateCustomTimeStep` set to `FPS_30`, and several layers
conspire to keep the simulation stepping at exactly 1/30 s per frame. At 60 FPS that means the
world advances two seconds per second.

Three of those layers are ordinary and were straightforward to remove: the engine consults its
CustomTimeStep before doing anything else (`0x3FE96C`), it has a fixed-timestep branch
(`0x3FE9BC`), and `AWorldSettings::FixupDeltaSeconds` overwrites whatever delta it is handed
(`0xAE2BD0`, `0xAE2C20`, `0x50D8830`).

Removing all three changed nothing, because the real mechanism is a feedback loop:

```asm
003fe8e0  tbnz w8, #0, #0x3fecf8   ; flag at 0x8CEDAA0, set once at init
...
003fed00  ldr  d0, [x22, #0x740]   ; the PREVIOUS frame's DeltaTime
003fee38  fsub d0, d10, d0         ; LastTime = CurrentTime - that delta
003fee3c  str  d0, [x26, #0xa90]
003fee40  b    #0x3fe8e8           ; delta = CurrentTime - LastTime
```

Every frame the engine rewrites `LastTime` so that the subtraction returns the delta it already
had. The clock keeps ticking; nobody reads it. The value is pinned at 1/30 from the first frame
and stays there forever.

The flag that selects this path is written exactly once, at `0x3FEEE4`, from
`FApp::UseFixedTimeStep`. Storing zero there instead is the entire fix — one instruction, and
the engine measures real time again.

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
