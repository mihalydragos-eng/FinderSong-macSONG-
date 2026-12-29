<div align="center">

# ◈ FinderSong *(macSONG)*

### Cross-Platform Desktop Audio Workstation & Real-Time Binary Stream Telemetry Inspector

**Nocturnal Emo Liquid Glass Tinted Edition • 100% Zero External Dependencies • Active LTS through 2030**

<p>
  <img src="https://shields.io" alt="Python 3.8-3.15" />
  <img src="https://shields.io" alt="Zero Dependencies" />
  <img src="https://shields.io" alt="Windows 8-11" />
  <img src="https://shields.io" alt="macOS" />
  <img src="https://shields.io" alt="Fedora Linux" />
  <img src="https://shields.io" alt="LTS 2030" />
</p>

<p>
  <a href="#-quick-start">
    <img src="https://shields.io" alt="Quick Start" />
  </a>
  <a href="#-interface--ui-architecture">
    <img src="https://shields.io" alt="Emo Liquid Glass UI" />
  </a>
  <a href="#-cross-platform-audio-engine">
    <img src="https://shields.io" alt="OS Audio Drivers" />
  </a>
  <a href="#-binary-stream-telemetry-inspector">
    <img src="https://shields.io" alt="Stream Inspector" />
  </a>
  <a href="#-10-minute-nocturnal-sleep-mode">
    <img src="https://shields.io" alt="Auto Sleep Mode" />
  </a>
  <a href="#-controls--keyboard-shortcuts">
    <img src="https://shields.io" alt="Shortcuts" />
  </a>
</p>

</div>

---

## ◈ Overview

