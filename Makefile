K3D_CONFIG   := local/k3d-config.yaml
CLUSTER_NAME := $(shell yq '.metadata.name' $(K3D_CONFIG))

ifeq ($(CLUSTER_NAME),)
$(error CLUSTER_NAME is empty — is yq installed and local/k3d-config.yaml present?)
endif

.PHONY: cluster-up cluster-down cluster-status cluster-delete

cluster-up:
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& k3d cluster start $(CLUSTER_NAME) \
		|| k3d cluster create --config $(K3D_CONFIG)
	@docker ps -aq --filter "name=^/k3d-$(CLUSTER_NAME)-" | xargs docker update --restart=no >/dev/null

cluster-down:
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& k3d cluster stop $(CLUSTER_NAME) \
		|| echo "Cluster $(CLUSTER_NAME) not found"

cluster-status:
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& kubectl --context k3d-$(CLUSTER_NAME) get nodes --show-labels \
			|| echo "Cluster $(CLUSTER_NAME) not found"

cluster-delete:
	@k3d cluster list | grep -q "^$(CLUSTER_NAME) " \
		&& k3d cluster delete $(CLUSTER_NAME) \
		|| echo "Cluster $(CLUSTER_NAME) not found"
