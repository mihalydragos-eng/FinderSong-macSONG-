import os
import sys
import time
import wave
import signal
import shutil
import random
import ctypes
import subprocess
import tkinter as tk
from tkinter import filedialog


# =====================================================================
# ZERO-DEPENDENCY STREAM INSPECTOR (WAV PCM + MP3 FRAME SYNC + ID3v1)
# =====================================================================
def inspect_audio_file(filepath: str) -> dict:
    ext = os.path.splitext(filepath)[1].lower()
    size_bytes = os.path.getsize(filepath)
    fallback_title = os.path.splitext(os.path.basename(filepath))[0]

    meta = {
        "title": fallback_title,
        "artist": "Unknown Artist",
        "format": ext.lstrip(".").upper() or "AUDIO",
        "bitrate": "—",
        "sample_rate": "—",
        "channels": "Stereo",
        "duration": 0.0,
        "size_mb": size_bytes / (1024 * 1024),
    }

    try:
        if ext == ".wav":
            with wave.open(filepath, "rb") as wf:
                ch = wf.getnchannels()
                sr = wf.getframerate()
                sw = wf.getsampwidth()
                frames = wf.getnframes()
                dur = frames / float(sr) if sr else 0.0
                kbps = int((sr * ch * sw * 8) / 1000)
                meta["bitrate"] = f"{kbps} kbps PCM"
                meta["sample_rate"] = f"{sr / 1000:.1f} kHz"
                meta["channels"] = "Mono" if ch == 1 else "Stereo"
                meta["duration"] = dur

        elif ext == ".mp3":
            with open(filepath, "rb") as f:
                if size_bytes >= 128:
                    f.seek(-128, os.SEEK_END)
                    tag = f.read(128)
                    if tag[:3] == b"TAG":
                        t = tag[3:33].decode("latin-1", errors="ignore").strip("\x00 ")
                        a = tag[33:63].decode("latin-1", errors="ignore").strip("\x00 ")
                        if t:
                            meta["title"] = t
                        if a:
                            meta["artist"] = a

                f.seek(0)
                head = f.read(65536)
                bitrates = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
                srates = [44100, 48000, 32000, 0]

                for i in range(len(head) - 4):
                    if head[i] == 0xFF and (head[i + 1] & 0xE0) == 0xE0:
                        b1, b2, b3 = head[i + 1], head[i + 2], head[i + 3]
                        ver = (b1 >> 3) & 0x03
                        layer = (b1 >> 1) & 0x03
                        br_idx = (b2 >> 4) & 0x0F
                        sr_idx = (b2 >> 2) & 0x03
                        ch_mode = (b3 >> 6) & 0x03
                        if ver == 3 and layer == 1 and 0 < br_idx < 15 and sr_idx < 3:
                            kbps = bitrates[br_idx]
                            sr = srates[sr_idx]
                            meta["bitrate"] = f"{kbps} kbps MP3"
                            meta["sample_rate"] = f"{sr / 1000:.1f} kHz"
                            meta["channels"] = "Mono" if ch_mode == 3 else "Stereo"
                            if kbps > 0:
                                meta["duration"] = (size_bytes * 8) / (kbps * 1000.0)
                            break
    except Exception:
        pass

    return meta


