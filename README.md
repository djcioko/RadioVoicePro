# RadioVoicePro

**Professional Live Voice Processor + 8-Pad Sampler**  
for DJ parties, radio-style announcements and podcast-style voice – designed to work with Allen & Heath mixers and ASIO (including ASIO4ALL).

## Features

### Voice Chain (Broadcast style)
1. Noise Gate  
2. High-Pass Filter  
3. Subtractive EQ (mud cut)  
4. Presence + Air EQ  
5. Two-stage Compression  
6. De-esser approximation  
7. Soft Saturation (optional)  
8. Makeup Gain + Limiter  

**5 ready presets:**
- Radio Clean
- Punchy DJ
- Warm Broadcast
- Party Presence
- Minimal Natural

### 8-Pad Sampler / Looper
- Record from the processed microphone into any pad
- Loop length in bars: 2 / 4 / 8 / 16
- Manual BPM
- Auto-Play after recording (or manual)
- Load external files (WAV, MP3, FLAC…)
- Editable pad names + delete
- Key triggers for every pad + REC + STOP ALL
- Separate Pad Master Volume
- Delay + Reverb on the pad bus

### Other
- Detects all audio devices (WDM, ASIO, CoreAudio…)
- Works with ASIO4ALL
- Auto-saves last setup on exit
- Manual Save Setup button
- Dark modern UI

## Requirements (Windows recommended)

- Python 3.10 – 3.12
- ASIO4ALL (recommended for low latency with USB mixers)  
  Download: https://asio4all.org

## Install

```bash
pip install -r requirements.txt
python main.py
```

or double-click `START.bat` (Windows).

## Signal flow

```
Microphone → Allen & Heath Mixer → USB → Laptop (this app)
                                      ↓
                                 Processed Voice + Pads
                                      ↓
                                 Output → Mixer / PA / Headphones
```

## Key Mapping (default)

| Key   | Action     |
|-------|------------|
| R     | REC        |
| Space | STOP ALL   |
| 1–8   | Pad 1–8    |

## Credits

Built for live DJ / radio voice processing.  
Uses: sounddevice, pedalboard, customtkinter, numpy, pynput.
