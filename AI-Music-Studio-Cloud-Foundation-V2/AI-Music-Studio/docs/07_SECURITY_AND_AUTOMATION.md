# Security, rights and unattended operation

## Before server deployment
- Replace default API key with a long random secret.
- Use HTTPS and firewall rules.
- Store provider secrets in a secret manager, not source control.
- Add user authentication, role-based access and audit logs before multi-user use.
- Scan uploads and enforce file size/type limits.
- Use isolated worker processes and resource limits for untrusted media.
- Back up database and media storage.

## Automation stages
Stage 1: user uploads/chooses assets and approves each render.
Stage 2: AI generates drafts automatically; user reviews and approves.
Stage 3: scheduled rendering and metadata drafts; user approves publishing.
Stage 4: unattended publishing only for pre-approved, rights-cleared content with monitoring, retry limits, takedown process and audit trail.

Do not remove the approval gate merely to increase volume. Platform OAuth permissions, music/image licenses and platform monetization policies must be verified independently.