# =====================================================================
# CROSS-PLATFORM NATIVE AUDIO ENGINE (WINMM / AFPLAY / PIPEWIRE-PULSE)
# =====================================================================
class NativeAudioEngine:
    def __init__(self):
        self.platform = sys.platform
        self.proc = None
        self.is_playing = False
        self.is_paused = False
        self.current_file = None
        self.duration = 0.0
        self.volume = 85
        self._start_ts = 0.0
        self._paused_elapsed = 0.0
        self.linux_player = self._detect_linux_player() if self.platform.startswith("linux") else None

    def _detect_linux_player(self):
        for cmd in ("pw-play", "paplay", "ffplay", "aplay"):
            if shutil.which(cmd):
                return cmd
        return None

    def backend_name(self):
        if self.platform == "win32":
            return "WINMM"
        if self.platform == "darwin":
            return "AFPLAY"
        return (self.linux_player or "NATIVE").upper()

    def _mci(self, cmd: str) -> str:
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.winmm.mciSendStringW(cmd, buf, 255, 0)
        return buf.value

    def stop(self):
        if self.platform == "win32":
            self._mci("close fs_stream")
        elif self.proc and self.proc.poll() is None:
            try:
                if self.is_paused:
                    self.proc.send_signal(signal.SIGCONT)
                self.proc.terminate()
                self.proc.wait(timeout=0.4)
            except Exception:
                self.proc.kill()
        self.proc = None
        self.is_playing = False
        self.is_paused = False
        self._paused_elapsed = 0.0

    def play(self, filepath: str, duration_hint: float = 0.0):
        self.stop()
        self.current_file = filepath
        self.duration = duration_hint

        if self.platform == "win32":
            self._mci(f'open "{filepath}" alias fs_stream')
            self._mci("set fs_stream time format milliseconds")
            len_str = self._mci("status fs_stream length")
            if len_str.isdigit() and int(len_str) > 0:
                self.duration = int(len_str) / 1000.0
            self.set_volume(self.volume)
            self._mci("play fs_stream")
            self.is_playing = True
            self.is_paused = False

        elif self.platform == "darwin":
            self.proc = subprocess.Popen(
                ["afplay", "-v", f"{self.volume / 100.0:.2f}", filepath],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self._start_ts = time.time()
            self.is_playing = True
            self.is_paused = False

        elif self.platform.startswith("linux") and self.linux_player:
            cmd = [self.linux_player]
            if self.linux_player == "ffplay":
                cmd += ["-nodisp", "-autoexit"]
            cmd.append(filepath)
            self.proc = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            self._start_ts = time.time()
            self.is_playing = True
            self.is_paused = False

    def toggle_pause(self):
        if not self.current_file:
            return
        if self.platform == "win32":
            if self.is_playing and not self.is_paused:
                self._mci("pause fs_stream")
                self.is_paused = True
                self.is_playing = False
            elif self.is_paused:
                self._mci("resume fs_stream")
                self.is_paused = False
                self.is_playing = True
        elif self.proc and self.proc.poll() is None:
            if self.is_playing and not self.is_paused:
                self.proc.send_signal(signal.SIGSTOP)
                self._paused_elapsed = time.time() - self._start_ts
                self.is_paused = True
                self.is_playing = False
            elif self.is_paused:
                self.proc.send_signal(signal.SIGCONT)
                self._start_ts = time.time() - self._paused_elapsed
                self.is_paused = False
                self.is_playing = True

    def seek(self, ratio: float):
        if not self.current_file or self.duration <= 0:
            return
        ratio = max(0.0, min(0.99, ratio))
        if self.platform == "win32":
            target_ms = int(self.duration * 1000 * ratio)
            self._mci(f"seek fs_stream to {target_ms}")
            if self.is_playing:
                self._mci("play fs_stream")

    def set_volume(self, vol: int):
        self.volume = max(0, min(100, int(vol)))
        if self.platform == "win32" and self.current_file:
            self._mci(f"setaudio fs_stream volume to {self.volume * 10}")

    def get_position(self) -> float:
        if not self.current_file:
            return 0.0
        if self.platform == "win32":
            pos_str = self._mci("status fs_stream position")
            if pos_str.isdigit():
                return int(pos_str) / 1000.0
            return 0.0
        if self.is_paused:
            return self._paused_elapsed
        if self.is_playing:
            return max(0.0, time.time() - self._start_ts)
        return 0.0

    def has_finished(self) -> bool:
        if not self.current_file or not self.is_playing or self.is_paused:
            return False
        if self.platform == "win32":
            mode = self._mci("status fs_stream mode").lower()
            return mode == "stopped"
        if self.proc:
            return self.proc.poll() is not None
        return False


# =====================================================================
# SMOOTH ROUNDED CANVAS PRIMITIVES
# =====================================================================
def draw_rounded_rect(canvas: tk.Canvas, x1, y1, x2, y2, r, **kwargs):
    r = max(1, min(r, abs(x2 - x1) / 2, abs(y2 - y1) / 2))
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, **kwargs)


