# AI Gateway (`ai-gateway`)

LiteLLM Proxy configuration per [ADR-0003](../../docs/adr/ADR-0003-ai-gateway-litellm.md).

- **Chart:** `oci://ghcr.io/berriai/litellm-helm` (pinned at `1.110.4`)
- **Base values:** [values.yaml](values.yaml) (production defaults: HA, external managed PostgreSQL/Redis, separate metrics port `4001`, non-secret Git routing config)
- **Local overlay:** [local/ai-gateway-values.yaml](../../local/ai-gateway-values.yaml) (disposable local testbed: 1 replica, lightweight in-cluster PostgreSQL + Redis)
- **ArgoCD app:** [platform/argocd/apps/ai-gateway.yaml](../argocd/apps/ai-gateway.yaml)

## Local Secret Setup (Never Commit Secrets)

On local `k3d`, `make cluster-up` and `make argocd-bootstrap` automatically run
`make ai-gateway-secrets`, which creates `litellm-secrets` in `ai-gateway` only
if it does not already exist (never overwriting `LITELLM_SALT_KEY`).

To create it manually:

```bash
make ai-gateway-secrets
```

To inspect the generated values from the secret:

```bash
make ai-gateway-credentials
```

For local `k3d`, the bundled PostgreSQL uses the chart-managed
`litellm-dbcredentials` secret (`db.deployStandalone: true`). Production sets
`db.useExisting: true` and injects `DATABASE_USERNAME` and `DATABASE_PASSWORD`
via `litellm-secrets` (backed by an external secret manager).

Optionally add external provider keys (for example, `OPENAI_API_KEY` or
`ANTHROPIC_API_KEY`) as extra `--from-literal` entries when enabling models
under `proxy_config.model_list` in [values.yaml](values.yaml).

> **Important:** Back up `LITELLM_SALT_KEY` in production. Losing it makes
> any database-encrypted provider credentials unrecoverable.

## Local Access

```bash
kubectl --context k3d-ai-platform -n ai-gateway port-forward svc/litellm 4000:4000
```

- Health readiness: `curl http://localhost:4000/health/readiness`
- Admin UI: `http://localhost:4000/ui` (log in with `PROXY_MASTER_KEY`)
- Metrics port (internal only): `4001` (`/metrics`)
