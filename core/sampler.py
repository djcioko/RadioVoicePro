"""
8-Pad Sampler + Bar-based Looper
Supports recording from processed mic, file loading, key triggers, delay/reverb on pad bus.
"""

import os
import json
import time
import threading
import numpy as np
from pathlib import Path
from typing import Optional, Dict, List, Callable
from pedalboard import Pedalboard, Delay, Reverb, Gain, HighpassFilter
from pedalboard.io import AudioFile


class Pad:
    def __init__(self, index: int):
        self.index = index
        self.name = f"Pad {index + 1}"
        self.audio: Optional[np.ndarray] = None
        self.sample_rate = 48000
        self.is_playing = False
        self.playhead = 0
        self.loop = True
        self.volume = 1.0
        self.key: Optional[str] = None
        self.filepath: Optional[str] = None

    def load_audio(self, data: np.ndarray, sample_rate: int, filepath: str = None):
        self.audio = data.astype(np.float32)
        if self.audio.ndim > 1:
            self.audio = self.audio.mean(axis=1)
        self.sample_rate = sample_rate
        self.filepath = filepath
        self.playhead = 0
        self.is_playing = False

    def clear(self):
        self.audio = None
        self.filepath = None
        self.is_playing = False
        self.playhead = 0
        self.name = f"Pad {self.index + 1}"

    def start(self):
        if self.audio is not None and len(self.audio) > 0:
            self.playhead = 0
            self.is_playing = True

    def stop(self):
        self.is_playing = False
        self.playhead = 0

    def get_samples(self, num_samples: int) -> np.ndarray:
        if not self.is_playing or self.audio is None or len(self.audio) == 0:
            return np.zeros(num_samples, dtype=np.float32)
        out = np.zeros(num_samples, dtype=np.float32)
        remaining = num_samples
        pos = 0
        while remaining > 0:
            available = len(self.audio) - self.playhead
            if available <= 0:
                if self.loop:
                    self.playhead = 0
                    available = len(self.audio)
                else:
                    self.is_playing = False
                    break
            to_copy = min(remaining, available)
            out[pos:pos + to_copy] = self.audio[self.playhead:self.playhead + to_copy]
            self.playhead += to_copy
            pos += to_copy
            remaining -= to_copy
        return out * self.volume


