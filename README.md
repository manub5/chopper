# Chopper

Find usable loops and one-shots in your own music library, preview them and
export automatically named audio files to your DAW. Linux desktop application.

## Requirements

- Linux, Python 3.12, [uv](https://docs.astral.sh/uv/), ffmpeg for MP3/AAC decoding,
  and PortAudio (the `libportaudio2` package on Debian/Ubuntu).
- No GPU required. The default installation uses CPU PyTorch wheels; GPU
  acceleration requires a compatible GPU-enabled PyTorch installation.
- Allow roughly 2 GB for the first environment download. Beat analysis may
  also download model weights on first use. Analysis works on CPU, more slowly.

## Easy installation

From the unpacked project folder:

```bash
bash install.sh
./chopper
```

The installer asks before downloading/installing uv or adding missing system
packages through sudo/apt. A new uv installation goes in `~/.local/bin` without
editing shell profiles. It checks ffmpeg and PortAudio, prepares `.venv` inside
the application folder using the locked runtime dependencies, and generates
`./chopper`. Existing extra packages (including developer tools) are kept on
reinstallation. uv may also cache downloads and install Python under your account.
On systems without apt, install the system audio packages yourself.

Keep the unpacked folder: it contains the application and its Python environment.
`./chopper` starts this installed environment directly, without running uv or
downloading/updating dependencies. A first beat analysis may still download model
weights. If the environment is missing, the launcher asks you to run
`bash install.sh` again. The installer does not delete old launchers and refuses
to overwrite an unrelated `./chopper` before installing anything.

After successful installation it offers a **Chopper** entry in KDE's application
menu, showing its full destination before asking permission. Skipping this entry
keeps `./chopper` usable; existing unrelated shortcuts and symbolic links are
never overwritten. See [Kubuntu installation and first-run checks](docs/INSTALL_KUBUNTU.md)
for details, retry instructions and shortcut removal. Kubuntu 26.04.1 is the
initial target, not yet a claim of verified compatibility on a clean machine.

The installer then offers an optional global command:
`~/.local/bin/chopper` is a **symbolic link** to this folder's `./chopper`, not a
copy. After accepting it, you can run `chopper` from another directory. The
launcher resolves its links and uses this project's environment without running uv.
Keep the project folder in place so future code updates use the same launcher.

Two further, separate choices offer a dedicated charcoal/orange SVG and an
executable KDE Desktop shortcut. The Desktop folder comes from `xdg-user-dir
DESKTOP`, never a guessed path. Menu and Desktop shortcuts use the same installed
SVG; declining the icon keeps a generic audio icon. No autostart is added.

To remove only these optional integrations, run `bash uninstall.sh` from this
project. It previews proven destinations and asks permission; modified/foreign
files and all project/audio/settings data are kept. Standard Python 3 suffices,
without a working `.venv`. Keep the local ownership receipt until removal.

The exact destinations and the local `.chopper-install.json` ownership receipt
are shown before consent. Keep this receipt: it identifies the integrations this
installation owns. Foreign or modified files/links are not replaced, even when
they have the same name or target. The receipt is not tracked or distributed.

If `~/.local/bin` was absent from the terminal's initial PATH, installation prints
instructions. Ubuntu's default profile adds the directory at login when it exists;
log out and back in, or use `export PATH="$HOME/.local/bin:$PATH"` in the current
terminal only. No profile files are edited. A different `chopper` command earlier
on PATH is reported rather than overwritten.

## Manual installation

With uv and the system audio packages already installed:

```bash
uv sync
uv run chopper
```

## Find and export samples

Use **Chop selection** to find samples in the selected range. Changing **Length**
automatically searches that range again without a replacement prompt. The previous
results stay visible until the search succeeds; exported files are not changed.

To open a track directly from another program or a terminal, pass its path
(quote paths containing spaces):

```bash
chopper "/absolute/path/to/track.wav"
```

For an album, pass the folder path instead: `chopper "/absolute/path/to/My Album"`.
It appears in the session library without starting analysis.

Opening a track starts the same analysis as selecting it in the library, with the
usual status indication; the waveform appears when analysis finishes. Missing
or unreadable files are reported in the window without closing it. Without an
argument, startup is unchanged. Before installing the global command, use
`uv run chopper "/absolute/path/to/track.wav"` from the project folder.

To show only samples from part of a track:

```bash
chopper "My track.wav" --start 12 --end 24 --bars 1/2 --one-shot-duration 0.25 --max-samples 4
```

Times are in seconds. If omitted, the range starts at zero and ends at the
end of the track. `--bars` accepts `1/4`, `1/2`, `1`, `2`, or `4`; it sets the
loop length without disabling one-shots. `--one-shot-duration` accepts 0.1–30
seconds, and `--max-samples` accepts 1–64 per category. Omitted sample options
use the current settings. Add `--export-dir "My samples"` to write the results
automatically in the configured export format; without it, the command only
shows results in the window. Relative paths are resolved from the directory
where you run the command. None of these options changes your preferences.

If you enable the optional Dolphin action during setup, right-click a supported
audio file or folder and choose **Open with Chopper** from Dolphin’s context menu.
It is separate from the standard **Open With** submenu and does not change the
default application. You can also drop files and folders onto the
Chopper window. A drop only adds library references for this session: it never
moves or copies the originals, replaces the active track, or starts analysis.
Mounted NAS folders work like local folders; remote URLs are not imported.

The library, album, track and sample-folder pickers each remember their last
confirmed folder. Canceling a picker does not change it. Each Chopper window
has its own active track. Windows can work in parallel; changes to different
preferences are preserved, and the last save wins if both change the same
preference. Open windows do not reload preferences automatically.

1. Choose **Open library…** and browse to an album or track, including a mounted NAS.
   In the **File** menu, use **Add album…** to append album folders to the library
   for this session, or **Open track…** to analyze one audio file directly. Albums
   show their folder path; standalone tracks show only their filename. Adding an
   album does not start analysis. Only one track feeds the waveform and sample list.
2. Select a track to analyze it, or select an album folder and use **Analyze album**.
3. Look through **1-bar**, **½-bar** and **¼-bar loops**, plus **One-shots**.
   In **Settings**, you can also enable **2-bar** and **4-bar** loops. **Length**
   offers the same five choices for chopping a selection. **One-shot duration (s)**
   sets how much audio to take from each detected attack, even across silence or
   another attack. The excerpt is shortened only at the end of the track or
   selection, with no padding. The previous maximum is reused as the new duration.
   Chopper offers up to eight samples per category by default, configurable from
   1 to 64 in **Settings** when the track supports them;
   short tracks or missing rhythmic information may yield fewer.
4. Click a sample to select it. With **Auto-preview** enabled, it plays once.
   **Ctrl+click** marks or unmarks a sample without selecting or playing it.
5. Use **Export marked** or **Export all** for the displayed track, or drag a
   sample using its `⠿` handle. To export just one sample, right-click its row
   or rectangle and choose **Export**. Source audio is never modified.

To trim or extend a sample without changing its pitch, drag the left or right
edge of its rectangle. The same **Start offset (ms)** and **End offset (ms)**
values update in the table as you drag. Press **Esc** to cancel. On release,
the adjusted sample becomes active and plays once if **Auto-preview** is on.
For fine adjustments at any zoom level, hold **Shift** when you start dragging:
the edge moves in 5 ms steps, one step per four pixels of mouse movement.

For a precise adjustment, double-click either offset in the table. Negative
values move that boundary earlier, positive values move it later, and `0`
resets it. Either way, the other boundary stays put and the sample cannot be
empty or extend beyond the track. Changes apply to preview and new exports
only; a new chop or track clears them.

Double-click a sample’s **BPM** cell to edit it. **BPM only** changes the
label and the BPM used in new export names, without changing the audio or an
already applied speed. **Change speed** also changes duration and pitch, like
a turntable, and requires a known source tempo. **Length** shows the new
duration; **Position** and the sample rectangle still mark the source excerpt.

Choose an export folder where only you and applications you trust can write.
The exporter avoids name collisions between ordinary exports, but is not designed
to protect against other users changing files in a shared writable folder.

The first time you export, drag a sample or send one to the stem separator,
choose your **sample folder**. There is no forced Documents folder or setup
prompt at startup. The path is remembered
and can be changed in **Settings**. After setting it up during the first drag,
drag the sample again; setup itself creates no audio. Canceling setup writes nothing.

Button exports support 24-bit WAV or FLAC. DAW drags always create permanent
24-bit WAVs in `<sample folder>/dragged/`, preserving the original sample rate
and channels. Every drag creates a separate file, even if the drop is canceled;
Chopper never cleans these files up automatically. Do not move files still
referenced by a DAW project. In Bitwig, use **File → Collect and Save** to collect
external audio into the project folder before archiving or sharing the project.
Qt's reported drop result alone does not prove that a DAW imported the sample.

To send a sample for stem separation, right-click its row or rectangle and
choose **Send to stem separator**. Chopper saves the current sample as a permanent
24-bit WAV in `<sample folder>/stems/`, including any boundary or speed changes.
The `separateur-de-stems-ui` command must be on your `PATH`. If it cannot be
started, the WAV stays in `stems/` so you can open it later.

## Chop a selected passage

Left-drag on the waveform to select a passage. Drag either edge to trim it, or
drag inside to move it. Edges snap to the nearest downbeat; hold **Alt** for free
selection. Without usable downbeats, selection is free. A collapsed range does
not create a loop or start preview.

Choose **Length** (¼, ½, 1, 2 or 4 bars), then **Chop selection** (**C**).
The selected passage is previewed once at mouse release when **Auto-preview**
is on; chopping itself does not start playback. **Space** previews/stops the last
target you chose: the passage or a clicked/navigated sample, even with auto off.

Only the chosen loop length and one-shots inside the passage are searched, with
the current per-category quota and one-shot duration settings. Loops must fit in
full. A short passage can still yield one-shots; a missing downbeat grid does not
invent loop positions. Searches reuse the loaded audio and analysis.

Changing the passage or Length keeps the previous samples until you chop again.
**Samples from** shows their original bounds; exports always use those bounds,
not a subsequently adjusted rectangle. Length is remembered for this session only;
automatic analysis keeps its existing ¼-, ½- and 1-bar settings.

Use **Whole track**, **Esc**, or click outside the passage to return to automatic
samples. Chopper asks before leaving a selection or replacing manual results:
export all manual samples and continue, continue without exporting, or cancel.
Cancel is the safe default; it preserves the passage, samples and keep marks.
The same protection applies before opening another track, analyzing an album or
closing. Export cancellation/failure blocks the transition; partial exports stay
on disk and are named in the error message. Retrying can create additional files.
Esc stops preview before asking; canceling does not restart it.

Use **middle-drag** or **Shift+wheel** to pan horizontally on the waveform and
sample lanes; the wheel alone zooms. The view stays within the track and the
vertical axis stays fixed. Left-drag a sample edge to adjust that boundary.

## Keyboard shortcuts

Use **Help → Keyboard shortcuts** (F1) to see the shortcut list generated from
the same actions as the menus and buttons.

| Action | Shortcut |
| --- | --- |
| Open library | Ctrl+O |
| Settings | Ctrl+, |
| Preview / stop last sample or passage target | Space |
| Stop preview / leave selection | Esc |
| Chop selection | C |
| Mark / unmark active sample | M |
| Mark all samples in the displayed track | Ctrl+A |
| Clear all marks | Ctrl+Shift+A |
| Export marked | Ctrl+E |
| Export all samples in the displayed track | Ctrl+Shift+E |
| Keyboard shortcuts | F1 |
| Quit | Ctrl+Q |

Preview, chop and marking shortcuts work in the sample area (waveform, lanes and
table), not in the library. Esc also works outside the sample area. Sample
shortcuts and Esc do not affect text fields or modal dialogs. Up/Down in the table
select a sample without starting playback. Marking does not start playback.
Unavailable actions are disabled, and holding a shortcut does not repeat it.
**Analyze album** remains available as both a File menu action and a visible button.

## KDE and Wayland

In a Wayland session, Chopper uses native Wayland by default:

```bash
uv run chopper
```

If your desktop shows painting artifacts (such as stripes or incomplete redraws),
try the explicit XWayland/X11 workaround:

```bash
QT_QPA_PLATFORM=xcb uv run chopper
```

XCB was the previous default workaround for rendering problems observed on some
KDE systems. The native default follows the interface's incremental validation;
it is not a guarantee for every compositor or graphics driver. Report regressions.
Chopper does not silently switch backends if a platform plugin fails.

An explicit `QT_QPA_PLATFORM` choice is always respected, including `wayland`,
`xcb` and test platforms such as `offscreen`. X11 sessions are left to Qt's normal
platform selection. KDE native file dialogs
use the desktop portal when no platform theme was explicitly configured. Native
dialog language and raw system/audio-driver diagnostics may follow your desktop locale.

For the final desktop/audio/DAW checks, see [Final manual validation](docs/FINAL_VALIDATION.md).

## Upgrading from Choppeur

Chopper reads legacy preferences if its new settings file does not exist.
New settings take precedence when both exist; future saves go only to the new
location, without changing the old file. The selected sample folder is preserved.

- Settings: `$XDG_CONFIG_HOME/chopper/settings.toml` (default `~/.config/chopper/settings.toml`).
- Cache: `$XDG_CACHE_HOME/chopper/analyses.sqlite` (default `~/.cache/chopper/analyses.sqlite`).

The old analysis cache is left intact; the new cache starts empty, so some tracks
will need analysis again. Existing `glissés/` exports stay where they are; only
new drags use `dragged/`. The old `choppeur` launch command remains temporarily
available for generated launchers; new commands and Python imports use `chopper`.

## License

Chopper is **source-available**, not OSI-approved open source. See the full
[Chopper Source-Available License 1.0](LICENSE), copyright (c) 2026 M.B.

Commercial audio production is allowed, including paid work, sample packs,
sound libraries and finished music, for individuals and businesses. This
software license requires no royalty or Chopper credit for audio outputs.
You remain responsible for the rights to source recordings and samples.

You may study, modify and redistribute the software without charging for it,
provided that you retain the license and copyright notices, identify changes
and do not grant rights to commercialize M.B's code beyond the license.
Selling or licensing Chopper or a software derivative for a fee, or including
either in a paid software product, requires prior written permission from M.B.
Third-party components retain their own licenses. This summary does not
replace the full license; legal review of custom terms is recommended.

## Development

From a **clean Git checkout** (not the recipient's extracted ZIP), create a
shareable source archive and its SHA-256 file with:

```bash
uv run --no-sync python scripts/build_release.py
```

Both files go in `dist/`, named with the package version and 12 characters of the
source commit. The ZIP contains only the runtime sources, installer, license and
user guides; dependencies are downloaded during installation. It does not include
Git history, tests, developer hooks, your environment, settings or audio. A repeated
build of the same commit preserves identical outputs and refuses conflicting
files or symbolic links. The builder does not publish anything to GitHub.

For development, use the full Git repository:

```bash
uv sync --group dev
uv run pre-commit install
uv run pytest
```

Architecture, decisions and historical plans in the full repository (some in French):
`docs/SPEC.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/HISTORIQUE.md`.
