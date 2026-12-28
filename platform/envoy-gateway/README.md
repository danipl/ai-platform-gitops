# Envoy Gateway (North-South Traffic)

Implements [ADR-0004](../../docs/adr/ADR-0004-ingress-gateway-envoy.md) using the
pinned `docker.io/envoyproxy/gateway-helm` (`1.10.1`) OCI chart.

## Layout

- `values.yaml` — Base production-parity Helm values (nodepool pinning, probes, metrics, resource limits).
- `config/gateway.yaml` — Shared `EnvoyProxy`, `GatewayClass` (`eg`), and `Gateway` (`platform-gateway`).
- `routes/argocd.yaml` — `HTTPRoute` for ArgoCD (`http://argocd.localhost:18080`).
- `routes/litellm.yaml` — `HTTPRoute` for LiteLLM (`http://litellm.localhost:18080`).

## Local `k3d` Access

With `servicelb` enabled in [local/k3d-config.yaml](../../local/k3d-config.yaml),
Envoy's `LoadBalancer` Service binds ports `80` and `443` on the cluster nodes,
which `k3d` already exposes on `localhost:18080` and `localhost:18443`:

- **ArgoCD:** `http://argocd.localhost:18080`
- **LiteLLM:** `http://litellm.localhost:18080`

> `*.localhost` resolves to `127.0.0.1` automatically on macOS and modern browsers—no `/etc/hosts` changes needed.

## Security Boundary

- `inference` must **never** receive an `HTTPRoute` or a `NetworkPolicy` allow rule
  from `envoy-gateway-system` (preserves gateway bypass prevention from ADR-0002).
