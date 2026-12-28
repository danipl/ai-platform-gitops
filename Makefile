K3D_CONFIG           := local/k3d-config.yaml
CLUSTER_NAME         := $(shell yq '.metadata.name' $(K3D_CONFIG))
KUBE_CONTEXT         := k3d-$(CLUSTER_NAME)
ARGOCD_NAMESPACE     := argocd
ARGOCD_CHART_VERSION := 10.20.13
ARGOCD_VALUES        := platform/argocd/values.yaml
ARGOCD_LOCAL_VALUES  := local/argocd-values.yaml
ARGOCD_PROJECT_FILE  := platform/argocd/projects/platform-core.yaml
ARGOCD_ROOT_APP_FILE := platform/bootstrap/root-app.yaml

ifeq ($(CLUSTER_NAME),)
$(error CLUSTER_NAME is empty — is yq installed and local/k3d-config.yaml present?)
endif

.PHONY: cluster-up cluster-down cluster-status cluster-delete argocd-install argocd-bootstrap argocd-password argocd-portForward

cluster-up:
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& k3d cluster start $(CLUSTER_NAME) \
		|| k3d cluster create --config $(K3D_CONFIG)
	@docker ps -aq --filter "name=^/k3d-$(CLUSTER_NAME)-" | xargs docker update --restart=no >/dev/null
	@$(MAKE) argocd-install

argocd-install:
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

argocd-bootstrap:
	@kubectl --context $(KUBE_CONTEXT) apply -f $(ARGOCD_PROJECT_FILE)
	@kubectl --context $(KUBE_CONTEXT) apply -f $(ARGOCD_ROOT_APP_FILE)

argocd-password:
	@kubectl --context $(KUBE_CONTEXT) -n $(ARGOCD_NAMESPACE) \
		get secret argocd-initial-admin-secret \
		-o jsonpath='{.data.password}' | base64 -d; echo

argocd-portForward:
	@kubectl --context $(KUBE_CONTEXT) -n $(ARGOCD_NAMESPACE) \
		port-forward svc/argocd-server 8080:443

cluster-down:
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& k3d cluster stop $(CLUSTER_NAME) \
		|| echo "Cluster $(CLUSTER_NAME) not found"

cluster-status:
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& kubectl --context $(KUBE_CONTEXT) get nodes --show-labels \
			|| echo "Cluster $(CLUSTER_NAME) not found"

cluster-delete:
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& k3d cluster delete $(CLUSTER_NAME) \
		|| echo "Cluster $(CLUSTER_NAME) not found"
