import io
import json
import threading
import unittest
import urllib.error
import urllib.request
import wave

from brain.server import MAX_SECONDS, make_server

TOKEN = "t" * 40


def wav(seconds: float = 1.0, rate: int = 16000, channels: int = 1) -> bytes:
    data = io.BytesIO()
    with wave.open(data, "wb") as output:
        output.setparams((channels, 2, rate, 0, "NONE", ""))
        output.writeframes(bytes(int(rate * seconds) * 2 * channels))
    return data.getvalue()


class FakeEngine:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def speak(self, text: str) -> bytes:
        self.calls.append(("speak", text))
        if text == "boom":
            raise RuntimeError("private detail")
        return b"RIFF" + text.encode()

    def transcribe(self, pcm: bytes, model: str, prompt: str, retries: bool) -> str:
        self.calls.append((len(pcm), model, prompt, retries))
        if prompt == "boom":
            raise RuntimeError("private detail")
        return "olá"


class ServerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = FakeEngine()
        self.server = make_server(("127.0.0.1", 0), TOKEN, self.engine)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def call(self, path: str, body: bytes | None = None, token: str | None = TOKEN):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        request = urllib.request.Request(self.url + path, data=body, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def test_health_needs_no_token(self) -> None:
        self.assertEqual(self.call("/health", token=None), (200, {"ok": True}))

    def test_transcribes_with_the_chosen_options(self) -> None:
        status, body = self.call("/transcribe?model=fast&retries=1&prompt=Oi+Roboblue.", wav())
        self.assertEqual((status, body["text"]), (200, "olá"))
        self.call("/transcribe", wav(2))
        self.assertEqual(self.engine.calls, [(32000, "fast", "Oi Roboblue.", True),
                                             (64000, "accurate", "", False)])

    def test_refuses_without_the_token(self) -> None:
        for token in (None, "wrong" * 10):
            self.assertEqual(self.call("/transcribe", wav(), token)[0], 401)
        self.assertEqual(self.engine.calls, [])

    def test_refuses_bad_requests(self) -> None:
        for path, body, status in [
            ("/other", wav(), 404),
            ("/transcribe?model=huge", wav(), 400),
            ("/transcribe?prompt=" + "a" * 201, wav(), 400),
            ("/transcribe", b"not audio", 400),
            ("/transcribe", wav(rate=8000), 400),
            ("/transcribe", wav(channels=2, seconds=0.5), 400),
            ("/transcribe", wav(0), 400),
            ("/transcribe", wav(MAX_SECONDS + 0.05), 400),
        ]:
            self.assertEqual(self.call(path, body)[0], status, path)
        self.assertEqual(self.engine.calls, [])

    def test_failures_give_no_details_and_the_next_request_works(self) -> None:
        with self.assertLogs("brain", "ERROR") as logs:
            status, body = self.call("/transcribe?prompt=boom", wav())
        self.assertEqual((status, body), (500, {"error": "request failed"}))
        self.assertNotIn("private", "".join(logs.output))
        self.assertEqual(self.call("/transcribe", wav())[0], 200)

    def test_speaks_a_text(self) -> None:
        request = urllib.request.Request(self.url + "/speak", data=json.dumps({"text": " Olá "}).encode(),
                                         headers={"Authorization": f"Bearer {TOKEN}"})
        with urllib.request.urlopen(request, timeout=5) as response:
            self.assertEqual(response.headers["Content-Type"], "audio/wav")
            self.assertEqual(response.read(), "RIFFOlá".encode())
        self.assertEqual(self.engine.calls, [("speak", "Olá")])

    def test_refuses_bad_speech_requests(self) -> None:
        self.assertEqual(self.call("/speak", b'{"text": "oi"}', token=None)[0], 401)
        for body, status in [(b"x", 400), (b"{}", 400), (b"[]", 400), (b'{"text": 5}', 400),
                             (b'{"text": "  "}', 400), (json.dumps({"text": "a" * 1001}).encode(), 400),
                             (b"a" * 9000, 413)]:
            self.assertEqual(self.call("/speak", body)[0], status, body[:30])
        self.assertEqual(self.engine.calls, [])

    def test_short_token_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            make_server(("127.0.0.1", 0), "short", self.engine)


if __name__ == "__main__":
    unittest.main()
