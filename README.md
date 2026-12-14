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

The patch comes in several forms. They apply the same 24 changes; pick the one your loader reads.

| File | Patches | Use when |
|---|---|---|
| `kaihen/exefs_patches/pikmin4_60fps/<BuildID>.ips` | **24** | IPS32 — the full set in one file. **Recommended.** |
| `pikmin4-60fps.pchtxt` | 24 | Your loader reads pchtxt instead. Identical result. |
| `tools/patch_pikmin4_main.py` | 24 | Patch the executable directly, for loaders that take a replacement `main`. |
| `compat/exefs_patches/pikmin4_60fps/<BuildID>.ips` | 14 | Only if your loader rejects IPS32. Classic IPS offsets stop at 16 MB, so the Pikmin fixes are left out. |

The recommended file uses the **IPS32** format: magic `IPS32`, 4-byte offsets, terminator `EEOF`,
and still a `.ips` extension. Atmosphère and the emulators tested read it. Note that the magic is
`IPS32` and *not* `PATCH32` — a file written with the wrong magic is silently ignored, which is
exactly what happened to the first IPS32 builds of this patch.

### Emulators

Put one patch file in the mod's `exefs` folder, e.g.

```
load/0400B7C00933A000/pikmin4_60fps/exefs/D3A417650133546A11EDFB4EF0FE70B900000000000000000000000000000000.ips
load/0400B7C00933A000/pikmin4_60fps/exefs/pikmin4-60fps.pchtxt                 # or this one
```

Then open the game's Add-Ons / Mods list and **tick the checkbox** — a detected patch is usually
listed without being enabled. Keep only one patch file in that folder; two of them applied
together patch the same offsets twice.

### Console

```
sd:/kaihen/exefs_patches/pikmin4_60fps/<BuildID>.ips
```

Reboot afterwards.

### Patching the executable directly

```sh
python3 tools/patch_pikmin4_main.py /path/to/original/main -o main
python3 tools/patch_pikmin4_main.py --verify /path/to/patched/main    # report what a file contains
```

No dependencies; the LZ4 decoder is built in. The script checks the BuildID and every site's
original bytes, and writes nothing if anything does not match.

A replacement `main` produced this way is an uncompressed NSO (~127 MB), which is normal and
loads fine. If a patched executable ever seems to do nothing, run `--verify` on the file the
loader is actually reading before suspecting the patches: during development an older `main` left
in the mod folder cost several hours of chasing the wrong bug.

---

## What the patch changes

Offsets are file offsets in the decompressed NSO (virtual address + `0x100`).
All 24 are present in the IPS32 file, the pchtxt and the patcher script alike.

