# Contributing to Athan System

Thanks for your interest in improving Athan System. This document explains how to report issues, propose changes, and submit pull requests.

## Ground rules

- Keep changes focused. One bug fix or one feature per pull request.
- Match the existing code style of the file you are editing.
- Do not commit personal information: coordinates, device names, credentials, logs, or screenshots containing your home network details. Configuration examples must use placeholder values.
- Test your changes before opening a pull request. At minimum, confirm the application starts and the web interface responds.

## Reporting bugs

Open a GitHub issue with:

1. The version you are running (the git tag, or the image/container in `docker compose ps`).
2. Your deployment method (Docker Compose, manual install, Windows).
3. The relevant log output (`logs/athan.log` and `logs/health.log` inside the container, or the container stdout). Redact anything personal first.
4. Steps to reproduce, and what you expected to happen.

## Proposing features

Open an issue describing the problem you are trying to solve before writing code. Features that require new dependencies or expose the application to the network should include a short rationale.

## Pull request process

1. Fork the repository and create a branch from `main`.
2. Make your change. Keep historical versions in `git log` intact; do not reformat or restructure existing releases.
3. Start the app locally (see the README quick start) and exercise the changed code path, or run the CI checks (`.github/workflows/ci.yml`) locally if you have Docker.
4. Open a pull request against `main` with a clear description of what changed and why.

## Code layout

- `athan_controller.py` — the entire Flask backend: prayer-time calculation, scheduling, Chromecast/speaker control, audio management, web API.
- `templates/index.html` and `static/` — the single-page web interface.
- `athan_settings*.json` — sanitized default configuration (the Docker deployment bind-mounts these). Your own runtime settings contain personal data — never commit yours.

## License

By contributing, you agree that your contributions will be licensed under the project's license (see `LICENSE` once approved by the maintainer).