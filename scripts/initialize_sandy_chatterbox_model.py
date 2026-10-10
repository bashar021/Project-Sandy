#!/usr/bin/env python3
"""Initialize the selected local Chatterbox Multilingual model cache."""

from __future__ import annotations

import json
import os
from pathlib import Path

import torch
from chatterbox.mtl_tts import ChatterboxMultilingualTTS


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    cache = root / "runtime" / "voice" / "huggingface"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(cache))
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(cache / "hub"))
    # device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    # model = ChatterboxMultilingualTTS.from_pretrained(device=device)
    device = torch.device("cpu")
    original_load = torch.load
    def safe_load(*args, **kwargs):
        kwargs["map_location"] = "cpu"
        kwargs["weights_only"] = True
        return original_load(*args, **kwargs)

    try:
        torch.load = safe_load
        model = ChatterboxMultilingualTTS.from_pretrained(device=device)
    finally:
        torch.load = original_load
    (cache / "chatterbox-multilingual-ready.json").write_text(
        json.dumps({"provider": "chatterbox-multilingual", "device": str(device), "sample_rate": model.sr}, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"Chatterbox Multilingual initialized locally on {device} (sample rate {model.sr}).")


if __name__ == "__main__":
    main()