| File offset | Purpose |
|---|---|
| `0x1FEC10` | `r.DynamicRes.FrameTimeBudget` 33.3 ms → 16.625 ms |
| `0x3FA824` | NVN present interval → 1 |
| `0x3FE96C` | `UEngine` ignores its CustomTimeStep, so the engine clock runs |
| `0x3FE9BC` | Skip the `FApp::UseFixedTimeStep` branch |
| `0x3FEA28` | Engine frame cap → 60 fps |
| `0x3FEBAC`, `0x3FED84` | Skip the `bUseFixedFrameRate` time overrides |
| `0x3FEFE4` | **Break the frozen-delta loop** (see below) |
| `0xAE2BD0`, `0xAE2C20` | `AWorldSettings` keeps the real delta |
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
| `0xAE2BD0` | `fcsel s0,s1,s0,ne` | `nop` | Keep real delta time (world settings #1) |
| `0xAE2C20` | `fcsel s8,s1,s0,ne` | `fmov s8,s0` | Keep real delta time (world settings #2) |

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
(`0xAE2BD0`, `0xAE2C20`).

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

### 5. Cutscenes, and one patch too many

Gameplay was correct after the fix above, but Level Sequence cutscenes — picture and audio —
still ran at 2x. The cause turned out to be one of the patches in this set:

```asm
003fecf8  ldrb w8, [x19, #0x7a4]
003fecfc  tbnz w8, #6, #0x3fee28   ; bit 6 -> interval = 1 / FrameRate field
003fed00  ldr  d0, [x22, #0x740]   ;   else -> interval = the previous delta (frozen)
003fed04  b    #0x3fee38
```

Both arms write `LastTime` so the next subtraction yields a chosen interval. Bit 6 picks the
sequence's own frame rate from `[x19,#0x7a8]`; clearing it falls back to reusing the previous
delta, which is the frozen-delta loop again. Patching the `tbnz` at `0x3FECFC` to `nop` forced
every caller down the frozen arm unconditionally — so cutscenes were pinned to a 1/30 step while
the engine presented at 60.

Removing that one patch restores the branch and the cutscenes run at the correct speed. It had
been added early, while hunting the double-speed bug from the wrong end, and it survived into the
shipped set because gameplay never reached that code once `0x3FEEE4` was in place. **Deleting a
patch, not adding one, was the fix.**

---

## pchtxt

For rebuilding or editing with IPSwitch-style tooling:

```
@nsobid-D3A417650133546A11EDFB4EF0FE70B9
# Pikmin 4 SW2 Edition v2.0.0 - 60 FPS
@flag offset_shift 0x100
@enabled
// trampoline: s1 = FApp::DeltaTime
00001F44 E80F1FF8E8FA039001A143FD2140621EE80741F8C0035FD6
// DynamicRes frame time budget 33.3 -> 16.625 ms
001FEC10 A830A8520801271E
// NVN present interval -> 1
003FA824 35008052
// skip FApp::UseFixedTimeStep branch
003FE9BC 1F2003D5
// engine frame cap -> 60 fps
003FEA28 084EA8520801271E1F2003D51F2003D5
// skip bUseFixedFrameRate CurrentTime override
003FEBAC 07000014
// skip bUseFixedFrameRate branch
003FED84 A6FFFF17
// world delta override #1
00AE2BD0 1F2003D5
// world delta override #2
00AE2C20 0840201E
// stuck timer += real delta
031F6208 4F2F3897
// stuck timer += real delta
031F6350 FD2E3897
// stuck timer += real delta
031F64C8 9F2E3897
// stuck timer += real delta
031F6780 F12D3897
// stuck timer += real delta
031F67EC D62D3897
// stuck timer += real delta
03200688 2F063897
// stuck timer += real delta
03200C08 CF043897
// threshold trampoline @0x34d04
00034E04 E80F1FF8E20F1FFC0101271E48F903B002A143FD4240621E0A1E0614
// threshold trampoline @0x1bc544
001BC644 2108221E2108221E02D0271E2108221E2108221EE20741FCA31AF917
// threshold trampoline @0x2fe8
000030E8 E80741F8C0035FD6
// stuck threshold x (30*dt)^2
031F64B4 54FA3897
// stuck threshold x (30*dt)^2
031F676C A6F93897
// stuck threshold x (30*dt)^2
03200BF4 84D03897
// UEngine ignores CustomTimeStep entirely -> engine clock always runs
003FE96C 1F2003D5
// break frozen-delta loop: engine always measures real time
003FEFE4 1F832A39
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

### Cutscenes (resolved in v1.1)

Earlier releases played Level Sequence cutscenes at 2x, picture and audio. This is fixed — see
*How it works → 5. Cutscenes, and one patch too many*. If you are running an older copy of this
patch, update: the change is the removal of the `0x3FEDFC` record, nothing else.

The console variable `r.C4.EnableLevelSequenceFixedDeltaTime` was suspected for a long time and
turned out to be a dead end. Leaving the findings here in case they are useful to someone:

| | |
|---|---|
| Name string (UTF-16) | `0x696E308` |
| Registered at | `0x5590E1C`, `RegisterConsoleVariable(..., default = 1, ...)` |
| `TConsoleVariableData*` stored at | `0x8CE1C68` |
| Cached by `FindConsoleVariable` + `AsVariableInt` at | `0x845D44` and `0xEF281C`, into object fields `+0xA88` and `+0x100` |

Changing the registered default, renaming the string so the packaged config cannot match it, and
redirecting both cached pointers to a zeroed block all had no effect on cutscene speed.

### Pikmin movement fixes are unverified

The 14 Pikmin patches address a real mechanism found in this binary — seven stuck-timers that
add a hardcoded `1/30` per frame, and three distance thresholds that are not scaled by delta, so
at 60 FPS a walking Pikmin covers half the expected distance and is counted as stuck. The patches
are included in the pchtxt and the script, but their effect in play has not been confirmed.

Reports welcome, especially: a large squad walking a long distance, and carriers hauling objects
back to the Onion.

## Credits

- Frame rate analysis and patches for 2.0.0: this repository.
- The cutscene fix — identifying the `0x3FEDFC` record as the cause — came from a third party's
  revision of this patch set, confirmed here by diffing it byte for byte against the 25-record
  build. Credit for spotting it is theirs.
- The Switch 1 gameplay timing analysis referenced above is gallongg's (milkywaysheriff), from
  Pikmin 4 – Eden Enhancements. No code from that mod is included here.

---

## Disclaimer

For use with your own legally obtained copy of the game. This repository contains only a patch
file — no game code, assets, or keys. Not affiliated with or endorsed by Nintendo.
