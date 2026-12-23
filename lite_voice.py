"""Offline one-thread Piper stage, kept separate from video encoding."""

import json
import sys
import wave
from pathlib import Path

import onnxruntime as ort
from piper import PiperVoice
from piper.config import PiperConfig


def main():
    model, source, dest = map(Path, sys.argv[1:])
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    opts.enable_cpu_mem_arena = False
    opts.enable_mem_pattern = False
    voice = PiperVoice(
        session=ort.InferenceSession(
            str(model), sess_options=opts, providers=["CPUExecutionProvider"]
        ),
        config=PiperConfig.from_dict(
            json.loads(Path(str(model) + ".json").read_text())
        ),
    )
    cues = json.loads(source.read_text())
    times = []
    cursor = 0.0
    with wave.open(str(dest / "speech.wav"), "wb") as combined:
        combined.setnchannels(1)
        combined.setsampwidth(2)
        combined.setframerate(voice.config.sample_rate)
        for i, text in enumerate(cues):
            p = dest / f"cue-{i}.wav"
            with wave.open(str(p), "wb") as wav:
                voice.synthesize_wav(text, wav)
            with wave.open(str(p), "rb") as wav:
                if wav.getnframes() == 0:
                    raise RuntimeError("Empty voice segment")
                samples = wav.readframes(wav.getnframes())
                duration = wav.getnframes() / wav.getframerate()
            combined.writeframes(samples)
            times.append({"start": cursor, "end": cursor + duration, "text": text})
            cursor += duration + 0.12
            combined.writeframes(b"\0\0" * int(voice.config.sample_rate * 0.12))
            p.unlink()
    (dest / "cues.json").write_text(json.dumps(times, ensure_ascii=False))


if __name__ == "__main__":
    main()
