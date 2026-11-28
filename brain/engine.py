"""Speech recognition (faster-whisper) and voice (Piper), with the models kept loaded."""

import io
import re
import wave

import numpy as np
from faster_whisper import WhisperModel
from piper import PiperVoice

# Enough for a short sentence; stops endless repetition when retries are off.
MAX_TOKENS = 96


def clean(text: str) -> str:
    """Drop whisper's sound descriptions, such as [Música] or (risos)."""
    return " ".join(re.sub(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*", " ", text).split())


class WhisperEngine:
    def __init__(self, names: dict[str, str], folder: str, threads: int, voice: str) -> None:
        self.voice = PiperVoice.load(voice)
        self.models = {
            purpose: WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=threads,
                                  download_root=folder, local_files_only=True)
            for purpose, name in names.items()
        }

    def transcribe(self, pcm: bytes, model: str, prompt: str, retries: bool) -> str:
        audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
        options: dict = {} if retries else {"temperature": 0.0, "max_new_tokens": MAX_TOKENS}
        segments, _ = self.models[model].transcribe(
            audio, language="pt", beam_size=1, condition_on_previous_text=False,
            initial_prompt=prompt or None, **options)
        return clean(" ".join(segment.text for segment in segments))

    def speak(self, text: str) -> bytes:
        sound = io.BytesIO()
        with wave.open(sound, "wb") as output:
            self.voice.synthesize_wav(text, output)
        return sound.getvalue()
