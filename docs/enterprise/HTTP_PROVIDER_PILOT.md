# Manual HTTPS text provider pilot

This is an isolated developer pilot, not a general ACP replacement, enterprise release, or verified vendor integration. Keep the standard Docker preview mock-only. Do not use corporate or sensitive data, repositories, skills or credentials. An approved text inference endpoint receives the task, agent instructions and selected context; the remote service may retain them or incur costs.

## Approved endpoint contract

The adapter sends a non-streaming JSON POST over verified HTTPS (port 443), with fixed operator-provided endpoint and model, workload-bound bearer credential, two text messages (system and user), stream=false and max_tokens=1024. The endpoint must accept that chat-completions-shaped request and return HTTP 200 application/json, exactly one choice, finish_reason="stop", and an assistant message with non-empty text and no tool or function calls. No vendor compatibility is claimed without an actual test. No redirects, proxy inheritance, client-side tools, CLI, shell execution or automatic retry. The 20s socket idle timeout is not an absolute end-to-end deadline. Errors are deliberately redacted. Successful results persist using the existing Tasks path.

## Docker pilot (macOS/Linux with Compose v2)

Use an approved, successful digest-pinned GHCR quickstart artifact containing `compose.http-pilot.yaml`. This is an explicit opt-in overlay, not an update to the default stack. Inspect the files before use. Stop the regular preview if it is running (both use the same loopback port 5173). Keep its volume. Use a separate Compose project name **agentjam-http-pilot**, a dedicated directory and a new database volume. Never use the same project for both modes. Docker daemon administrators can inspect injected environment credentials, and the Compose network does not enforce approved destination egress. Use only a disposable isolated test machine and a dedicated least-privilege disposable credential; a production deployment needs a reviewed secret backend and enforced egress.

In the extracted artifact directory, with Bash:

```bash
cp images.env pilot.env
chmod 600 pilot.env
printf 'AGENTJAM_API_TOKEN=%s\n' "$(openssl rand -hex 32)" >> pilot.env
cat >> pilot.env <<'EOF'
AGENTJAM_HTTP_ENDPOINT=https://approved-endpoint.example.invalid/v1/chat/completions
AGENTJAM_HTTP_MODEL=replace-with-approved-model
AGENTJAM_EXECUTION_POLICY='{"agents":{}}'
EOF
```

Replace the illustrative endpoint and model with values approved for the isolated pilot. Ensure the ambient shell does not override the pinned image references, endpoint, model, API token or policy. Enter the dedicated provider credential privately (not in a command argument, shell history, or pilot.env):

```bash
read -r -s -p 'Provider token: ' AGENTJAM_SECRET_HTTP_TOKEN
echo
export AGENTJAM_SECRET_HTTP_TOKEN
docker compose -p agentjam-http-pilot --env-file pilot.env \
  -f compose.yaml -f compose.http-pilot.yaml up -d --wait web api
```

Open http://127.0.0.1:5173 and unlock with the local token from pilot.env. Create a synthetic agent. Initially, the policy denies all inference. Open Connections, select the agent, and copy the approval policy template into the AGENTJAM_EXECUTION_POLICY entry in pilot.env (merge other entries if present). Keep the single quotes around the JSON. Recreate the API with the same command so the reviewed policy is loaded. Do not enable the worker. In Tasks, request approval, review the exact synthetic prompt and instructions, explicitly approve once, then choose Execute once. Operations → Human approvals remains available for workspace-wide review and reconciliation. Review the persisted result and audit. A failed request is not evidence that the service did not receive it; never retry automatically.

Stop with the same Compose project and files (the overlay requires its configuration to be present even for stop):

```bash
docker compose -p agentjam-http-pilot --env-file pilot.env \
  -f compose.yaml -f compose.http-pilot.yaml stop
unset AGENTJAM_SECRET_HTTP_TOKEN
```

The pilot volume is retained. The standard launcher controls only the mock preview; use the explicit overlay commands for the pilot. Background admission, delegation and goal creation/start are blocked; worker startup is unsupported. Existing cleanup/read endpoints remain available. Stop all writers before any state maintenance. Do not migrate preview data to the pilot.

## Local source equivalent

Set AGENTJAM_PROVIDER=http, AGENTJAM_ENABLE_HTTP_PROVIDER=true, AGENTJAM_SECURITY_POSTURE=development, AGENTJAM_EXECUTION_PROFILE=assisted, AGENTJAM_HTTP_ENDPOINT and AGENTJAM_HTTP_MODEL in a trusted isolated API process. Bind a dedicated environment or owner-only file credential to purpose provider.http and the exact API workload. Provide an explicit per-agent provider.http.execute policy via AGENTJAM_EXECUTION_POLICY. Start only the API and frontend; no worker. The source and Docker pilot share the same adapter, policy, audit, budget and approvals.

## Evidence gate

The adapter and API journey use synthetic transport fixtures in CI. Compose overlay validation renders the manifest without contacting an endpoint. Prior to real use, independently validate the approved provider's response contract, token rotation, remote identity/retention, network egress, actual costs, failure behavior and operator acceptance. No production gate is waived.
