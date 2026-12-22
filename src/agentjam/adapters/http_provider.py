"""Opt-in, manual text inference over a fixed operator-controlled HTTPS endpoint."""
import http.client
import json
import re
import ssl
from urllib.parse import urlsplit

from agentjam.adapters.oidc_keys import unique_object
from agentjam.modules.credentials.public import CredentialUnavailable
from agentjam.modules.tasks.public import ProviderError

PURPOSE = "provider.http"
MAX_REQUEST = 512 * 1024
MAX_RESPONSE = 256 * 1024
IDLE_TIMEOUT = 20

class HttpTextProvider:
    def __init__(self, url: str, model: str, credentials):
        try:
            endpoint = urlsplit(url)
            if (endpoint.scheme != "https" or not endpoint.hostname
                or endpoint.username is not None or endpoint.password is not None
                or endpoint.query or endpoint.fragment or not endpoint.path.startswith("/")
                or endpoint.path.startswith("//") or "\\" in url
                or any(ord(c) < 33 or ord(c) > 126 for c in url)
                or endpoint.port not in (None, 443)):
                raise ValueError()
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", model):
                raise ValueError()
        except ValueError:
            raise ValueError("Expected trusted HTTPS endpoint and fixed model") from None
        self.endpoint, self.model, self.credentials = endpoint, model, credentials
        # Verify binding at startup without opening a remote connection.
        self._token()

    def _token(self):
        token = self.credentials.resolve(PURPOSE).reveal()
        if not re.fullmatch(r"[A-Za-z0-9._~+/=-]{1,4096}", token):
            raise CredentialUnavailable("Provider credential unavailable")
        return token

    def execute(self, agent, prompt: str) -> str:
        conn = None
        try:
            token = self._token()  # Re-resolve on every authorized invocation.
            body = json.dumps({
                "model": self.model,
                "messages": [{"role": "system", "content": agent.instructions},
                             {"role": "user", "content": prompt}],
                "stream": False,
                "max_tokens": 1024,
            }, ensure_ascii=False).encode("utf-8")
            if len(body) > MAX_REQUEST:
                raise ValueError()
            # No shell, proxy inheritance, redirects, tools or model-selected URLs.
            conn = http.client.HTTPSConnection(self.endpoint.hostname, 443,
                                               timeout=IDLE_TIMEOUT, context=ssl.create_default_context())
            conn.request("POST", self.endpoint.path, body,
                         {"Content-Type": "application/json", "Accept": "application/json",
                          "Authorization": "Bearer " + token})
            response = conn.getresponse()
            if response.status != 200 or response.getheader("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                raise ValueError()
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise ValueError()
            document = json.loads(raw, object_pairs_hook=unique_object)
            choices = document["choices"]
            if not isinstance(choices, list) or len(choices) != 1:
                raise ValueError()
            choice = choices[0]
            message = choice["message"]
            text = message["content"]
            if (choice["finish_reason"] != "stop" or message.get("role") != "assistant"
                or message.get("tool_calls") or message.get("function_call")
                or not isinstance(text, str) or not text.strip() or token in text):
                raise ValueError()
            return text
        except (CredentialUnavailable, OSError, http.client.HTTPException, ValueError,
                KeyError, TypeError, AttributeError, RecursionError):
            # Do not expose remote errors, prompt, endpoint or credentials. No retry.
            raise ProviderError("HTTP text provider execution failed") from None
        finally:
            if conn is not None:
                conn.close()
