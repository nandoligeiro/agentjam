# ADR 0029 — Local identity abstraction and pinned-key JWT pilot

Status: proposed.

Preserve loopback Host/Origin restrictions and the default local token mode. Optional oidc mode validates RS256 JWTs against one operator-pinned RSA public key, exact issuer, audience, key ID, expiry, issued-at and subject. Subjects map to explicit locally configured roles; token role claims are ignored. No local token fallback in oidc mode. This is a limited JWT access-token verification pilot, not a full OIDC login flow. Configure a dedicated API audience and issuer access-token policy; no discovery, JWKS rotation, interactive SSO, revocation or token-type enforcement yet.

Workspace-wide operator retains existing local permissions and existing provider policy gates; viewer may only read health, runtime aggregate metrics and own identity. No tenant/resource ownership or per-agent RBAC. Authenticated non-read HTTP admissions are recorded before route dispatch using a hashed issuer/subject identifier and method. Audit write failure blocks mutation. Admission does not attest route success, and does not correlate to queued execution, approval lifecycle or background actor. Existing execution audit remains unchanged. No raw token or subject stored in admission audit. Retention and external integrity remain release gates.

Install optional oidc extra and configure trusted public key file and explicit role map. Real IdP interoperability and deployment review required. Existing loopback restrictions intentionally prohibit remote deployment. Do not expose shared enterprise service. Synthetic signature, claim and role tests only. #5 remains open.