**FinderSong** *(also known as **macSONG**)* is the official next-generation successor to [**V3SZ / V3S-PLAYLIST**](https://github.com), completely re-engineered from the ground up to break free from Windows-only limitations and run natively across **Windows 8–11**, **macOS**, and **Linux (including Fedora)** without installing a single third-party Python package.

Instead of relying on bloated Electron wrappers, heavy C++ frameworks, or fragile `pip` dependencies, **FinderSong (macSONG)** is engineered as a **single-file, pure standard-library Python application** (`findersong.py`). It pairs a custom **Emo Liquid Glass Tinted** interface—crafted in smoked obsidian, blood crimson, velvet rose, and bruised violet—with direct native OS audio drivers, real-time binary frame inspection, a 32-band peak-hold equalizer, and an automatic **10-minute Nocturnal Sleep Mode**.

> **Migration & LTS Notice:** **FinderSong (macSONG)** replaces *V3SZ v1.1* for modern cross-platform desktop workflows and carries active Long-Term Support (LTS) through **2030**. *(If you run Windows 7, use Discer Legacy Edition.)*

---

## ✦ Interface & UI Architecture

Every panel, button, scrubber bar, and equalizer capsule in **FinderSong / macSONG** is rendered dynamically on a hardware-scaled `tkinter.Canvas` with custom geometry math and native OS window integration:

* **Emo Liquid Glass Tinted Theme:**
  * **Smoked Obsidian Void (`#07060B`)** base canvas layered with ambient **Blood Crimson (`#2A0816`)** and **Bruised Violet (`#1E0E36`)** liquid glow orbs beneath translucent glass cards.
  * **Dual-Rim Specular Glass Panels:** Every card (`Sidebar`, `Transport Deck`, `Shadow Queue`, `Stream Inspector`, and `Visualizer Deck`) features rounded Bezier-smoothed corners (`r=20`) and a top specular highlight line (`#7E4B8B`).
  * **Native OS Window Chrome:** Preserves your operating system's genuine title bar, resize borders, and minimize/maximize/close controls—automatically enabling Windows 10/11 immersive dark mode (`dwmapi.dll`) and Per-Monitor DPI scaling (`shcore.dll`).
* **Left Smoked-Glass Navigation Sidebar:**
  * Instant tab switching between **Listen Now**, **Library (Shadow Queue)**, and **Stream Inspector**.
  * Live **Nocturnal Sleep Timer** readout (`SLEEP IN: 10:00 IDLE` / `SLEEP TIMER: ARMED (10M)`).
  * One-click **+ Add Tracks**, **+ Load Folder** (batch directory scanner), and **Clear Queue** action pills.
* **Top Frosted Transport & LCD Deck:**
  * Circular glass transport buttons for **Shuffle (`⇄`)**, **Previous (`⏮`)**, **Play/Pause (`▶` / `⏸`)**, **Next (`⏭`)**, and **Loop (`↻`)**.
  * Center smoked-glass **LCD Now-Playing Pill** displaying track title, artist, live bitrate/sample rate telemetry, elapsed/remaining timestamps (`00:00` / `-00:00`), and a **clickable timeline scrubber**.
  * Interactive **Master Volume Slider (`VOL 0–100%`)** on the right edge.
* **32-Band Liquid Glass Capsule Equalizer:**
  * Smooth rounded spectrum bars transitioning across **Blood Crimson → Velvet Rose → Bruised Violet** with floating **Cold Silver (`#CBD5E1`)** peak-hold caps.

---

## ◈ Cross-Platform Audio Engine

**FinderSong (macSONG)** contains an embedded `NativeAudioEngine` abstraction layer that detects `sys.platform` at launch and routes audio directly to your operating system's built-in audio subsystem—**zero external libraries required**:

```text
                        ┌──────────────────────────┐
                        │     findersong.py        │
                        │        (macSONG)         │
                        └────────────┬─────────────┘
                                     │
         ┌───────────────────────────┼───────────────────────────┐
         ▼                           ▼                           ▼
┌─────────────────┐         ┌─────────────────┐         ┌─────────────────┐
│  Windows 8–11   │         │      macOS      │         │ Linux / Fedora  │
│   winmm.dll     │         │     afplay      │         │ pw-play/paplay  │
│ (ctypes MCI)    │         │ (CoreAudio CLI) │         │ (PipeWire/ALSA) │
└─────────────────┘         └─────────────────┘         └─────────────────┘
```

| Operating System | Detection Key | Native Driver / CLI | Supported Formats | Transport & Mixer Capabilities |
| :--- | :--- | :--- | :--- | :--- |
| **Windows 8 / 8.1 / 10 / 11** | `win32` | `winmm.dll` (`mciSendStringW`) | `.mp3`, `.wav`, `.wma`, `.mid` | Play, Pause/Resume, Stop, Millisecond Seek, Hardware MCI Volume (`0–1000`) |
| **macOS (Intel & Apple Silicon)** | `darwin` | `/usr/bin/afplay` | `.mp3`, `.wav`, `.m4a`, `.aac`, `.flac` | Play, `SIGSTOP`/`SIGCONT` Pause/Resume, Stop, Amplitude Volume (`-v`) |
| **Fedora & Modern Linux** | `linux` | `pw-play` → `paplay` → `ffplay` → `aplay` | `.wav`, `.flac`, `.ogg`, `.mp3` | Automatic PipeWire/PulseAudio detection, `SIGSTOP`/`SIGCONT` Pause/Resume |

---

## ⌖ Binary Stream Telemetry Inspector

Built directly into `findersong.py` is a pure-Python binary header analyzer (`inspect_audio_file`) that reads raw file bytes without external codecs:

* **MPEG-1 Layer III (`.mp3`) Frame-Sync Parser:**
  * Scans the first `64 KB` for valid `0xFF 0xE0` MPEG frame-sync headers.
  * Decodes exact **bitrate** (`32 kbps` – `320 kbps`), **sample rate** (`32.0 kHz`, `44.1 kHz`, `48.0 kHz`), **channel mode** (`Stereo` / `Mono`), and calculates estimated track duration from payload size.
* **Trailing ID3v1 Metadata Reader:**
  * Seeks to the final `128 bytes` (`TAG` header) of `.mp3` files to extract embedded **Track Title** and **Artist Name** strings.
* **Uncompressed RIFF WAVE (`.wav`) PCM Inspector:**
  * Reads native `wave` headers to compute exact uncompressed **PCM kbps bitrate**, sample rate, sample width, and sample-accurate duration.
* **Dedicated `Stream Inspector` Tab:**
  * Displays full container/codec breakdown, sample rate, channel mode, payload size in MB, active OS audio driver, and full source file path.

---

## ☾ 10-Minute Nocturnal Sleep Mode

Designed for late-night listening sessions and desktop workstations left running idle:

1. **Continuous Idle Monitoring:** Whenever playback is stopped, paused, or finishes a queue, **FinderSong (macSONG)** tracks elapsed idle seconds and displays a live countdown in the sidebar (`SLEEP IN: 10:00 IDLE`).
2. **Automatic Activation at 10 Minutes (`600s`):** Once 10 minutes pass without active audio playback:
   * Rendering throttles from `30 FPS` down to a **low-power `1 FPS` sleep loop** to minimize CPU/GPU overhead.
   * Window opacity dims (`0.80` alpha) behind a smoked-glass **Nocturnal Sleep Mode** overlay card.
3. **Instant Wake-On-Input:** Moving the mouse cursor, clicking anywhere inside the window, pressing any key, or starting playback immediately restores full `30 FPS` Liquid Glass rendering and resets the 10-minute timer.

---

## ▶ Quick Start

### 1. Prerequisites
* **Python 3.8 through 3.15** from [python.org](https://python.org).
  * *Windows users:* Check **Add Python to PATH** during installation.
  * *Fedora / Linux users:* Python 3 comes pre-installed. If your distro splits `tkinter` into a separate system package, install it once via DNF:
    ```bash
    sudo dnf install python3-tkinter
    ```
    *(Debian/Ubuntu equivalent: `sudo apt install python3-tk`)*

### 2. Clone & Run
No virtual environment, `requirements.txt`, or `pip install` is needed:

```bash
git clone https://github.com
cd FinderSong-macSONG
python findersong.py
```
*(On macOS and Linux/Fedora, run `python3 findersong.py`.)*

---

## ⌨ Controls & Keyboard Shortcuts

| Input / Shortcut | Action | Notes |
| :--- | :--- | :--- |
| `Space` | **Play / Pause** | Opens file picker automatically if queue is empty |
| `Left Arrow` / `Right Arrow` | **Seek `-5s` / `+5s`** | Supported on Windows `winmm.dll` streams |
| `Ctrl + O` *(or `Cmd + O` on macOS)* | **Add Tracks** | Multi-select audio files into the Shadow Queue |
| **Click LCD Scrubber Track** | **Jump to Timestamp** | Click anywhere along the progress bar to seek |
| **Click / Drag `VOL` Slider** | **Master Volume (`0–100%`)** | Real-time MCI volume adjustment |
| **Click Any Track Row** | **Play Track Immediately** | Highlights active row in crimson glass |
| **Mouse Move / Click / Any Key** | **Wake from Sleep Mode** | Restores `30 FPS` UI and resets 10-minute timer |

---

## 🗂 Repository Structure

```text
FinderSong-macSONG/
├── findersong.py    # Complete single-file workstation (UI, NativeAudioEngine, Stream Inspector, Sleep Mode)
└── README.md        # Full cross-platform documentation & architecture guide
```

---

## 🔧 Troubleshooting

<details>
<summary><strong>Audio doesn't play on Fedora / Linux</strong></summary>

`FinderSong` checks for `pw-play`, `paplay`, `ffplay`, and `aplay` in order. Verify that PipeWire audio utilities are installed on your system:
```bash
which pw-play || sudo dnf install pipewire-utils
```
</details>

<details>
<summary><strong>Window looks too small or blurry on High-DPI Windows displays</strong></summary>

`FinderSong` automatically calls `ctypes.windll.shcore.SetProcessDpiAwareness(1)` on Windows 8.1–11. Make sure you are running standard CPython from `python.org` rather than a sandboxed terminal wrapper.
</details>

<details>
<summary><strong><code>ModuleNotFoundError: No module named 'tkinter'</code> on Linux</strong></summary>

Some Linux distributions package Tk bindings separately from core Python:
* **Fedora:** `sudo dnf install python3-tkinter`
* **Ubuntu / Debian:** `sudo apt install python3-tk`
* **Arch Linux:** `sudo pacman -S tk`
</details>

---

## 🗓 Roadmap & Long-Term Support (2026 – 2030)

* [x] **v1.0:** Cross-platform `NativeAudioEngine` (`Windows 8–11`, `macOS`, `Fedora/Linux`), Emo Liquid Glass Tinted UI, WAV/MP3 binary header + ID3v1 inspector, and 10-minute Nocturnal Sleep Mode.
* [ ] **v1.1:** `.m3u8` / `.m3u` UTF-8 playlist export & reload (ported from V3SZ v1.1).
* [ ] **v1.2:** ID3v2.3 / ID3v2.4 frame parser and FLAC/OGG Vorbis comment header inspection.
* [ ] **LTS Maintenance:** Zero-dependency compatibility guarantees through **2030**.

---

<div align="center">

**FinderSong (macSONG) • Engineered with pure Python • Zero third-party bloat • Maintained through 2030**

</div>