class SamplerEngine:
    def __init__(self, sample_rate: int = 48000, data_dir: str = "data"):
        self.sample_rate = sample_rate
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.pads: List[Pad] = [Pad(i) for i in range(8)]
        self.master_volume = 0.9
        self.delay_enabled = False
        self.reverb_enabled = False
        self.delay_time = 0.25
        self.delay_feedback = 0.3
        self.delay_mix = 0.2
        self.reverb_room = 0.3
        self.reverb_damping = 0.5
        self.reverb_mix = 0.15
        self._rebuild_fx()
        self.is_recording = False
        self.record_buffer: List[np.ndarray] = []
        self.record_target_pad = 0
        self.bars = 4
        self.bpm = 128.0
        self.auto_play = True
        self.record_start_time = 0.0
        self.max_record_samples = 0
        self.on_pad_changed: Optional[Callable] = None

    def _rebuild_fx(self):
        plugins = []
        if self.delay_enabled:
            plugins.append(Delay(delay_seconds=self.delay_time, feedback=self.delay_feedback, mix=self.delay_mix))
        if self.reverb_enabled:
            plugins.append(HighpassFilter(cutoff_frequency_hz=300.0))
            plugins.append(Reverb(room_size=self.reverb_room, damping=self.reverb_damping, wet_level=self.reverb_mix, dry_level=1.0 - self.reverb_mix))
        plugins.append(Gain(gain_db=20 * np.log10(max(self.master_volume, 0.001))))
        self.fx_board = Pedalboard(plugins) if plugins else None

    def set_bpm(self, bpm: float):
        self.bpm = max(60.0, min(200.0, bpm))

    def set_bars(self, bars: int):
        if bars in (2, 4, 8, 16):
            self.bars = bars

    def samples_for_bars(self) -> int:
        beats = self.bars * 4
        seconds = (beats * 60.0) / self.bpm
        return int(seconds * self.sample_rate)

    def start_recording(self, pad_index: Optional[int] = None):
        if self.is_recording:
            return
        if pad_index is not None and 0 <= pad_index < 8:
            self.record_target_pad = pad_index
        else:
            for i, pad in enumerate(self.pads):
                if pad.audio is None:
                    self.record_target_pad = i
                    break
            else:
                self.record_target_pad = 0
        self.record_buffer = []
        self.max_record_samples = self.samples_for_bars()
        self.record_start_time = time.time()
        self.is_recording = True

    def stop_recording(self) -> Optional[int]:
        if not self.is_recording:
            return None
        self.is_recording = False
        if not self.record_buffer:
            return None
        audio = np.concatenate(self.record_buffer)
        target = self.max_record_samples
        if len(audio) > target:
            audio = audio[:target]
        elif len(audio) < target:
            audio = np.pad(audio, (0, target - len(audio)))
        pad = self.pads[self.record_target_pad]
        pad.load_audio(audio, self.sample_rate)
        pad.name = f"Rec {self.record_target_pad + 1}"
        pad.loop = True
        fname = self.data_dir / f"pad_{self.record_target_pad + 1}_{int(time.time())}.wav"
        self._save_wav(audio, str(fname))
        pad.filepath = str(fname)
        if self.auto_play:
            pad.start()
        if self.on_pad_changed:
            self.on_pad_changed(self.record_target_pad)
        return self.record_target_pad

    def add_record_samples(self, samples: np.ndarray):
        if not self.is_recording:
            return
        self.record_buffer.append(samples.copy())
        total = sum(len(b) for b in self.record_buffer)
        if total >= self.max_record_samples:
            self.stop_recording()

    def load_file_to_pad(self, pad_index: int, filepath: str) -> bool:
        try:
            with AudioFile(filepath) as f:
                audio = f.read(f.frames)
                sr = f.samplerate
            if audio.ndim > 1:
                audio = audio.mean(axis=0)
            pad = self.pads[pad_index]
            pad.load_audio(audio, int(sr), filepath)
            pad.name = Path(filepath).stem[:16]
            if self.on_pad_changed:
                self.on_pad_changed(pad_index)
            return True
        except Exception as e:
            print(f"Load error: {e}")
            return False

    def clear_pad(self, pad_index: int):
        self.pads[pad_index].clear()
        if self.on_pad_changed:
            self.on_pad_changed(pad_index)

    def trigger_pad(self, pad_index: int):
        pad = self.pads[pad_index]
        if pad.is_playing:
            pad.stop()
        else:
            pad.start()

    def stop_all(self):
        for pad in self.pads:
            pad.stop()

    def process_pads(self, num_samples: int) -> np.ndarray:
        mix = np.zeros(num_samples, dtype=np.float32)
        for pad in self.pads:
            mix += pad.get_samples(num_samples)
        mix = np.clip(mix, -1.0, 1.0)
        if self.fx_board is not None:
            mix_2d = mix.reshape(-1, 1)
            mix = self.fx_board(mix_2d, self.sample_rate).flatten()
        return mix.astype(np.float32)

    def update_fx(self, **kwargs):
        for k, v in kwargs.items():
            if hasattr(self, k):
                setattr(self, k, v)
        self._rebuild_fx()

    def _save_wav(self, audio: np.ndarray, path: str):
        with AudioFile(path, "w", self.sample_rate, 1) as f:
            f.write(audio.reshape(1, -1))

    def get_state(self) -> dict:
        pads_state = []
        for p in self.pads:
            pads_state.append({"name": p.name, "key": p.key, "volume": p.volume, "loop": p.loop, "filepath": p.filepath})
        return {"pads": pads_state, "master_volume": self.master_volume, "bpm": self.bpm, "bars": self.bars, "auto_play": self.auto_play, "delay_enabled": self.delay_enabled, "reverb_enabled": self.reverb_enabled, "delay_time": self.delay_time, "delay_feedback": self.delay_feedback, "delay_mix": self.delay_mix, "reverb_room": self.reverb_room, "reverb_damping": self.reverb_damping, "reverb_mix": self.reverb_mix}

    def load_state(self, state: dict):
        self.master_volume = state.get("master_volume", 0.9)
        self.bpm = state.get("bpm", 128.0)
        self.bars = state.get("bars", 4)
        self.auto_play = state.get("auto_play", True)
        self.delay_enabled = state.get("delay_enabled", False)
        self.reverb_enabled = state.get("reverb_enabled", False)
        self.delay_time = state.get("delay_time", 0.25)
        self.delay_feedback = state.get("delay_feedback", 0.3)
        self.delay_mix = state.get("delay_mix", 0.2)
        self.reverb_room = state.get("reverb_room", 0.3)
        self.reverb_damping = state.get("reverb_damping", 0.5)
        self.reverb_mix = state.get("reverb_mix", 0.15)
        self._rebuild_fx()
        for i, ps in enumerate(state.get("pads", [])):
            if i >= 8:
                break
            pad = self.pads[i]
            pad.name = ps.get("name", f"Pad {i+1}")
            pad.key = ps.get("key")
            pad.volume = ps.get("volume", 1.0)
            pad.loop = ps.get("loop", True)
            fp = ps.get("filepath")
            if fp and os.path.isfile(fp):
                self.load_file_to_pad(i, fp)
