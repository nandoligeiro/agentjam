# Local developer-preview acceptance — 0.3.0

Use an approved dedicated machine and synthetic data only. On Apple Silicon with Rancher Desktop, select Moby/dockerd. Follow [QUICKSTART](QUICKSTART.md). The published artifact is available only after a successful GHCR preview run on main. Record the run ID, revision, image digests, architecture, local engine/version, observed outcome and reviewer; do not record credentials or prompts.

| Journey | Expected result |
|---|---|
| Fresh install | `sh agentjam.sh doctor` succeeds; `sh agentjam.sh start` starts all services; the workspace is only available on 127.0.0.1:5173. |
| Session | Unlock using the privately retrieved token, refresh the page, then lock/unlock explicitly. |
| Create agent | Choose a catalog template, edit the draft, explicitly create; the Tasks view opens. |
| Manual task | Submit a synthetic prompt in mock mode; verify persisted result after browser refresh. |
| Automation | Queue a synthetic task and confirm worker completion in Operations. |
| Connections | Mock status, effective agent policy and worker presence are visible; no real provider is invoked. |
| Restart | Stop and start using the launcher; agent, task history, and token retained (unlock again if required). |
| Upgrade | From an earlier compatible dedicated preview containing synthetic agent/history, use the reviewed updated launcher and a separate extracted 0.3.0 artifact. Verify the new version starts and the prior data and token survive. |
| Rollback | Stop submitting work; explicitly roll back and validate the previous data. Any newer changes remain in the retained stopped release; no automatic merge. |

Stop and investigate on any discrepancy. Never delete the only copy of a volume; do not connect corporate resources, enable real providers or expose the stack on a shared network. The separate HTTPS pilot requires separate approval and validation. This checklist is a procedure, not evidence of successful execution or production certification.
