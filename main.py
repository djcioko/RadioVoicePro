#!/usr/bin/env python3
"""
RadioVoicePro - Professional Live Voice Processor + 8-Pad Sampler
for DJ / Radio / Podcast with Allen & Heath mixers and ASIO.
"""

import os
import sys
import json
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import customtkinter as ctk
from tkinter import filedialog, messagebox
import numpy as np

from core.audio_engine import AudioEngine
from core.key_mapper import KeyMapper

DATA_DIR = ROOT / "data"
PRESETS_FILE = ROOT / "presets" / "voice_presets.json"
CONFIG_FILE = DATA_DIR / "last_setup.json"
DATA_DIR.mkdir(exist_ok=True)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")


class RadioVoicePro(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("RadioVoicePro - Broadcast Voice + 8-Pad Sampler")
        self.geometry("1280x820")
        self.minsize(1100, 700)

        self.engine = AudioEngine(sample_rate=48000, blocksize=256)
        self.keys = KeyMapper()
        self.presets = {}
        self.current_preset = "Radio Clean"
        self._load_presets()

        self._build_ui()
        self._bind_keys()
        self._load_last_setup()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(50, self._update_meters)

    def _load_presets(self):
        try:
            with open(PRESETS_FILE, "r", encoding="utf-8") as f:
                self.presets = json.load(f)
        except Exception:
            self.presets = {}

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, height=56, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(header, text="RadioVoicePro", font=ctk.CTkFont(size=22, weight="bold")).grid(row=0, column=0, padx=16, pady=10)

        self.status_label = ctk.CTkLabel(header, text="STOPPED", text_color="#ff5555")
        self.status_label.grid(row=0, column=1, sticky="e", padx=8)

        self.btn_start = ctk.CTkButton(header, text="START ENGINE", width=140, fg_color="#1a7a3a", hover_color="#14632e", command=self._toggle_engine)
        self.btn_start.grid(row=0, column=2, padx=12, pady=10)

        self.tabs = ctk.CTkTabview(self)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=10, pady=8)

        self.tab_voice = self.tabs.add("Voice Chain")
        self.tab_pads = self.tabs.add("Sampler / Pads")
        self.tab_settings = self.tabs.add("Settings & Keys")

        self._build_voice_tab()
        self._build_pads_tab()
        self._build_settings_tab()

        footer = ctk.CTkFrame(self, height=48, corner_radius=0)
        footer.grid(row=2, column=0, sticky="ew")
        footer.grid_columnconfigure((1, 3), weight=1)

        ctk.CTkLabel(footer, text="IN").grid(row=0, column=0, padx=(12, 4))
        self.meter_in = ctk.CTkProgressBar(footer, width=200, height=14)
        self.meter_in.grid(row=0, column=1, sticky="w", pady=12)
        self.meter_in.set(0)

        ctk.CTkLabel(footer, text="OUT").grid(row=0, column=2, padx=(16, 4))
        self.meter_out = ctk.CTkProgressBar(footer, width=200, height=14, progress_color="#3a9a5a")
        self.meter_out.grid(row=0, column=3, sticky="w", pady=12)
        self.meter_out.set(0)

        self.bpm_label = ctk.CTkLabel(footer, text="BPM 128")
        self.bpm_label.grid(row=0, column=4, padx=16)

    def _build_voice_tab(self):
        tab = self.tab_voice
        tab.grid_columnconfigure(1, weight=1)

        left = ctk.CTkFrame(tab, width=240)
        left.grid(row=0, column=0, sticky="ns", padx=(0, 10), pady=8)
        left.grid_propagate(False)

        ctk.CTkLabel(left, text="PRESETS", font=ctk.CTkFont(weight="bold")).pack(pady=(12, 6))

        self.preset_var = ctk.StringVar(value=self.current_preset)
        for name in self.presets.keys():
            btn = ctk.CTkButton(left, text=name, width=200, height=36, command=lambda n=name: self._apply_preset(n))
            btn.pack(pady=4, padx=12)

        ctk.CTkLabel(left, text="------------").pack(pady=8)

        self.voice_bypass = ctk.CTkSwitch(left, text="Voice Processing", command=self._toggle_voice)
        self.voice_bypass.select()
        self.voice_bypass.pack(pady=6)

        self.voice_vol_slider = ctk.CTkSlider(left, from_=0, to=1.5, number_of_steps=30, command=self._on_voice_vol)
        self.voice_vol_slider.set(1.0)
        self.voice_vol_slider.pack(pady=4, padx=12)
        ctk.CTkLabel(left, text="Voice Volume").pack()

        right = ctk.CTkFrame(tab)
        right.grid(row=0, column=1, sticky="nsew", pady=8)
        tab.grid_rowconfigure(0, weight=1)

        self.preset_desc = ctk.CTkLabel(right, text="Select a preset", font=ctk.CTkFont(size=14), wraplength=500, justify="left")
        self.preset_desc.pack(anchor="w", padx=16, pady=12)

        grid = ctk.CTkFrame(right, fg_color="transparent")
        grid.pack(fill="x", padx=12, pady=8)

        self.param_sliders = {}
        quick = [
            ("highpass_hz", "High-Pass Hz", 40, 160),
            ("eq_presence_gain", "Presence dB", -3, 6),
            ("comp1_ratio", "Comp Ratio", 1.5, 8),
            ("makeup_gain", "Makeup dB", 0, 8),
            ("limiter_threshold", "Limiter dB", -6, 0),
        ]
        for i, (key, label, lo, hi) in enumerate(quick):
            f = ctk.CTkFrame(grid, fg_color="transparent")
            f.grid(row=i // 3, column=i % 3, padx=10, pady=8, sticky="ew")
            ctk.CTkLabel(f, text=label).pack()
            s = ctk.CTkSlider(f, from_=lo, to=hi, width=160, command=lambda v, k=key: self._on_param(k, v))
            s.pack()
            self.param_sliders[key] = s

        if self.presets:
            self._apply_preset(list(self.presets.keys())[0])

    def _apply_preset(self, name: str):
        if name not in self.presets:
            return
        self.current_preset = name
        p = self.presets[name]
        self.engine.voice.load_preset(p)
        self.preset_desc.configure(text=f"{name}\n{p.get('description', '')}")
        for key, slider in self.param_sliders.items():
            if key in p:
                slider.set(p[key])

    def _toggle_voice(self):
        self.engine.voice.set_enabled(self.voice_bypass.get() == 1)

    def _on_voice_vol(self, v):
        self.engine.voice_volume = float(v)

    def _on_param(self, key, value):
        self.engine.voice.update_param(key, float(value))

    def _build_pads_tab(self):
        tab = self.tab_pads
        tab.grid_columnconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(tab)
        top.grid(row=0, column=0, sticky="ew", pady=(8, 4), padx=4)

        self.btn_rec = ctk.CTkButton(top, text="REC", width=100, height=40, fg_color="#8b1a1a", hover_color="#6b1212", command=self._toggle_rec)
        self.btn_rec.pack(side="left", padx=8, pady=8)

        self.btn_stop_all = ctk.CTkButton(top, text="STOP ALL", width=90, height=40, command=self._stop_all_pads)
        self.btn_stop_all.pack(side="left", padx=4)

        ctk.CTkLabel(top, text="Bars:").pack(side="left", padx=(16, 4))
        self.bars_var = ctk.StringVar(value="4")
        bars_menu = ctk.CTkOptionMenu(top, values=["2", "4", "8", "16"], variable=self.bars_var, width=70, command=self._on_bars)
        bars_menu.pack(side="left")

        ctk.CTkLabel(top, text="BPM:").pack(side="left", padx=(12, 4))
        self.bpm_entry = ctk.CTkEntry(top, width=60)
        self.bpm_entry.insert(0, "128")
        self.bpm_entry.pack(side="left")
        self.bpm_entry.bind("<Return>", self._on_bpm)

        self.autoplay_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(top, text="Auto-Play after REC", variable=self.autoplay_var, command=self._on_autoplay).pack(side="left", padx=16)

        pads_frame = ctk.CTkFrame(tab, fg_color="transparent")
        pads_frame.grid(row=1, column=0, sticky="nsew", padx=4, pady=4)
        for c in range(4):
            pads_frame.grid_columnconfigure(c, weight=1)
        for r in range(2):
            pads_frame.grid_rowconfigure(r, weight=1)

        self.pad_widgets = []
        for i in range(8):
            r, c = divmod(i, 4)
            frame = ctk.CTkFrame(pads_frame, corner_radius=10)
            frame.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")

            name_var = ctk.StringVar(value=f"Pad {i+1}")
            name_entry = ctk.CTkEntry(frame, textvariable=name_var, width=100)
            name_entry.pack(pady=(8, 2))
            name_entry.bind("<FocusOut>", lambda e, idx=i, v=name_var: self._rename_pad(idx, v.get()))

            status = ctk.CTkLabel(frame, text="EMPTY", text_color="#666")
            status.pack()

            btn_play = ctk.CTkButton(frame, text="PLAY", width=90, height=32, command=lambda idx=i: self._trigger_pad(idx))
            btn_play.pack(pady=4)

            btn_row = ctk.CTkFrame(frame, fg_color="transparent")
            btn_row.pack(pady=2)
            ctk.CTkButton(btn_row, text="LOAD", width=55, height=26, command=lambda idx=i: self._load_file_pad(idx)).pack(side="left", padx=2)
            ctk.CTkButton(btn_row, text="X", width=30, height=26, fg_color="#5a1a1a", command=lambda idx=i: self._clear_pad(idx)).pack(side="left", padx=2)

            key_label = ctk.CTkLabel(frame, text=f"Key: {i+1}", text_color="#888", font=ctk.CTkFont(size=11))
            key_label.pack(pady=(2, 6))

            self.pad_widgets.append({"frame": frame, "name_var": name_var, "status": status, "btn_play": btn_play, "key_label": key_label})

        fx = ctk.CTkFrame(tab)
        fx.grid(row=2, column=0, sticky="ew", padx=4, pady=8)

        ctk.CTkLabel(fx, text="PAD BUS FX", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=10)

        self.delay_sw = ctk.CTkSwitch(fx, text="Delay", command=self._update_pad_fx)
        self.delay_sw.pack(side="left", padx=6)
        self.reverb_sw = ctk.CTkSwitch(fx, text="Reverb", command=self._update_pad_fx)
        self.reverb_sw.pack(side="left", padx=6)

        ctk.CTkLabel(fx, text="Pad Master").pack(side="left", padx=(16, 4))
        self.pad_master = ctk.CTkSlider(fx, from_=0, to=1.2, width=120, command=self._on_pad_master)
        self.pad_master.set(0.9)
        self.pad_master.pack(side="left")

    def _toggle_rec(self):
        if self.engine.sampler.is_recording:
            pad_idx = self.engine.sampler.stop_recording()
            self.btn_rec.configure(text="REC", fg_color="#8b1a1a")
            if pad_idx is not None:
                self._refresh_pad_ui(pad_idx)
        else:
            self.engine.sampler.bpm = float(self.bpm_entry.get() or 128)
            self.engine.sampler.bars = int(self.bars_var.get())
            self.engine.sampler.auto_play = self.autoplay_var.get()
            self.engine.sampler.start_recording()
            self.btn_rec.configure(text="STOP REC", fg_color="#c43c3c")

    def _stop_all_pads(self):
        self.engine.sampler.stop_all()
        for i in range(8):
            self._refresh_pad_ui(i)

    def _trigger_pad(self, idx):
        self.engine.sampler.trigger_pad(idx)
        self._refresh_pad_ui(idx)

    def _clear_pad(self, idx):
        self.engine.sampler.clear_pad(idx)
        self._refresh_pad_ui(idx)

    def _load_file_pad(self, idx):
        path = filedialog.askopenfilename(filetypes=[("Audio", "*.wav *.mp3 *.flac *.ogg"), ("All", "*.*")])
        if path:
            ok = self.engine.sampler.load_file_to_pad(idx, path)
            if ok:
                self._refresh_pad_ui(idx)
            else:
                messagebox.showerror("Error", "Could not load file")

    def _rename_pad(self, idx, name):
        self.engine.sampler.pads[idx].name = name

    def _refresh_pad_ui(self, idx):
        pad = self.engine.sampler.pads[idx]
        w = self.pad_widgets[idx]
        w["name_var"].set(pad.name)
        if pad.audio is not None:
            status = "PLAYING" if pad.is_playing else "LOADED"
            color = "#3a9a5a" if pad.is_playing else "#4a7aaa"
            w["status"].configure(text=status, text_color=color)
            w["frame"].configure(border_width=2, border_color=color)
        else:
            w["status"].configure(text="EMPTY", text_color="#666")
            w["frame"].configure(border_width=0)
        key = self.keys.get_key_for_action(f"pad_{idx}")
        w["key_label"].configure(text=f"Key: {key or '-'}")

    def _on_bars(self, v):
        self.engine.sampler.set_bars(int(v))

    def _on_bpm(self, event=None):
        try:
            bpm = float(self.bpm_entry.get())
            self.engine.sampler.set_bpm(bpm)
            self.bpm_label.configure(text=f"BPM {int(bpm)}")
        except ValueError:
            pass

    def _on_autoplay(self):
        self.engine.sampler.auto_play = self.autoplay_var.get()

    def _update_pad_fx(self):
        self.engine.sampler.update_fx(delay_enabled=bool(self.delay_sw.get()), reverb_enabled=bool(self.reverb_sw.get()))

    def _on_pad_master(self, v):
        self.engine.sampler.master_volume = float(v)
        self.engine.sampler.update_fx(master_volume=float(v))

    def _build_settings_tab(self):
        tab = self.tab_settings
        tab.grid_columnconfigure((0, 1), weight=1)

        dev_frame = ctk.CTkFrame(tab)
        dev_frame.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

        ctk.CTkLabel(dev_frame, text="AUDIO DEVICES", font=ctk.CTkFont(weight="bold")).pack(pady=8)

        devices = AudioEngine.list_devices()
        in_names = [f"[{d['index']}] {d['name']} ({d['hostapi']})" for d in devices if d["max_input_channels"] > 0]
        out_names = [f"[{d['index']}] {d['name']} ({d['hostapi']})" for d in devices if d["max_output_channels"] > 0]
        self._dev_map = {f"[{d['index']}] {d['name']} ({d['hostapi']})": d["index"] for d in devices}

        ctk.CTkLabel(dev_frame, text="Input (Mic / Mixer USB)").pack(anchor="w", padx=12)
        self.in_menu = ctk.CTkOptionMenu(dev_frame, values=in_names or ["None"], width=320)
        self.in_menu.pack(padx=12, pady=4)

        ctk.CTkLabel(dev_frame, text="Output (Speakers / Monitor)").pack(anchor="w", padx=12, pady=(8, 0))
        self.out_menu = ctk.CTkOptionMenu(dev_frame, values=out_names or ["None"], width=320)
        self.out_menu.pack(padx=12, pady=4)

        ctk.CTkButton(dev_frame, text="Apply Devices", command=self._apply_devices).pack(pady=12)

        ctk.CTkLabel(dev_frame, text="Tip: For Allen & Heath + low latency\nselect ASIO4ALL or the mixer ASIO driver.", font=ctk.CTkFont(size=12), text_color="#888").pack(pady=8)

        key_frame = ctk.CTkFrame(tab)
        key_frame.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)

        ctk.CTkLabel(key_frame, text="KEY MAPPING", font=ctk.CTkFont(weight="bold")).pack(pady=8)

        self.key_labels = {}
        actions = [("rec", "REC"), ("stop_all", "STOP ALL")] + [(f"pad_{i}", f"PAD {i+1}") for i in range(8)]

        for action, label in actions:
            row = ctk.CTkFrame(key_frame, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=3)
            ctk.CTkLabel(row, text=label, width=80, anchor="w").pack(side="left")
            kl = ctk.CTkLabel(row, text=self.keys.get_key_for_action(action) or "-", width=50)
            kl.pack(side="left", padx=8)
            self.key_labels[action] = kl
            ctk.CTkButton(row, text="Set Key", width=70, height=26, command=lambda a=action: self._start_key_capture(a)).pack(side="left")

        save_frame = ctk.CTkFrame(tab)
        save_frame.grid(row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=8)

        ctk.CTkButton(save_frame, text="Save Setup Now", width=160, command=self._save_setup).pack(side="left", padx=12, pady=10)
        ctk.CTkLabel(save_frame, text="Setup is also auto-saved on exit.", text_color="#888").pack(side="left")

    def _apply_devices(self):
        in_name = self.in_menu.get()
        out_name = self.out_menu.get()
        in_idx = self._dev_map.get(in_name)
        out_idx = self._dev_map.get(out_name)
        was_running = self.engine.running
        if was_running:
            self.engine.stop()
        self.engine.set_devices(in_idx, out_idx)
        if was_running:
            ok = self.engine.start()
            if not ok:
                messagebox.showerror("Error", "Could not start audio with selected devices")
                self.status_label.configure(text="ERROR", text_color="#ff5555")
            else:
                self.status_label.configure(text="RUNNING", text_color="#3a9a5a")

    def _start_key_capture(self, action):
        self.keys.start_capture(action)
        self.key_labels[action].configure(text="...", text_color="#ffaa00")
        self.keys.on_key_captured = self._on_key_captured

    def _on_key_captured(self, action, key):
        self.key_labels[action].configure(text=key, text_color="#3a9a5a")
        for i in range(8):
            self._refresh_pad_ui(i)

    def _toggle_engine(self):
        if self.engine.running:
            self.engine.stop()
            self.btn_start.configure(text="START ENGINE", fg_color="#1a7a3a")
            self.status_label.configure(text="STOPPED", text_color="#ff5555")
        else:
            self._apply_devices()
            ok = self.engine.start()
            if ok:
                self.btn_start.configure(text="STOP ENGINE", fg_color="#8b1a1a")
                self.status_label.configure(text="RUNNING", text_color="#3a9a5a")
            else:
                messagebox.showerror("Audio Error", "Failed to start audio stream.\nCheck devices and ASIO driver.")

    def _bind_keys(self):
        self.keys.set_callback("rec", self._toggle_rec)
        self.keys.set_callback("stop_all", self._stop_all_pads)
        for i in range(8):
            self.keys.set_callback(f"pad_{i}", lambda idx=i: self._trigger_pad(idx))
        self.keys.start_listening()

    def _update_meters(self):
        def to_meter(rms):
            db = 20 * np.log10(max(rms, 1e-6))
            return max(0.0, min(1.0, (db + 60) / 60))

        self.meter_in.set(to_meter(self.engine.input_level))
        self.meter_out.set(to_meter(self.engine.output_level))

        for i, pad in enumerate(self.engine.sampler.pads):
            w = self.pad_widgets[i]
            if pad.audio is not None:
                if pad.is_playing:
                    w["status"].configure(text="PLAYING", text_color="#3a9a5a")
                else:
                    w["status"].configure(text="LOADED", text_color="#4a7aaa")

        if self.engine.sampler.is_recording:
            self.btn_rec.configure(text="STOP REC")

        self.after(50, self._update_meters)

    def _save_setup(self):
        state = {
            "engine": self.engine.get_state(),
            "keys": self.keys.get_state(),
            "current_preset": self.current_preset,
            "bpm": self.bpm_entry.get(),
            "bars": self.bars_var.get(),
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
            messagebox.showinfo("Saved", f"Setup saved to\n{CONFIG_FILE}")
        except Exception as e:
            messagebox.showerror("Save Error", str(e))

    def _load_last_setup(self):
        if not CONFIG_FILE.exists():
            return
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
            if "engine" in state:
                self.engine.load_state(state["engine"])
            if "keys" in state:
                self.keys.load_state(state["keys"])
            if "current_preset" in state:
                self._apply_preset(state["current_preset"])
            if "bpm" in state:
                self.bpm_entry.delete(0, "end")
                self.bpm_entry.insert(0, state["bpm"])
                self._on_bpm()
            if "bars" in state:
                self.bars_var.set(state["bars"])
                self._on_bars(state["bars"])
            for action, label in self.key_labels.items():
                k = self.keys.get_key_for_action(action)
                label.configure(text=k or "-")
            for i in range(8):
                self._refresh_pad_ui(i)
        except Exception as e:
            print(f"Load setup error: {e}")

    def _on_close(self):
        self._save_setup()
        self.engine.stop()
        self.keys.stop_listening()
        self.destroy()


def main():
    app = RadioVoicePro()
    app.mainloop()


if __name__ == "__main__":
    main()
