# robobluebrain

Home server service for the [roboblue](https://github.com/beothorn/roboblueharness) robot.
It turns short Portuguese recordings into text with
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT), much faster than the
robot's Raspberry Pi can.

## Run

On the server, in this folder:

```bash
cp .env.example .env && chmod 600 .env     # then set BRAIN_TOKEN and BRAIN_BIND
docker compose up -d --build
docker compose logs -f
```

The build downloads the models; running needs no internet. The robot needs the same token.

## API

| Request | Answer |
|---|---|
| `GET /health` | `{"ok": true}` |
| `POST /transcribe?model=fast\|accurate[&retries=1][&prompt=...]` with `Authorization: Bearer <token>` and a 16 kHz mono 16-bit WAV (at most 15 s) | `{"text": "...", "seconds": 0.9}` |

`fast` is whisper `base`, used while waiting for the robot's name; `accurate` is `small`,
for conversation. One recording is recognised at a time.

## Privacy and security

Audio stays in memory; neither audio nor text is logged. The port is published only on the
home network address and needs the token. Traffic is plain HTTP, so anyone able to watch
the home network could read it. Do not expose it to the internet.

## Measured (2026-11-28, Intel i3-7100, 2 threads, int8)

Piper-made Portuguese clips, clean and with added noise, sent to the running service.

| Model | Requests | Median | Worst | Word errors |
|---|---|---|---|---|
| fast (`base`), calls with the name | 8 | 0.91 s | 1.12 s | 13 of 28 |
| accurate (`small`), other sentences | 24 | 2.73 s | 3.83 s | 46 of 176 |
| fast (`base`), the same other sentences | 24 | 0.85 s | 1.08 s | 77 of 176 |

Memory in use after the test: 873 MiB. Image size: 1.2 GB. Not measured with real voices.

## Tests

No speech libraries needed:

```bash
python3 -m unittest discover -s tests
```
