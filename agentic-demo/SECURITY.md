# Security Policy

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability or exposed credential. Contact
the repository owner privately through the security contact configured on the GitHub
repository. Include reproduction steps, affected versions, and impact, but do not send
live API keys or unrelated personal data.

## Supported scope

The current repository is a production-oriented demonstration, not a multi-tenant code
execution service. Before exposing it to untrusted users, deploy generated code in an
isolated sandbox with restricted filesystem, process, and network access; add durable
workflow storage, authentication, authorization, rate limiting, and centralized secret
management.

## Credential handling

- Store local credentials only in the ignored `.env` file or process environment.
- Use a managed secret store in deployed environments.
- Rotate any key that appears in source control, logs, screenshots, or generated files.
- Run live-provider workflows only against accounts with appropriate budget and quota
  controls.
