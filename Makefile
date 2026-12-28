K3D_CONFIG           := local/k3d-config.yaml
CLUSTER_NAME         := $(shell yq '.metadata.name' $(K3D_CONFIG))
KUBE_CONTEXT         := k3d-$(CLUSTER_NAME)
ARGOCD_NAMESPACE     := argocd
ARGOCD_CHART_VERSION := 10.20.13
ARGOCD_VALUES        := platform/argocd/values.yaml
ARGOCD_LOCAL_VALUES  := local/argocd-values.yaml
ARGOCD_PROJECT_FILE  := platform/argocd/projects/platform-core.yaml
ARGOCD_ROOT_APP_FILE := platform/bootstrap/root-app.yaml
AI_GATEWAY_NAMESPACE := ai-gateway
LITELLM_SECRET_NAME  := litellm-secrets

ifeq ($(CLUSTER_NAME),)
$(error CLUSTER_NAME is empty — is yq installed and local/k3d-config.yaml present?)
endif

.DEFAULT_GOAL := help
.PHONY: help cluster-up cluster-down cluster-status cluster-delete argocd-install argocd-bootstrap argocd-password argocd-portForward ai-gateway-secrets ai-gateway-credentials

help: ## Show available make targets and descriptions
	@grep -E '^[a-zA-Z0-9_-]+:.*##' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*## "}; {printf "  %-24s %s\n", $$1, $$2}'

cluster-up: ## Start or create k3d cluster, install ArgoCD if needed, ensure gateway secrets
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& k3d cluster start $(CLUSTER_NAME) \
		|| k3d cluster create --config $(K3D_CONFIG)
	@docker ps -aq --filter "name=^/k3d-$(CLUSTER_NAME)-" | xargs docker update --restart=no >/dev/null
	@$(MAKE) argocd-install
	@$(MAKE) ai-gateway-secrets

argocd-install: ## Install ArgoCD via Helm (skips if already self-managed by ArgoCD)
	@if kubectl --context $(KUBE_CONTEXT) -n $(ARGOCD_NAMESPACE) \
		get application.argoproj.io/argocd >/dev/null 2>&1; then \
		echo "ArgoCD is already self-managed (application/argocd exists); skipping Helm install/upgrade."; \
	else \
		helm repo list 2>/dev/null | grep -q "^argo[[:space:]]" \
			|| helm repo add argo https://argoproj.github.io/argo-helm; \
		helm show chart argo/argo-cd --version $(ARGOCD_CHART_VERSION) >/dev/null 2>&1 \
			|| helm repo update argo; \
		helm upgrade --install argocd argo/argo-cd \
			--version $(ARGOCD_CHART_VERSION) \
			--namespace $(ARGOCD_NAMESPACE) \
			--create-namespace \
			--kube-context $(KUBE_CONTEXT) \
			-f $(ARGOCD_VALUES) \
			-f $(ARGOCD_LOCAL_VALUES) \
			--wait \
			--rollback-on-failure; \
	fi

argocd-bootstrap: ## Ensure gateway secrets and apply platform-core AppProject + root App-of-Apps
	@$(MAKE) ai-gateway-secrets
	@kubectl --context $(KUBE_CONTEXT) apply -f $(ARGOCD_PROJECT_FILE)
	@kubectl --context $(KUBE_CONTEXT) apply -f $(ARGOCD_ROOT_APP_FILE)

ai-gateway-secrets: ## Create local litellm-secrets if missing (never overwrites existing secret)
	@if kubectl --context $(KUBE_CONTEXT) -n $(AI_GATEWAY_NAMESPACE) \
		get secret $(LITELLM_SECRET_NAME) >/dev/null 2>&1; then \
		echo "Secret $(LITELLM_SECRET_NAME) already exists in $(AI_GATEWAY_NAMESPACE); skipping."; \
	else \
		kubectl --context $(KUBE_CONTEXT) create namespace $(AI_GATEWAY_NAMESPACE) \
			--dry-run=client -o yaml | kubectl --context $(KUBE_CONTEXT) apply -f -; \
		kubectl --context $(KUBE_CONTEXT) -n $(AI_GATEWAY_NAMESPACE) \
			create secret generic $(LITELLM_SECRET_NAME) \
			--from-literal=PROXY_MASTER_KEY="sk-$$(openssl rand -hex 24)" \
			--from-literal=LITELLM_SALT_KEY="sk-$$(openssl rand -hex 24)" \
			--from-literal=REDIS_PASSWORD="$$(openssl rand -hex 16)"; \
	fi

ai-gateway-credentials: ## Print decoded key=value pairs from litellm-secrets
	@kubectl --context $(KUBE_CONTEXT) -n $(AI_GATEWAY_NAMESPACE) \
		get secret $(LITELLM_SECRET_NAME) -o yaml \
		| yq -r '.data | to_entries | .[] | .key + "=" + (.value | @base64d)'

argocd-password: ## Print the initial ArgoCD admin password
	@kubectl --context $(KUBE_CONTEXT) -n $(ARGOCD_NAMESPACE) \
		get secret argocd-initial-admin-secret \
		-o jsonpath='{.data.password}' | base64 -d; echo

argocd-portForward: ## Port-forward ArgoCD UI to https://localhost:8080
	@kubectl --context $(KUBE_CONTEXT) -n $(ARGOCD_NAMESPACE) \
		port-forward svc/argocd-server 8080:443

cluster-down: ## Stop the local k3d cluster
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& k3d cluster stop $(CLUSTER_NAME) \
		|| echo "Cluster $(CLUSTER_NAME) not found"

cluster-status: ## Show nodes and labels for the local k3d cluster
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& kubectl --context $(KUBE_CONTEXT) get nodes --show-labels \
			|| echo "Cluster $(CLUSTER_NAME) not found"

cluster-delete: ## Delete the local k3d cluster
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& k3d cluster delete $(CLUSTER_NAME) \
		|| echo "Cluster $(CLUSTER_NAME) not found"
