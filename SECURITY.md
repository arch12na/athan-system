# Security Policy

## Supported versions

| Version | Supported |
| ------- | --------- |
| 1.3.1   | Yes       |
| < 1.3.1 | No        |

## Scope

Athan System is intended for deployment on a trusted home or local network. It exposes an unauthenticated HTTP interface and controls Chromecast/Google Home devices on the local network. It is not designed to be exposed directly to the internet.

Known security characteristics:

- The web interface has no authentication. Anyone with network access to the configured port can read settings and control playback.
- The application serves plain HTTP; there is no TLS support in current versions.
- The Docker deployment uses host networking (required for Chromecast mDNS discovery), which binds the application port on all host interfaces.

If you deploy Athan System, restrict access to the port with your firewall, or place it behind an authenticating reverse proxy on a network you control.

## Reporting a vulnerability

Please do not open a public issue for security vulnerabilities.

Report vulnerabilities privately through GitHub's [private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability) for this repository, or contact the maintainer through their GitHub profile.

Include:

1. A description of the vulnerability and its impact.
2. Steps to reproduce, including version and deployment method.
3. Any suggested fix, if you have one.

You should receive an acknowledgment within a reasonable time. Please give the maintainer a fair opportunity to release a fix before any public disclosure.

## Secrets

Never commit credentials, tokens, or personal location data to this repository or its issues. This repository is scanned for secrets before publishing.