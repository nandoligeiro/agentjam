# Restricted Kubernetes pilot

For an approved disposable cluster with NetworkPolicy enforcement and synthetic data only. This is not a production or shared enterprise service.

1. Build the existing backend image, publish it to an approved registry using your organization’s release process, and obtain its immutable registry manifest digest. Signing and registry automation are not implemented by this chart.
2. Create a namespace with restricted Pod Security admission and an operator token Secret using your approved secret-management procedure. The token must be a random 32–256 character URL-safe value. Do not pass its value to Helm or commit it.
3. Install with Helm:

```sh
helm upgrade --install agentjam deploy/helm/agentjam \
  --namespace agentjam-pilot \
  --set image.repository=YOUR_REGISTRY/agentjam \
  --set image.digest=sha256:YOUR_64_HEX_MANIFEST_DIGEST \
  --set auth.existingSecret=agentjam-operator
```

The default secret key is api-token. The PVC uses the cluster default storage class unless overridden. Verify filesystem ownership and SQLite locking on the selected storage. Only one pod with one API and one worker is supported. No service or ingress is created. Access is limited to authorized cluster administrators using exec or port-forward:

```sh
kubectl -n agentjam-pilot port-forward deployment/agentjam 8000:8000
```

Use the existing local frontend on port 5173 if desired. Keep the token private. No external provider, AWS identity or collector is enabled. Verify the CNI actually blocks ingress and egress before use; deny-all is not a guarantee on a non-enforcing CNI. Port-forward/exec are privileged administrative access, outside this network-policy boundary.

Check rollout, authenticated health/readiness, worker presence, queued mock job completion and restart persistence. Record observed evidence and verify cleanup on a disposable cluster. Back up SQLite using the offline recovery runbook before upgrades: stop all writers, verify they are stopped, mount the PVC in an approved maintenance workload. Never attach a second active runtime or force-delete an ambiguous worker. Retained PVC requires explicit authorized deletion. No HA, automatic restore, worker liveness probe or production ingress. Worker readiness now checks completed loop progress in its private tmp volume; stale progress requires investigation, not automatic restart. Increment auth.revision to roll out changes to the existing token Secret. Follow the [operational runbook](OPERATIONS_RUNBOOK.md) for preflight, upgrade and recovery.

See ADR 0033 and release gates.
