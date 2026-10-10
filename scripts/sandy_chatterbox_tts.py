#!/usr/bin/env python3
"""Persistent local Chatterbox Multilingual synthesis worker.

Loads the model once at startup, then serves synthesis requests from Sandy's
voice adapter over stdin/stdout as newline-delimited JSON.

Protocol (all messages are single-line JSON terminated by newline):
  Startup: worker writes {"status": "ready", "sample_rate": <int>} when the
           model is loaded and ready for requests.
  Request: caller writes {"text": "...", "language": "en|hi", "output_path": "..."}
  Response: worker writes {"status": "ok"} on success, or
            {"status": "error", "reason": "..."} on failure.

The worker exits on stdin EOF or if it receives an invalid request.
No network listener.  Never reads Sandy's database, conversation, or secrets.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    try:
        import torch
        import torchaudio
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        # Use MPS on Apple Silicon for faster synthesis; fall back to CPU.
        # The multilingual checkpoints contain CUDA storage locations so we
        # always load weights onto CPU first, then let from_pretrained place
        # the model on the target device.
        if torch.backends.mps.is_available():
            device = torch.device("mps")
        else:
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

        # Signal that the model is loaded and we are ready for requests.
        sys.stdout.write(json.dumps({"status": "ready", "sample_rate": model.sr}) + "\n")
        sys.stdout.flush()

        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
                text = request["text"]
                language = request["language"]
                output = Path(request["output_path"])
                if not isinstance(text, str) or not text.strip() or len(text) > 4000:
                    sys.stdout.write(json.dumps({"status": "error", "reason": "invalid_text"}) + "\n")
                    sys.stdout.flush()
                    continue
                if language not in {"en", "hi"} or output.suffix != ".wav" or not output.name.startswith("sandy-tts-"):
                    sys.stdout.write(json.dumps({"status": "error", "reason": "invalid_params"}) + "\n")
                    sys.stdout.flush()
                    continue
                waveform = model.generate(text.strip(), language_id=language)
                torchaudio.save(str(output), waveform, model.sr)
                sys.stdout.write(json.dumps({"status": "ok"}) + "\n")
                sys.stdout.flush()
            except Exception:
                # Do not print model, prompt, filesystem, or raw exception data.
                sys.stdout.write(json.dumps({"status": "error", "reason": "synthesis_failed"}) + "\n")
                sys.stdout.flush()

        return 0
    except Exception:
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