def fmt_time(seconds: float) -> str:
    s = max(0, int(seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


# =====================================================================
# FINDERSONG — EMO LIQUID GLASS + 10-MINUTE AUTO SLEEP MODE
# =====================================================================
class EmoLiquidGlassPlayer:
    SLEEP_TIMEOUT_SEC = 600  # 10 minutes (600 seconds) with no song playing

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("findersong")
        self.w, self.h = 1080, 680
        self.root.geometry(f"{self.w}x{self.h}")
        self.root.minsize(920, 580)

        # Emo Liquid Glass Tinted Palette
        self.void_bg = "#07060B"
        self.tint_sidebar = "#100B16"
        self.tint_topbar = "#140D1C"
        self.tint_card = "#120E1A"
        self.tint_lcd = "#0A0710"
        self.glass_rim = "#3B2647"
        self.specular = "#7E4B8B"
        self.emo_crimson = "#DC143C"
        self.emo_rose = "#9F1239"
        self.emo_violet = "#7C3AED"
        self.emo_silver = "#CBD5E1"
        self.text_white = "#F4F1F8"
        self.text_gray = "#9D8FB2"
        self.text_dim = "#5E5270"

        self.audio = NativeAudioEngine()
        self.queue = []
        self.current_idx = -1
        self.shuffle_on = False
        self.loop_on = False
        self.active_tab = "Library"
        self.peaks = [0.05] * 32
        self.caps = [0.07] * 32

        # Idle & Sleep Mode State
        self.idle_since = time.time()
        self.is_sleeping = False

        self._configure_native_os_chrome()
        self.canvas = tk.Canvas(self.root, bg=self.void_bg, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        self._bind_events()
        self._render_all()
        self._tick()

    def _configure_native_os_chrome(self):
        self.root.configure(bg=self.void_bg)
        try:
            self.root.attributes("-alpha", 0.94)
        except tk.TclError:
            pass

        if sys.platform == "win32":
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                pass
            try:
                self.root.update()
                hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4
                )
            except Exception:
                pass

    def _bind_events(self):
        self.canvas.bind("<Configure>", self._on_resize)
        self.canvas.bind("<Button-1>", self._wake_from_sleep, add="+")
        self.canvas.bind("<Motion>", self._on_user_activity, add="+")
        self.root.bind("<Key>", self._on_user_activity, add="+")
        self.root.bind("<space>", lambda e: self.toggle_play())
        self.root.bind("<Left>", lambda e: self._nudge_seek(-5.0))
        self.root.bind("<Right>", lambda e: self._nudge_seek(5.0))
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        mod = "Command" if sys.platform == "darwin" else "Control"
        self.root.bind(f"<{mod}-o>", lambda e: self.add_files())

    # -----------------------------------------------------------------
    # 10-MINUTE IDLE SLEEP MODE HANDLERS
    # -----------------------------------------------------------------
    def _on_user_activity(self, _=None):
        self.idle_since = time.time()
        if self.is_sleeping:
            self._wake_from_sleep()

    def _enter_sleep_mode(self):
        if self.is_sleeping:
            return
        self.is_sleeping = True
        try:
            self.root.attributes("-alpha", 0.80)
        except tk.TclError:
            pass
        self._render_sleep_overlay()

    def _wake_from_sleep(self, _=None):
        self.idle_since = time.time()
        if not self.is_sleeping:
            return
        self.is_sleeping = False
        try:
            self.root.attributes("-alpha", 0.94)
        except tk.TclError:
            pass
        self._render_all()

    def _render_sleep_overlay(self):
        self.canvas.delete("sleep_ui")
        w, h = self.w, self.h
        ui = "SF Pro Display" if sys.platform == "darwin" else "Segoe UI"
        mono = "Menlo" if sys.platform == "darwin" else "Consolas"

        # Dim smoked-glass veil over the entire workspace
        self.canvas.create_rectangle(
            0, 0, w, h, fill="#050408", stipple="gray50", outline="", tags="sleep_ui"
        )

        # Centered Nocturnal Sleep Pill Card
        cw, ch = 460, 170
        cx1, cy1 = (w - cw) / 2, (h - ch) / 2
        cx2, cy2 = cx1 + cw, cy1 + ch

        self._draw_tinted_glass(
            cx1, cy1, cx2, cy2, r=24, fill="#0D0914", rim=self.emo_violet, sheen=True, tags="sleep_ui"
        )
        self.canvas.create_text(
            w / 2, cy1 + 48, text="☾   NOCTURNAL SLEEP MODE",
            fill=self.emo_crimson, font=(mono, 11, "bold"), tags="sleep_ui"
        )
        self.canvas.create_text(
            w / 2, cy1 + 88, text="Idle for 10 minutes with no active stream.",
            fill=self.text_white, font=(ui, 11), tags="sleep_ui"
        )
        self.canvas.create_text(
            w / 2, cy1 + 124, text="Move mouse, click, or press any key to wake",
            fill=self.text_gray, font=(mono, 9), tags="sleep_ui"
        )

    def _on_resize(self, event):
        if event.width > 400 and event.height > 300:
            self.w, self.h = event.width, event.height
            self._render_all()
            if self.is_sleeping:
                self._render_sleep_overlay()

    def _draw_tinted_glass(self, x1, y1, x2, y2, r, fill, rim=None, sheen=True, tags=""):
        rim = rim or self.glass_rim
        draw_rounded_rect(
            self.canvas, x1, y1, x2, y2, r=r,
            fill=fill, outline=rim, width=1.4, tags=tags
        )
        if sheen and (x2 - x1) > r * 2:
            self.canvas.create_line(
                x1 + r, y1 + 1.5, x2 - r, y1 + 1.5,
                fill=self.specular, width=1.1, tags=tags
            )

    # -----------------------------------------------------------------
    # RENDERING THE EMO LIQUID GLASS TINTED INTERFACE
    # -----------------------------------------------------------------
    def _render_all(self):
        self.canvas.delete("all")
        w, h = self.w, self.h
        ui = "SF Pro Display" if sys.platform == "darwin" else "Segoe UI"
        mono = "Menlo" if sys.platform == "darwin" else "Consolas"

        # Ambient Emo Tinted Liquid Orbs
        self.canvas.create_oval(120, -40, 560, 340, fill="#2A0816", outline="")
        self.canvas.create_oval(w - 480, h - 380, w + 40, h + 60, fill="#1E0E36", outline="")
        self.canvas.create_oval(w // 2 - 220, 140, w // 2 + 220, 520, fill="#180A1E", outline="")

        # 1. Left Smoked-Glass Navigation Sidebar
        sb_w = 225
        self._draw_tinted_glass(14, 14, sb_w, h - 14, r=20, fill=self.tint_sidebar)

        self.canvas.create_text(
            30, 42, text="◈  findersong", anchor="w",
            fill=self.text_white, font=(ui, 15, "bold")
        )
        self.canvas.create_text(
            32, 64, text="NOCTURNAL GLASS EDITION", anchor="w",
            fill=self.emo_crimson, font=(mono, 8, "bold")
        )

        nav_items = [
            ("Listen Now", "✦"),
            ("Library", "♫"),
            ("Stream Inspector", "⌖"),
        ]
        for idx, (label, icon) in enumerate(nav_items):
            y1 = 94 + idx * 42
            y2 = y1 + 36
            is_active = (self.active_tab == label)
            tag = f"nav_{idx}"
            draw_rounded_rect(
                self.canvas, 24, y1, sb_w - 10, y2, r=12,
                fill=self.emo_crimson if is_active else "#181122",
                outline="#FF4D6D" if is_active else "#2C1E3B", width=1, tags=tag
            )
            self.canvas.create_text(
                38, (y1 + y2) / 2, text=f"{icon}   {label}", anchor="w",
                fill=self.text_white if is_active else self.text_gray,
                font=(ui, 10, "bold" if is_active else "normal"), tags=tag
            )
            self.canvas.tag_bind(tag, "<Enter>", lambda e: self.canvas.config(cursor="hand2"))
            self.canvas.tag_bind(tag, "<Leave>", lambda e: self.canvas.config(cursor=""))
            self.canvas.tag_bind(tag, "<Button-1>", lambda e, t=label: self._switch_tab(t))

        # Idle Sleep Countdown Pill inside Sidebar
        self.canvas.create_text(
            32, h - 172, text="SLEEP TIMER: 10:00 IDLE", anchor="w",
            fill=self.text_dim, font=(mono, 8, "bold"), tags="lbl_sleep_cd"
        )

        # Sidebar Queue Control Pills
        self._draw_button(24, h - 150, sb_w - 10, h - 114, "+  Add Tracks", "btn_add_files", self.add_files, accent=True)
        self._draw_button(24, h - 104, sb_w - 10, h - 68, "+  Load Folder", "btn_add_dir", self.add_folder)
        self._draw_button(24, h - 58, sb_w - 10, h - 24, "Clear Queue", "btn_clear", self.clear_queue)

        # 2. Top Tinted Glass Transport & LCD Deck
        main_x1 = sb_w + 14
        main_x2 = w - 14
        self._draw_tinted_glass(main_x1, 14, main_x2, 102, r=20, fill=self.tint_topbar)

        tx = main_x1 + 26
        self._draw_icon_btn(tx, 58, "⇄", "btn_shuf", self.toggle_shuffle, active=self.shuffle_on)
        self._draw_icon_btn(tx + 36, 58, "⏮", "btn_prev", self.prev_track)
        play_icon = "⏸" if self.audio.is_playing else "▶"
        self._draw_icon_btn(tx + 76, 58, play_icon, "btn_play_top", self.toggle_play, big=True)
        self._draw_icon_btn(tx + 116, 58, "⏭", "btn_next", self.next_track)
        self._draw_icon_btn(tx + 152, 58, "↻", "btn_loop", self.toggle_loop, active=self.loop_on)

        # Center Smoked-Glass LCD Now-Playing Pill
        lcd_x1 = main_x1 + 204
        lcd_x2 = main_x2 - 154
        self._draw_tinted_glass(
            lcd_x1, 22, lcd_x2, 94, r=15,
            fill=self.tint_lcd, rim="#4B2846", sheen=True
        )

        draw_rounded_rect(
            self.canvas, lcd_x1 + 9, 30, lcd_x1 + 61, 86, r=12,
            fill="#2B0918", outline=self.emo_crimson, width=1.3
        )
        self.canvas.create_text(
            lcd_x1 + 35, 58, text="✧", fill=self.emo_crimson, font=(ui, 20, "bold")
        )

        cur = self.queue[self.current_idx] if 0 <= self.current_idx < len(self.queue) else None
        title_str = cur["title"] if cur else "No Stream Active"
        sub_str = (
            f"{cur['artist']}  •  {cur['bitrate']}  •  {cur['sample_rate']}"
            if cur else f"Emo Liquid Glass  •  {sys.platform.upper()} ({self.audio.backend_name()})"
        )
        if len(title_str) > 36:
            title_str = title_str[:33] + "..."
        if len(sub_str) > 46:
            sub_str = sub_str[:43] + "..."

        self.canvas.create_text(
            lcd_x1 + 74, 41, text=title_str, anchor="w",
            fill=self.text_white, font=(ui, 11, "bold"), tags="lcd_title"
        )
        self.canvas.create_text(
            lcd_x1 + 74, 60, text=sub_str, anchor="w",
            fill=self.text_gray, font=(ui, 9), tags="lcd_sub"
        )

        # Interactive Scrubber Bar
        self.scrub_x1 = lcd_x1 + 112
        self.scrub_x2 = lcd_x2 - 52
        self.scrub_y = 79
        self.canvas.create_text(
            lcd_x1 + 74, self.scrub_y, text="00:00", anchor="w",
            fill=self.text_dim, font=(mono, 8), tags="lbl_elapsed"
        )
        self.canvas.create_text(
            lcd_x2 - 12, self.scrub_y, text="-00:00", anchor="e",
            fill=self.text_dim, font=(mono, 8), tags="lbl_remain"
        )
        self.canvas.create_rectangle(
            self.scrub_x1, self.scrub_y - 8, self.scrub_x2, self.scrub_y + 8,
            fill="", outline="", tags="scrub_zone"
        )
        self.canvas.tag_bind("scrub_zone", "<Button-1>", self._on_scrub_click)
        self.canvas.tag_bind("scrub_zone", "<Enter>", lambda e: self.canvas.config(cursor="hand2"))
        self.canvas.tag_bind("scrub_zone", "<Leave>", lambda e: self.canvas.config(cursor=""))

        # Right-Side Volume Slider
        self.vol_x1 = main_x2 - 114
        self.vol_x2 = main_x2 - 22
        self.vol_y = 58
        self.canvas.create_text(self.vol_x1 - 16, self.vol_y, text="VOL", fill=self.text_gray, font=(mono, 8, "bold"))
        self.canvas.create_rectangle(
            self.vol_x1, self.vol_y - 10, self.vol_x2, self.vol_y + 10,
            fill="", outline="", tags="vol_zone"
        )
        self.canvas.tag_bind("vol_zone", "<Button-1>", self._on_vol_drag)
        self.canvas.tag_bind("vol_zone", "<B1-Motion>", self._on_vol_drag)
        self._draw_volume_bar()

        # 3. Main Content Deck
        if self.active_tab == "Stream Inspector":
            self._render_inspector_view(main_x1, 116, main_x2, h - 180, ui, mono)
        else:
            self._render_queue_view(main_x1, 116, main_x2, h - 180, ui, mono)

        # 4. Bottom Smoked-Glass 32-Band Equalizer Deck
        vis_y1 = h - 166
        vis_y2 = h - 14
        self._draw_tinted_glass(main_x1, vis_y1, main_x2, vis_y2, r=20, fill=self.tint_card)
        self.vis_bounds = (main_x1 + 22, vis_y1 + 18, main_x2 - 22, vis_y2 - 16)

    def _render_queue_view(self, x1, y1, x2, y2, ui, mono):
        self._draw_tinted_glass(x1, y1, x2, y2, r=20, fill=self.tint_card)
        self.canvas.create_text(
            x1 + 22, y1 + 24, text="Up Next  •  Shadow Queue", anchor="w",
            fill=self.text_white, font=(ui, 13, "bold")
        )
        self.canvas.create_text(
            x2 - 22, y1 + 24, text=f"{len(self.queue)} tracks", anchor="e",
            fill=self.text_gray, font=(mono, 9)
        )

        hdr_y = y1 + 52
        self.canvas.create_text(x1 + 24, hdr_y, text="#", anchor="w", fill=self.text_dim, font=(ui, 9, "bold"))
        self.canvas.create_text(x1 + 56, hdr_y, text="TITLE", anchor="w", fill=self.text_dim, font=(ui, 9, "bold"))
        self.canvas.create_text(x1 + 370, hdr_y, text="ARTIST", anchor="w", fill=self.text_dim, font=(ui, 9, "bold"))
        self.canvas.create_text(x1 + 550, hdr_y, text="STREAM", anchor="w", fill=self.text_dim, font=(ui, 9, "bold"))
        self.canvas.create_text(x2 - 24, hdr_y, text="TIME", anchor="e", fill=self.text_dim, font=(ui, 9, "bold"))
        self.canvas.create_line(x1 + 18, hdr_y + 12, x2 - 18, hdr_y + 12, fill="#2A1D38", width=1)

        if not self.queue:
            self.canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2 + 16,
                text="Queue is empty.\nClick '+ Add Tracks' or '+ Load Folder' on the left to load audio.",
                justify="center", fill=self.text_gray, font=(ui, 11)
            )
            return

        max_rows = max(4, int((y2 - hdr_y - 26) // 38))
        start_idx = max(0, self.current_idx - 2) if self.current_idx >= max_rows else 0
        visible = self.queue[start_idx : start_idx + max_rows]

        for row_i, item in enumerate(visible):
            real_idx = start_idx + row_i
            ry1 = hdr_y + 20 + row_i * 38
            ry2 = ry1 + 34
            is_cur = (real_idx == self.current_idx)
            rtag = f"qrow_{real_idx}"

            draw_rounded_rect(
                self.canvas, x1 + 14, ry1, x2 - 14, ry2, r=10,
                fill="#290D1B" if is_cur else "#161021",
                outline=self.emo_crimson if is_cur else "#231930", width=1, tags=rtag
            )
            mid_y = (ry1 + ry2) / 2
            num_txt = "▶" if is_cur else f"{real_idx + 1}"
            t_txt = item["title"][:32] + ("..." if len(item["title"]) > 32 else "")
            a_txt = item["artist"][:20] + ("..." if len(item["artist"]) > 20 else "")

            self.canvas.create_text(
                x1 + 24, mid_y, text=num_txt, anchor="w",
                fill=self.emo_crimson if is_cur else self.text_dim, font=(mono, 9, "bold"), tags=rtag
            )
            self.canvas.create_text(
                x1 + 56, mid_y, text=t_txt, anchor="w",
                fill=self.text_white if is_cur else self.emo_silver, font=(ui, 10, "bold" if is_cur else "normal"), tags=rtag
            )
            self.canvas.create_text(
                x1 + 370, mid_y, text=a_txt, anchor="w",
                fill=self.text_gray, font=(ui, 10), tags=rtag
            )
            self.canvas.create_text(
                x1 + 550, mid_y, text=item["bitrate"], anchor="w",
                fill=self.emo_violet, font=(mono, 9), tags=rtag
            )
            self.canvas.create_text(
                x2 - 24, mid_y, text=fmt_time(item["duration"]), anchor="e",
                fill=self.text_gray, font=(mono, 9), tags=rtag
            )

            self.canvas.tag_bind(rtag, "<Enter>", lambda e: self.canvas.config(cursor="hand2"))
            self.canvas.tag_bind(rtag, "<Leave>", lambda e: self.canvas.config(cursor=""))
            self.canvas.tag_bind(rtag, "<Button-1>", lambda e, idx=real_idx: self.play_index(idx))

    def _render_inspector_view(self, x1, y1, x2, y2, ui, mono):
        self._draw_tinted_glass(x1, y1, x2, y2, r=20, fill=self.tint_card)
        self.canvas.create_text(
            x1 + 22, y1 + 24, text="Real-Time Binary Stream Telemetry", anchor="w",
            fill=self.text_white, font=(ui, 13, "bold")
        )
        cur = self.queue[self.current_idx] if 0 <= self.current_idx < len(self.queue) else None
        if not cur:
            self.canvas.create_text(
                (x1 + x2) / 2, (y1 + y2) / 2,
                text="Load and play a track to inspect frame headers and telemetry.",
                fill=self.text_gray, font=(ui, 11)
            )
            return

        rows = [
            ("Title / ID3v1", cur["title"]),
            ("Artist / ID3v1", cur["artist"]),
            ("Container & Codec", f"{cur['format']}  ({cur['bitrate']})"),
            ("Sample Rate & Mode", f"{cur['sample_rate']}  •  {cur['channels']}"),
            ("Payload Size", f"{cur['size_mb']:.2f} MB"),
            ("Native OS Engine", f"{sys.platform.upper()}  •  {self.audio.backend_name()}"),
            ("Source Path", cur["path"]),
        ]
        for idx, (k, v) in enumerate(rows):
            ry = y1 + 62 + idx * 36
            self.canvas.create_text(x1 + 26, ry, text=k, anchor="w", fill=self.text_gray, font=(ui, 10, "bold"))
            val_short = v if len(v) < 60 else "..." + v[-57:]
            self.canvas.create_text(x1 + 220, ry, text=val_short, anchor="w", fill=self.emo_crimson, font=(mono, 10))

    def _draw_button(self, x1, y1, x2, y2, text, tag, cmd, accent=False):
        bg = self.emo_crimson if accent else "#1A1226"
        hov = "#F43F5E" if accent else "#291C3B"
        rim = "#FF758F" if accent else "#3A2752"
        ui = "SF Pro Display" if sys.platform == "darwin" else "Segoe UI"
        rid = draw_rounded_rect(self.canvas, x1, y1, x2, y2, r=12, fill=bg, outline=rim, width=1, tags=tag)
        self.canvas.create_text(
            (x1 + x2) / 2, (y1 + y2) / 2, text=text,
            fill=self.text_white, font=(ui, 10, "bold"), tags=tag
        )
        self.canvas.tag_bind(tag, "<Enter>", lambda e: (self.canvas.itemconfig(rid, fill=hov), self.canvas.config(cursor="hand2")))
        self.canvas.tag_bind(tag, "<Leave>", lambda e: (self.canvas.itemconfig(rid, fill=bg), self.canvas.config(cursor="")))
        self.canvas.tag_bind(tag, "<Button-1>", lambda e: cmd())

    def _draw_icon_btn(self, cx, cy, glyph, tag, cmd, big=False, active=False):
        r = 18 if big else 14
        bg = self.emo_crimson if big else ("#361224" if active else "#1B1326")
        rim = "#FF758F" if (big or active) else "#3B2647"
        fg = self.text_white if (big or active) else self.text_gray
        ui = "SF Pro Display" if sys.platform == "darwin" else "Segoe UI"
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=bg, outline=rim, width=1, tags=tag)
        self.canvas.create_text(cx, cy, text=glyph, fill=fg, font=(ui, 12 if big else 10, "bold"), tags=tag)
        self.canvas.tag_bind(tag, "<Enter>", lambda e: self.canvas.config(cursor="hand2"))
        self.canvas.tag_bind(tag, "<Leave>", lambda e: self.canvas.config(cursor=""))
        self.canvas.tag_bind(tag, "<Button-1>", lambda e: cmd())

    def _draw_volume_bar(self):
        self.canvas.delete("vol_gfx")
        draw_rounded_rect(
            self.canvas, self.vol_x1, self.vol_y - 3, self.vol_x2, self.vol_y + 3, r=3,
            fill="#241833", outline="", tags="vol_gfx"
        )
        fill_x = self.vol_x1 + (self.vol_x2 - self.vol_x1) * (self.audio.volume / 100.0)
        draw_rounded_rect(
            self.canvas, self.vol_x1, self.vol_y - 3, max(self.vol_x1 + 4, fill_x), self.vol_y + 3, r=3,
            fill=self.emo_crimson, outline="", tags="vol_gfx"
        )
        self.canvas.create_oval(
            fill_x - 6, self.vol_y - 6, fill_x + 6, self.vol_y + 6,
            fill=self.text_white, outline=self.emo_crimson, width=1.5, tags="vol_gfx"
        )

    # -----------------------------------------------------------------
    # ACTIONS & PLAYBACK LOGIC
    # -----------------------------------------------------------------
    def _switch_tab(self, tab_name: str):
        self._wake_from_sleep()
        self.active_tab = tab_name
        self._render_all()

    def add_files(self):
        self._wake_from_sleep()
        paths = filedialog.askopenfilenames(
            title="Add Tracks to findersong",
            filetypes=[("Audio Files", "*.mp3 *.wav *.flac *.ogg *.m4a *.mid"), ("All Files", "*.*")]
        )
        if not paths:
            return
        was_empty = len(self.queue) == 0
        for p in paths:
            info = inspect_audio_file(p)
            info["path"] = p
            self.queue.append(info)
        if was_empty and self.queue:
            self.play_index(0)
        else:
            self._render_all()

    def add_folder(self):
        self._wake_from_sleep()
        folder = filedialog.askdirectory(title="Select Music Folder")
        if not folder:
            return
        exts = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".mid"}
        was_empty = len(self.queue) == 0
        for name in sorted(os.listdir(folder)):
            if os.path.splitext(name)[1].lower() in exts:
                full = os.path.join(folder, name)
                info = inspect_audio_file(full)
                info["path"] = full
                self.queue.append(info)
        if was_empty and self.queue:
            self.play_index(0)
        else:
            self._render_all()

    def clear_queue(self):
        self._wake_from_sleep()
        self.audio.stop()
        self.queue.clear()
        self.current_idx = -1
        self._render_all()

    def play_index(self, idx: int):
        self._wake_from_sleep()
        if not (0 <= idx < len(self.queue)):
            return
        self.current_idx = idx
        track = self.queue[idx]
        self.audio.play(track["path"], duration_hint=track["duration"])
        if self.audio.duration > 0:
            track["duration"] = self.audio.duration
        self._render_all()

    def toggle_play(self):
        self._wake_from_sleep()
        if not self.queue:
            self.add_files()
            return
        if self.current_idx < 0:
            self.play_index(0)
            return
        self.audio.toggle_pause()
        self._render_all()

    def next_track(self):
        self._wake_from_sleep()
        if not self.queue:
            return
        if self.shuffle_on and len(self.queue) > 1:
            choices = [i for i in range(len(self.queue)) if i != self.current_idx]
            self.play_index(random.choice(choices))
        else:
            nxt = self.current_idx + 1
            if nxt < len(self.queue):
                self.play_index(nxt)
            elif self.loop_on:
                self.play_index(0)
            else:
                self.audio.stop()
                self._render_all()

    def prev_track(self):
        self._wake_from_sleep()
        if not self.queue:
            return
        if self.audio.get_position() > 3.0:
            self.play_index(self.current_idx)
        else:
            prv = max(0, self.current_idx - 1)
            self.play_index(prv)

    def toggle_shuffle(self):
        self._wake_from_sleep()
        self.shuffle_on = not self.shuffle_on
        self._render_all()

    def toggle_loop(self):
        self._wake_from_sleep()
        self.loop_on = not self.loop_on
        self._render_all()

    def _on_scrub_click(self, event):
        self._wake_from_sleep()
        if self.scrub_x2 > self.scrub_x1:
            ratio = (event.x - self.scrub_x1) / float(self.scrub_x2 - self.scrub_x1)
            self.audio.seek(ratio)

    def _nudge_seek(self, delta_sec: float):
        self._wake_from_sleep()
        if self.audio.duration > 0:
            cur = self.audio.get_position()
            self.audio.seek((cur + delta_sec) / self.audio.duration)

    def _on_vol_drag(self, event):
        self._wake_from_sleep()
        if self.vol_x2 > self.vol_x1:
            pct = ((event.x - self.vol_x1) / float(self.vol_x2 - self.vol_x1)) * 100
            self.audio.set_volume(int(pct))
            self._draw_volume_bar()

    def on_close(self):
        self.audio.stop()
        self.root.destroy()

    # -----------------------------------------------------------------
    # MAIN TICK (AUTO-ADVANCE + 10-MIN SLEEP CHECK + LIQUID EQUALIZER)
    # -----------------------------------------------------------------
    def _tick(self):
        # 1. Check if song ended
        if self.audio.has_finished():
            self.next_track()

        # 2. Reset idle timer while actively playing a song
        if self.audio.is_playing:
            self.idle_since = time.time()
            if self.is_sleeping:
                self._wake_from_sleep()
        else:
            idle_elapsed = time.time() - self.idle_since
            rem_sleep = max(0, self.SLEEP_TIMEOUT_SEC - idle_elapsed)
            if not self.is_sleeping:
                self.canvas.itemconfig("lbl_sleep_cd", text=f"SLEEP IN: {fmt_time(rem_sleep)} IDLE")
                if idle_elapsed >= self.SLEEP_TIMEOUT_SEC:
                    self._enter_sleep_mode()
                    self.root.after(1000, self._tick)
                    return
            else:
                # Low-power 1 FPS loop while sleeping
                self.root.after(1000, self._tick)
                return

        if self.audio.is_playing:
            self.canvas.itemconfig("lbl_sleep_cd", text="SLEEP TIMER: ARMED (10M)")

        # 3. Update LCD scrubber bar & timestamps
        self.canvas.delete("scrub_gfx")
        draw_rounded_rect(
            self.canvas, self.scrub_x1, self.scrub_y - 2.5, self.scrub_x2, self.scrub_y + 2.5, r=2.5,
            fill="#241833", outline="", tags="scrub_gfx"
        )
        pos = self.audio.get_position()
        dur = self.audio.duration
        ratio = min(1.0, pos / dur) if dur > 0 else 0.0
        fill_x = self.scrub_x1 + (self.scrub_x2 - self.scrub_x1) * ratio

        if ratio > 0:
            draw_rounded_rect(
                self.canvas, self.scrub_x1, self.scrub_y - 2.5, max(self.scrub_x1 + 4, fill_x), self.scrub_y + 2.5, r=2.5,
                fill=self.emo_crimson, outline="", tags="scrub_gfx"
            )
        self.canvas.itemconfig("lbl_elapsed", text=fmt_time(pos))
        self.canvas.itemconfig("lbl_remain", text=f"-{fmt_time(max(0.0, dur - pos))}")

        # 4. Animate 32-Band Emo Liquid Glass Equalizer
        self.canvas.delete("eq")
        left, top, right, bottom = self.vis_bounds
        num_bars = 32
        gap = 7
        bar_w = ((right - left) - gap * (num_bars - 1)) / num_bars

        for i in range(num_bars):
            target = random.uniform(0.14, 0.94) if self.audio.is_playing else 0.04
            self.peaks[i] += (target - self.peaks[i]) * 0.28
            if self.peaks[i] > self.caps[i]:
                self.caps[i] = self.peaks[i]
            else:
                self.caps[i] = max(0.05, self.caps[i] - 0.014)

            bh = max(8, (bottom - top) * self.peaks[i])
            bx1 = left + i * (bar_w + gap)
            by1 = bottom - bh
            bx2 = bx1 + bar_w

            col = self.emo_crimson if i < 11 else (self.emo_rose if i < 22 else self.emo_violet)
            draw_rounded_rect(self.canvas, bx1, by1, bx2, bottom, r=bar_w / 2, fill=col, outline="", tags="eq")

            cap_y = bottom - ((bottom - top) * self.caps[i]) - 6
            draw_rounded_rect(
                self.canvas, bx1, max(top, cap_y), bx2, max(top + 4, cap_y + 4), r=2,
                fill=self.emo_silver, outline="", tags="eq"
            )

        self.root.after(33, self._tick)


if __name__ == "__main__":
    root = tk.Tk()
    app = EmoLiquidGlassPlayer(root)
    root.mainloop()
