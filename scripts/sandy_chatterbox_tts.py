#!/usr/bin/env python3
"""One-shot local Chatterbox Multilingual synthesis worker.

Called only by Sandy's local voice adapter with JSON over stdin.  It has no
network listener and never reads Sandy's database, conversation, or secrets.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    try:
        request = json.loads(sys.stdin.read())
        text = request["text"]
        language = request["language"]
        output = Path(request["output_path"])
        if not isinstance(text, str) or not text.strip() or len(text) > 4000:
            return 2
        if language not in {"en", "hi"} or output.suffix != ".wav" or not output.name.startswith("sandy-tts-"):
            return 2
        import torch
        import torchaudio
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        # The currently published multilingual checkpoints contain CUDA
        # storage locations.  Sandy's personal-local runtime is deliberately
        # CPU-only unless a separately validated accelerator runtime is
        # configured.  Without this remapping, ``from_pretrained`` fails
        # before synthesis on a non-CUDA Mac even though every model file is
        # available locally.
        device = torch.device("cpu")
        original_load = torch.load

        def load_to_cpu(*args, **kwargs):
            kwargs["map_location"] = "cpu"
            kwargs["weights_only"] = True
            return original_load(*args, **kwargs)

        try:
            torch.load = load_to_cpu
            model = ChatterboxMultilingualTTS.from_pretrained(device=device)
        finally:
            torch.load = original_load
        waveform = model.generate(text.strip(), language_id=language)
        torchaudio.save(str(output), waveform, model.sr)
        return 0
    except Exception:
        # Do not print model, prompt, filesystem, or raw exception data.
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
