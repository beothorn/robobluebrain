"""Speech recognition and voice for the roboblue robot, over HTTP on the home network.

    GET  /health                                     -> {"ok": true}
    POST /transcribe?model=fast|accurate[&retries=1][&prompt=...]
         Authorization: Bearer <token>, body: a 16 kHz mono 16-bit WAV file
                                                     -> {"text": "...", "seconds": 1.2}
    POST /speak   Authorization: Bearer <token>, body: {"text": "..."}
                                                     -> a WAV file with the spoken text

Audio is only kept in memory. Neither audio nor text is logged.
"""

import hmac
import io
import json
import logging
import os
import sys
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Protocol
from urllib.parse import SplitResult, parse_qs, urlsplit

log = logging.getLogger("brain")

RATE = 16000
MAX_SECONDS = 15
MAX_BYTES = RATE * 2 * MAX_SECONDS + 4096
MAX_PROMPT_CHARS = 200
MAX_SPEECH_CHARS = 1000
MIN_TOKEN_CHARS = 32
MODELS = ("fast", "accurate")
# How long a request may wait while another one is being recognised.
BUSY_TIMEOUT = 20.0


class Engine(Protocol):
    def transcribe(self, pcm: bytes, model: str, prompt: str, retries: bool) -> str: ...
    def speak(self, text: str) -> bytes: ...


class BadRequest(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def read_wav(data: bytes) -> bytes:
    """Returns the samples, after checking the format and length."""
    try:
        with wave.open(io.BytesIO(data)) as audio:
            shape = (audio.getnchannels(), audio.getsampwidth(), audio.getframerate())
            if shape != (1, 2, RATE):
                raise BadRequest(400, "need 16 kHz mono 16-bit audio")
            frames = audio.getnframes()
            if not 0 < frames <= RATE * MAX_SECONDS:
                raise BadRequest(400, f"audio must be at most {MAX_SECONDS} seconds")
            return audio.readframes(frames)
    except (wave.Error, EOFError) as error:
        raise BadRequest(400, "not a WAV file") from error


def make_server(address: tuple[str, int], token: str, engine: Engine) -> ThreadingHTTPServer:
    if len(token) < MIN_TOKEN_CHARS:
        raise ValueError(f"the token needs at least {MIN_TOKEN_CHARS} characters")
    expected = f"Bearer {token}".encode()
    busy = threading.Lock()
    # The voice has its own turn, so speaking does not wait for recognition.
    voice_busy = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        timeout = 15  # a stalled client cannot hold a connection for ever

        def reply(self, status: int, body: dict | bytes) -> None:
            sound = isinstance(body, bytes)
            data = body if sound else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "audio/wav" if sound else "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            if self.path == "/health":
                self.reply(200, {"ok": True})
            else:
                self.reply(404, {"error": "not found"})

        def do_POST(self) -> None:
            try:
                given = self.headers.get("Authorization", "").encode()
                if not hmac.compare_digest(given, expected):
                    raise BadRequest(401, "wrong or missing token")
                url = urlsplit(self.path)
                if url.path == "/transcribe":
                    self.reply(200, self.transcribe(url))
                elif url.path == "/speak":
                    self.reply(200, self.speak())
                else:
                    raise BadRequest(404, "not found")
            except BadRequest as error:
                self.reply(error.status, {"error": str(error)})
            except Exception as error:
                # Only the kind of error: its message could hold what was said.
                log.error("request failed: %s", type(error).__name__)
                self.reply(500, {"error": "request failed"})

        def body(self, limit: int) -> bytes:
            length = self.headers.get("Content-Length", "")
            if not length.isdigit():
                raise BadRequest(411, "length required")
            if int(length) > limit:
                raise BadRequest(413, "request too large")
            return self.rfile.read(int(length))

        def speak(self) -> bytes:
            try:
                text = json.loads(self.body(8 * MAX_SPEECH_CHARS))["text"]
            except (ValueError, KeyError, TypeError) as error:
                raise BadRequest(400, 'need {"text": "..."}') from error
            if not isinstance(text, str) or not 0 < len(text.strip()) <= MAX_SPEECH_CHARS:
                raise BadRequest(400, f"text needs 1 to {MAX_SPEECH_CHARS} characters")
            if not voice_busy.acquire(timeout=BUSY_TIMEOUT):
                raise BadRequest(503, "busy")
            try:
                started = time.monotonic()
                audio = engine.speak(text.strip())
                seconds = time.monotonic() - started
            finally:
                voice_busy.release()
            log.info("voice: %d characters in %.2f s", len(text), seconds)
            return audio

        def transcribe(self, url: SplitResult) -> dict:
            query = {key: values[-1] for key, values in parse_qs(url.query).items()}
            model = query.get("model", "accurate")
            if model not in MODELS:
                raise BadRequest(400, f"model must be one of {MODELS}")
            prompt = query.get("prompt", "")
            if len(prompt) > MAX_PROMPT_CHARS:
                raise BadRequest(400, "prompt too long")
            pcm = read_wav(self.body(MAX_BYTES))
            if not busy.acquire(timeout=BUSY_TIMEOUT):
                raise BadRequest(503, "busy")
            try:
                started = time.monotonic()
                text = engine.transcribe(pcm, model, prompt, query.get("retries") == "1")
                seconds = time.monotonic() - started
            finally:
                busy.release()
            log.info("%s model: %.1f s of audio in %.2f s", model, len(pcm) / (2 * RATE), seconds)
            return {"text": text, "seconds": round(seconds, 2)}

        def log_message(self, format: str, *args: object) -> None:
            pass  # the default log would include the prompt in the address

    return ThreadingHTTPServer(address, Handler)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    from brain.engine import WhisperEngine  # needs the speech libraries

    logging.getLogger("faster_whisper").setLevel(logging.WARNING)

    engine = WhisperEngine(
        {"fast": os.environ.get("FAST_MODEL", "base"),
         "accurate": os.environ.get("ACCURATE_MODEL", "small")},
        os.environ.get("MODELS_DIR", "/models"),
        int(os.environ.get("THREADS", "2")),
        os.path.join(os.environ.get("MODELS_DIR", "/models"), os.environ.get("VOICE", "pt_BR-cadu-medium") + ".onnx"),
    )
    port = int(os.environ.get("PORT", "8765"))
    server = make_server(("0.0.0.0", port), os.environ.get("BRAIN_TOKEN", ""), engine)
    log.info("listening on port %d", port)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
