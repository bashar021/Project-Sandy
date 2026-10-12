#!/usr/bin/env python3
"""Persistent local Kokoro-ONNX worker with a sanitized JSON-lines protocol."""

from __future__ import annotations

import asyncio
import base64
import json
import math
import sys
from pathlib import Path


def main() -> int:
    try:
        import numpy as np
        from kokoro_onnx import Kokoro

        if len(sys.argv) != 3:
            return 2
        model = Kokoro(sys.argv[1], sys.argv[2])
        print(json.dumps({"status": "ready"}), flush=True)
        for line in sys.stdin:
            try:
                request = json.loads(line)
                text = request.get("text")
                if not isinstance(text, str) or not text.strip() or len(text) > 4000:
                    raise ValueError
                lang = "hi" if any("\u0900" <= char <= "\u097f" for char in text) else "en-us"
                async def stream() -> None:
                    sequence = 0
                    async for audio, sample_rate in model.create_stream(
                        text.strip(), voice="af_bella", lang=lang,
                    ):
                        samples = np.asarray(audio, dtype=np.float32)
                        if int(sample_rate) != 24_000 or samples.ndim != 1:
                            raise ValueError
                        samples = np.clip(samples, -1.0, 1.0)
                        max_samples = 24_000
                        for start in range(0, len(samples), max_samples):
                            payload = samples[start:start + max_samples].astype("<f4").tobytes()
                            if not payload:
                                continue
                            sequence += 1
                            print(json.dumps({
                                "status": "pcm", "turn_id": request.get("turn_id"),
                                "epoch": request.get("epoch"),
                                "fragment_id": request.get("fragment_id"),
                                "sequence": sequence, "sample_rate": 24_000,
                                "payload_b64": base64.b64encode(payload).decode("ascii"),
                                "final": False,
                            }), flush=True)
                    print(json.dumps({"status": "eos", "sequence": sequence}), flush=True)
                asyncio.run(stream())
            except Exception:
                print(json.dumps({"status": "error", "reason": "synthesis_failed"}), flush=True)
        return 0
    except Exception:
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
