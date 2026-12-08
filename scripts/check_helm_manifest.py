"""Validate security invariants of the rendered restricted pilot chart."""
import sys
import yaml

def main():
    with open(sys.argv[1],encoding="utf-8") as stream:
        docs=[doc for doc in yaml.safe_load_all(stream) if doc]
    assert {d["kind"] for d in docs}=={"Deployment","PersistentVolumeClaim","NetworkPolicy","ServiceAccount","ConfigMap"}
    deployment=next(d for d in docs if d["kind"]=="Deployment")
    assert deployment["spec"]["replicas"]==1
    assert deployment["spec"]["strategy"]["type"]=="Recreate"
    pod=deployment["spec"]["template"]["spec"]
    assert not pod["automountServiceAccountToken"] and not pod["hostNetwork"]
    assert not pod["hostPID"] and not pod["hostIPC"] and not pod["shareProcessNamespace"]
    assert deployment["spec"]["template"]["metadata"]["annotations"]["agentjam.io/auth-revision"]
    assert pod["securityContext"]["runAsNonRoot"]
    assert pod["securityContext"]["seccompProfile"]["type"]=="RuntimeDefault"
    containers={c["name"]:c for c in pod["containers"]}
    assert set(containers)=={"api","worker"}
    for c in containers.values():
        assert "@sha256:" in c["image"]
        assert c["securityContext"]["readOnlyRootFilesystem"]
        assert not c["securityContext"]["allowPrivilegeEscalation"]
        assert c["securityContext"]["capabilities"]["drop"]==["ALL"]
        assert c["resources"]["limits"]["memory"]
        assert any(m["name"]=="data" for m in c["volumeMounts"])
    assert containers["worker"]["readinessProbe"]["exec"]["command"]==["python","-m","agentjam.worker_probe"]
    assert "livenessProbe" not in containers["worker"]
    assert "127.0.0.1" in containers["api"]["command"]
    assert all("hostPath" not in v for v in pod["volumes"])
    assert all(e["name"]!="AGENTJAM_API_TOKEN" for e in containers["worker"]["env"])
    assert any(e["name"]=="AGENTJAM_API_TOKEN" and "secretKeyRef" in e["valueFrom"] for e in containers["api"]["env"])
    policy=next(d for d in docs if d["kind"]=="NetworkPolicy")
    assert policy["spec"]["ingress"]==[] and policy["spec"]["egress"]==[]
    config=next(d for d in docs if d["kind"]=="ConfigMap")
    assert config["data"]["AGENTJAM_PROVIDER"]=="mock"
    assert config["data"]["AGENTJAM_SECURITY_POSTURE"]=="restricted"
    assert config["data"]["AGENTJAM_EXECUTION_PROFILE"]=="simulation"
    print("Restricted deployment manifest invariants passed")

if __name__=="__main__":
    main()
