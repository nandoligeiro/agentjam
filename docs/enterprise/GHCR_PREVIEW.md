# GHCR developer preview

This channel publishes tested backend and frontend images and a restricted mock-only Helm chart. It is not a signed release, reproducible build, or enterprise pilot approval. New successful multiarch runs target linux/amd64 and linux/arm64. Both native runner jobs must pass before publishing. Each platform image is transferred as a checksummed archive, verified for architecture and revision, pushed separately, and combined by digest into a validated manifest index. No rebuild in the publishing job. Quickstart references the indexes rather than platform tags. Prior previews remain amd64-only.

The GHCR developer preview workflow validates pull requests without registry write permission. On changes to the workflow or synchronized version metadata merged into main, and on subsequent manual dispatches from main, it builds and smoke-tests the backend, validates the chart, packages both, and transfers the tested artifacts to a separate publishing job with packages:write. It uses the built-in GITHUB_TOKEN, not a Docker Hub account. Unique preview image tags and Helm chart versions derive from synchronized release metadata and include commit, run and attempt; no latest or stable tag. Tags are not immutable by policy; install by digest. Publication is not atomic across image and chart. Inspect all artifacts before use. If rerunning a failed publication, rerun all jobs so both platform archives share the same run attempt. Native CI does not validate macOS/Rancher Desktop directly. Preview manifest creation intentionally does not claim signed provenance; the signed candidate pipeline remains a separate gate.

The first upload may create private packages. The owner must review package visibility and explicitly make the intended preview packages public if anonymous pulls are desired. Do not grant public access to any private organizational package.

## Local backend smoke

Copy the actual published digest from the successful workflow summary. On an approved disposable Linux host:

```sh
IMAGE=ghcr.io/nandoligeiro/agentjam@sha256:REPLACE_WITH_PUBLISHED_DIGEST
docker pull "$IMAGE"
docker run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --pids-limit 64 --memory 256m --cpus 1 \
  --tmpfs /data:rw,nosuid,nodev,noexec,size=32m,uid=10001,gid=10001,mode=0700 \
  -e AGENTJAM_PROVIDER=mock -e AGENTJAM_EXECUTION_PROFILE=simulation \
  "$IMAGE" python -c 'import agentjam; print("AgentJam package available")'
```

For the existing isolated API smoke use scripts/smoke-container.sh with the digest. No ports are published by that smoke. The backend binds loopback inside its container; ordinary Docker port mapping is not a supported UI installation. Do not change the bind to a shared network. For local UI installation, use the [Compose quickstart](QUICKSTART.md).

## Kubernetes preview

Retrieve the actual chart version and backend digest from the workflow summary. Authenticate to GHCR first if packages are private. Use the restricted namespace, approved Secret and storage preflight in [Kubernetes pilot](KUBERNETES_PILOT.md). Supply a registry pull credential using the organization's approved mechanism if needed.

```sh
helm pull oci://ghcr.io/nandoligeiro/charts/agentjam --version "$CHART_VERSION"
helm upgrade --install agentjam oci://ghcr.io/nandoligeiro/charts/agentjam \
  --version "$CHART_VERSION" --namespace agentjam-pilot \
  --set image.repository=ghcr.io/nandoligeiro/agentjam \
  --set image.digest="$IMAGE_DIGEST" --set auth.existingSecret=agentjam-operator
```

No actual registry publication is established until the publishing job succeeds. The candidate workflow and all enterprise release gates remain separate and unchanged. Preview builds still use mutable dependencies/base tags; full image scanning, signing, provenance and release lockfiles remain blockers for supported enterprise distribution.
