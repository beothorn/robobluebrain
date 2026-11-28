"""Fetches the models while the image is built, so running it needs no internet."""

import os
from pathlib import Path

from faster_whisper import download_model
from piper.download_voices import download_voice

for name in (os.environ["FAST_MODEL"], os.environ["ACCURATE_MODEL"]):
    download_model(name, cache_dir=os.environ["MODELS_DIR"])
download_voice(os.environ["VOICE"], Path(os.environ["MODELS_DIR"]))
