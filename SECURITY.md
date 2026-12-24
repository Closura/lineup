# Security Policy

## Scope & Trust Boundaries

`Closura/lineup` is a declarative registry of public AI model profiles and a static web explorer. It contains no runtime proxy, no user authentication, and no secrets.

### CI & Workflow Isolation

- Pull request validation ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs exclusively on GitHub-hosted `ubuntu-latest` runners with read-only `contents: read` permissions. Self-hosted runners are never used for untrusted PRs.
- Automated updates ([`.github/workflows/update-lineup.yml`](.github/workflows/update-lineup.yml)) run only on trusted events (`workflow_dispatch`, `repository_dispatch`, `schedule`), enforce an explicit allowlist of generated paths before committing to `master`, and never auto-merge into `accepted`.
- Static site deployment ([`.github/workflows/pages.yml`](.github/workflows/pages.yml)) deploys only static HTML/CSS/JS/JSON assets built from `master`.

### Reporting a Vulnerability

If you discover a security issue in the compiler, GitHub Actions workflows, watcher scripts, or static site rendering (for example, XSS in `site/app.js` or workflow injection):

1. **Do not** open a public issue with exploit details.
2. Report it via [GitHub Private Vulnerability Reporting](https://github.com/Closura/lineup/security/advisories/new) or email `security@closura.ai`.
3. Include reproduction steps, affected file paths, and impact. We aim to acknowledge reports within 48 hours and publish a fix promptly.
