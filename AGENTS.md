# AGENTS.md

Home server service for the roboblue robot (`../roboblueharness`, `../roboblue`). Today it
only does speech recognition. See `README.md`.

- Small steps: only build what the current step needs.
- Code and docs in English; the robot speaks Portuguese.
- Standard library HTTP; keep dependencies few. The server module must stay testable
  without the speech libraries.
- The audio received includes talk that was not meant for the robot. Never read, keep or
  send it, or its text, anywhere (owner's rule, 2026-11-28).
- Never log or store audio or recognised text. Never commit or print `.env` or tokens.
- The service is for the home network only; do not expose it to the internet.
- Ask before changing anything on the home server other than this service.
- Tests: `python3 -m unittest discover -s tests`.
