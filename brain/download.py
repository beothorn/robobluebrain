"""Fetches the models while the image is built, so running it needs no internet."""

import os

from faster_whisper import download_model

for name in (os.environ["FAST_MODEL"], os.environ["ACCURATE_MODEL"]):
    download_model(name, cache_dir=os.environ["MODELS_DIR"])
