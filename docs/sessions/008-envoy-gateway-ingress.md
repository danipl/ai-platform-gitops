# Session 008 — North-South Ingress (Envoy Gateway / Gateway API)

- **Date:** 2026-12-28
- **Focus:** Eliminate manual `kubectl port-forward` sessions by adopting **Envoy Gateway** (standard Kubernetes Gateway API) for north-south HTTP/HTTPS traffic across local `k3d` and production EKS, wired through ArgoCD App-of-Apps.
- **ADRs Created:** [ADR-0004](../adr/ADR-0004-ingress-gateway-envoy.md) (Accepted).
- **Pull Requests:**
  - PR #8 (`2b4d88f`, merged): `feat(gateway): adopt Envoy Gateway for north-south traffic`
  - PR #9 (`a92079b`, open): `fix(argocd): allow ValidatingAdmissionPolicy in platform-core`

## Decisions & Trade-offs

1. **Envoy Gateway over Traefik, Cilium Gateway, and NGINX Gateway Fabric ([ADR-0004](../adr/ADR-0004-ingress-gateway-envoy.md)):**
   - Adopted **Envoy Gateway** (`docker.io/envoyproxy/gateway-helm` `1.10.1`) implementing the standard Kubernetes Gateway API (`GatewayClass`, `Gateway`, `HTTPRoute`).
   - Preserves [ADR-0001](../adr/ADR-0001-network-default-cni.md) (no Cilium CNI) and aligns with [ADR-0003](../adr/ADR-0003-ai-gateway-litellm.md) (shares Envoy Gateway foundation with the Agent Router revisit path).
2. **Hostname-based routing via `*.localhost:18080`:**
   - Used hostname-based `HTTPRoute` rules (`argocd.localhost`, `litellm.localhost`) instead of path prefixes so web UIs operate cleanly at `/`.
   - `*.localhost` resolves to `127.0.0.1` automatically on macOS and modern browsers with no `/etc/hosts` changes.
3. **Production-parity `LoadBalancer` + local `k3s servicelb`:**
   - Configured `EnvoyProxy` with `envoyService.type: LoadBalancer` (AWS NLB in EKS; `k3s servicelb` locally after removing `--disable=servicelb` from [local/k3d-config.yaml](../../local/k3d-config.yaml)).
   - Reused existing `k3d` port mappings (`18080:80`, `18443:443`).
   - Set `configs.params.server.insecure: true` in [local/argocd-values.yaml](../../local/argocd-values.yaml) so `http://argocd.localhost:18080` avoids a 307 HTTPS redirect locally; production keeps TLS enforced.
4. **Removed `argocd-portForward` from `Makefile`:**
   - Removed the `argocd-portForward` target and `.PHONY` entry once declarative gateway routing replaced manual port-forwarding.
5. **`ValidatingAdmissionPolicy` whitelist fix (PR #9):**
   - `gateway-helm` `1.10.1`'s `crds` subchart installs `ValidatingAdmissionPolicy` and `ValidatingAdmissionPolicyBinding` (`safe-upgrades.gateway.networking.k8s.io`), which were initially blocked by `platform-core` `AppProject`.
   - Added both to `clusterResourceWhitelist` in [platform/argocd/projects/platform-core.yaml](../../platform/argocd/projects/platform-core.yaml).

## Files Delivered

- [docs/adr/ADR-0004-ingress-gateway-envoy.md](../adr/ADR-0004-ingress-gateway-envoy.md) — accepted ADR adopting Envoy Gateway.
- [docs/adr/README.md](../adr/README.md) — added `ADR-0004` to the index.
- [platform/argocd/projects/platform-core.yaml](../../platform/argocd/projects/platform-core.yaml) — added `docker.io/envoyproxy`, `envoy-gateway-system`, `GatewayClass`, `ValidatingAdmissionPolicy`, and `ValidatingAdmissionPolicyBinding`.
- [platform/namespaces/envoy-gateway-system.yaml](../../platform/namespaces/envoy-gateway-system.yaml) — namespace scaffold with `default-deny-ingress` and scoped allows for control-plane (`18000–18002`, `9443`, `19001`) and Envoy proxy (`10080`, `10443`, `19001`).
- [platform/envoy-gateway/values.yaml](../../platform/envoy-gateway/values.yaml) & [local/envoy-gateway-values.yaml](../../local/envoy-gateway-values.yaml) — base and local Helm values.
- [platform/envoy-gateway/config/gateway.yaml](../../platform/envoy-gateway/config/gateway.yaml) — `EnvoyProxy`, `GatewayClass` (`eg`), and `Gateway` (`platform-gateway`).
- [platform/envoy-gateway/routes/argocd.yaml](../../platform/envoy-gateway/routes/argocd.yaml) & [platform/envoy-gateway/routes/litellm.yaml](../../platform/envoy-gateway/routes/litellm.yaml) — `HTTPRoute` manifests.
- [platform/envoy-gateway/README.md](../../platform/envoy-gateway/README.md) — domain documentation.
- [platform/argocd/apps/envoy-gateway.yaml](../../platform/argocd/apps/envoy-gateway.yaml), [envoy-gateway-config.yaml](../../platform/argocd/apps/envoy-gateway-config.yaml), and [gateway-routes.yaml](../../platform/argocd/apps/gateway-routes.yaml) — ArgoCD Applications at sync waves `0`, `1`, and `2`.
- [local/k3d-config.yaml](../../local/k3d-config.yaml) — removed `--disable=servicelb`.
- [local/argocd-values.yaml](../../local/argocd-values.yaml) — added local `configs.params.server.insecure: true`.
- [Makefile](../../Makefile) — removed `argocd-portForward`.
- [docs/sessions/README.md](README.md) — Session 008 index row.
- This recap.

## Verification State (Live on `k3d-ai-platform`)

- All 7 ArgoCD Applications `Synced` and `Healthy`: `ai-gateway`, `argocd`, `envoy-gateway`, `envoy-gateway-config`, `gateway-routes`, `platform-namespaces`, `platform-root`.
- `gatewayclass/eg` `ACCEPTED: True`; `gateway/platform-gateway` `PROGRAMMED: True` (`ADDRESS: 172.18.0.5`).
- All 3 `svclb-*` pods `1/1 Running` in `kube-system`.
- Verified live endpoints without `port-forward`:
  - `http://argocd.localhost:18080` → `HTTP/1.1 200 OK` (Argo CD UI)
  - `http://litellm.localhost:18080/health/liveliness` → `HTTP/1.1 200 OK` (`"I'm alive!"`)
  - `http://litellm.localhost:18080/ui/` → `HTTP/1.1 200 OK` (LiteLLM Admin UI)

## Open Follow-Ups (Next Sessions)

- Merge PR #9 (`fix/platform-core-vap-whitelist`) so future `make argocd-bootstrap` runs include the updated `platform-core` whitelist.
- Optionally remove the legacy `port-forward` example in [platform/ai-gateway/README.md](../../platform/ai-gateway/README.md).
- Wire a model provider API key and model alias in LiteLLM, then test a chat completion and virtual key.
- Author next singleton component ADRs: `observability` and `inference` (and TLS/cert-manager when moving toward production).
