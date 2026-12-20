"""
Professional Broadcast Voice Processing Chain
Order: Gate → HPF → Subtractive EQ → Presence EQ → Comp1 → Comp2 → De-esser → Saturation → Limiter
"""

import numpy as np
from pedalboard import (
    Pedalboard,
    HighpassFilter,
    PeakFilter,
    HighShelfFilter,
    Compressor,
    Limiter,
    Gain,
    NoiseGate,
    Clipping,
)
from typing import Dict, Any, Optional


class VoiceChain:
    """Real-time professional voice processing chain for DJ / radio / podcast."""

    def __init__(self, sample_rate: int = 48000):
        self.sample_rate = sample_rate
        self.enabled = True
        self.params: Dict[str, Any] = {}
        self.board: Optional[Pedalboard] = None
        self._build_default()

    def _build_default(self):
        self.params = {
            "noise_gate_threshold": -38.0,
            "noise_gate_range": -60.0,
            "highpass_hz": 80.0,
            "eq_cut_freq": 280.0,
            "eq_cut_gain": -2.5,
            "eq_cut_q": 1.3,
            "eq_presence_freq": 4000.0,
            "eq_presence_gain": 2.0,
            "eq_air_freq": 10000.0,
            "eq_air_gain": 1.5,
            "comp1_threshold": -18.0,
            "comp1_ratio": 3.0,
            "comp1_attack": 0.020,
            "comp1_release": 0.150,
            "comp2_threshold": -12.0,
            "comp2_ratio": 4.0,
            "comp2_attack": 0.008,
            "comp2_release": 0.080,
            "deesser_freq": 6500.0,
            "deesser_threshold": -25.0,
            "deesser_ratio": 4.0,
            "limiter_threshold": -1.0,
            "saturation": 0.0,
            "makeup_gain": 2.0,
        }
        self._rebuild_board()

    def load_preset(self, preset: Dict[str, Any]):
        for key, value in preset.items():
            if key in self.params or key in (
                "noise_gate_threshold", "noise_gate_range", "highpass_hz",
                "eq_cut_freq", "eq_cut_gain", "eq_cut_q",
                "eq_presence_freq", "eq_presence_gain",
                "eq_air_freq", "eq_air_gain",
                "comp1_threshold", "comp1_ratio", "comp1_attack", "comp1_release",
                "comp2_threshold", "comp2_ratio", "comp2_attack", "comp2_release",
                "deesser_freq", "deesser_threshold", "deesser_ratio",
                "limiter_threshold", "saturation", "makeup_gain"
            ):
                self.params[key] = value
        self._rebuild_board()

    def update_param(self, name: str, value: float):
        self.params[name] = value
        self._rebuild_board()

    def _rebuild_board(self):
        p = self.params
        plugins = []
        plugins.append(NoiseGate(threshold_db=p.get("noise_gate_threshold", -38.0), ratio=10.0, attack_ms=2.0, release_ms=150.0))
        plugins.append(HighpassFilter(cutoff_frequency_hz=p.get("highpass_hz", 80.0)))
        plugins.append(PeakFilter(cutoff_frequency_hz=p.get("eq_cut_freq", 280.0), gain_db=p.get("eq_cut_gain", -2.5), q=p.get("eq_cut_q", 1.3)))
        plugins.append(PeakFilter(cutoff_frequency_hz=p.get("eq_presence_freq", 4000.0), gain_db=p.get("eq_presence_gain", 2.0), q=1.0))
        plugins.append(HighShelfFilter(cutoff_frequency_hz=p.get("eq_air_freq", 10000.0), gain_db=p.get("eq_air_gain", 1.5)))
        plugins.append(Compressor(threshold_db=p.get("comp1_threshold", -18.0), ratio=p.get("comp1_ratio", 3.0), attack_ms=p.get("comp1_attack", 0.020) * 1000, release_ms=p.get("comp1_release", 0.150) * 1000))
        plugins.append(Compressor(threshold_db=p.get("comp2_threshold", -12.0), ratio=p.get("comp2_ratio", 4.0), attack_ms=p.get("comp2_attack", 0.008) * 1000, release_ms=p.get("comp2_release", 0.080) * 1000))
        plugins.append(PeakFilter(cutoff_frequency_hz=p.get("deesser_freq", 6500.0), gain_db=-3.0, q=4.0))
        sat = p.get("saturation", 0.0)
        if sat > 0.01:
            plugins.append(Clipping(threshold_db=-6.0 + sat * 10))
        plugins.append(Gain(gain_db=p.get("makeup_gain", 2.0)))
        plugins.append(Limiter(threshold_db=p.get("limiter_threshold", -1.0), release_ms=50.0))
        self.board = Pedalboard(plugins)

    def process(self, audio: np.ndarray) -> np.ndarray:
        if not self.enabled or self.board is None:
            return audio
        mono = False
        if audio.ndim == 1:
            audio = audio.reshape(-1, 1)
            mono = True
        processed = self.board(audio, self.sample_rate)
        if mono:
            processed = processed.flatten()
        return processed.astype(np.float32)

    def set_enabled(self, enabled: bool):
        self.enabled = enabled
