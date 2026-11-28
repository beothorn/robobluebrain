# robobluebrain

Home server service for the [roboblue](https://github.com/beothorn/roboblueharness) robot.
It speaks the robot's sentences with [Piper](https://github.com/OHF-voice/piper1-gpl) (GPL-3.0,
voice `pt_BR-cadu-medium`), and turns short Portuguese recordings into text with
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

## After a reboot

The container has the restart policy `unless-stopped`, so it starts with Docker at boot
(`systemctl is-enabled docker` must say `enabled`) and restarts after a crash. It stays
off only if you stop it (`docker compose stop`); start it again with `docker compose up -d`.

It is published on the address in `BRAIN_BIND`, so keep that address reserved for the server
in the router.

## API

| Request | Answer |
|---|---|
| `GET /health` | `{"ok": true}` |
| `POST /transcribe?model=fast\|accurate[&retries=1][&prompt=...]` with `Authorization: Bearer <token>` and a 16 kHz mono 16-bit WAV (at most 15 s) | `{"text": "...", "seconds": 0.9}` |
| `POST /speak` with the token and `{"text": "..."}` (at most 1000 characters) | a WAV file |

`fast` is whisper `base`, used while waiting for the robot's name; `accurate` is `small`,
for conversation. One recording is recognised at a time.

## Privacy and security

Audio and texts stay in memory; neither is logged. The port is published only on the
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

### Voice (2026-11-28)

From the robot's Raspberry Pi 4, `pt_BR-cadu-medium`, 3 runs each:

| Text | Audio | Via this server | On the Pi (throttled) |
|---|---|---|---|
| 18 characters | 2.4 s | 0.23-0.38 s | 1.6-2.0 s |
| 54 characters | 4.0 s | 0.28-0.30 s | 2.8 s |
| 112 characters | 6.6 s | 0.46-0.52 s | 4.6-4.7 s |

## Tests

No speech libraries needed:

```bash
python3 -m unittest discover -s tests
```
