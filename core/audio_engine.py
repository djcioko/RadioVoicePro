"""
Low-latency Audio Engine with ASIO / WASAPI / CoreAudio support.
Handles mic input → voice chain → mix with pads → output.
"""

import numpy as np
import sounddevice as sd
import threading
from typing import Optional, List, Callable, Dict, Any
from .voice_chain import VoiceChain
from .sampler import SamplerEngine


class AudioEngine:
    def __init__(self, sample_rate: int = 48000, blocksize: int = 256):
        self.sample_rate = sample_rate
        self.blocksize = blocksize
        self.channels = 1

        self.voice = VoiceChain(sample_rate)
        self.sampler = SamplerEngine(sample_rate)

        self.input_device: Optional[int] = None
        self.output_device: Optional[int] = None
        self.stream: Optional[sd.Stream] = None
        self.running = False

        self.input_level = 0.0
        self.output_level = 0.0
        self.voice_volume = 1.0
        self.monitor_voice = True

        self._lock = threading.Lock()
        self.on_levels: Optional[Callable] = None

    @staticmethod
    def list_devices() -> List[Dict[str, Any]]:
        """Return all available audio devices with useful info."""
        devices = sd.query_devices()
        result = []
        for i, d in enumerate(devices):
            result.append({
                "index": i,
                "name": d["name"],
                "hostapi": sd.query_hostapis(d["hostapi"])["name"],
                "max_input_channels": d["max_input_channels"],
                "max_output_channels": d["max_output_channels"],
                "default_samplerate": d["default_samplerate"],
            })
        return result

    @staticmethod
    def list_hostapis() -> List[str]:
        return [h["name"] for h in sd.query_hostapis()]

    def set_devices(self, input_idx: Optional[int], output_idx: Optional[int]):
        self.input_device = input_idx
        self.output_device = output_idx

    def start(self) -> bool:
        if self.running:
            return True
        try:
            self.stream = sd.Stream(
                samplerate=self.sample_rate,
                blocksize=self.blocksize,
                device=(self.input_device, self.output_device),
                channels=(self.channels, self.channels),
                dtype="float32",
                latency="low",
                callback=self._callback,
            )
            self.stream.start()
            self.running = True
            return True
        except Exception as e:
            print(f"AudioEngine start error: {e}")
            self.running = False
            return False

    def stop(self):
        self.running = False
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None

    def _callback(self, indata, outdata, frames, time_info, status):
        if status:
            pass

        with self._lock:
            mono_in = indata[:, 0].copy() if indata.ndim > 1 else indata.copy()
            self.input_level = float(np.sqrt(np.mean(mono_in ** 2)) + 1e-10)
            processed = self.voice.process(mono_in)

            if self.sampler.is_recording:
                self.sampler.add_record_samples(processed)

            pads_mix = self.sampler.process_pads(frames)

            voice_out = processed * self.voice_volume if self.monitor_voice else np.zeros(frames, dtype=np.float32)
            mix = voice_out + pads_mix
            mix = np.clip(mix, -1.0, 1.0)

            self.output_level = float(np.sqrt(np.mean(mix ** 2)) + 1e-10)

            outdata[:, 0] = mix
            if outdata.shape[1] > 1:
                outdata[:, 1] = mix

        if self.on_levels:
            try:
                self.on_levels(self.input_level, self.output_level)
            except Exception:
                pass

    def get_state(self) -> dict:
        return {
            "sample_rate": self.sample_rate,
            "blocksize": self.blocksize,
            "input_device": self.input_device,
            "output_device": self.output_device,
            "voice_volume": self.voice_volume,
            "voice_enabled": self.voice.enabled,
            "voice_params": self.voice.params,
            "sampler": self.sampler.get_state(),
        }

    def load_state(self, state: dict):
        self.sample_rate = state.get("sample_rate", 48000)
        self.blocksize = state.get("blocksize", 256)
        self.input_device = state.get("input_device")
        self.output_device = state.get("output_device")
        self.voice_volume = state.get("voice_volume", 1.0)
        self.voice.enabled = state.get("voice_enabled", True)
        if "voice_params" in state:
            self.voice.load_preset(state["voice_params"])
        if "sampler" in state:
            self.sampler.load_state(state["sampler"])
