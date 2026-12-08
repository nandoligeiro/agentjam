"""Restricted MCP 2025-06-18 Streamable HTTP JSON subset.
Trusted HTTPS servers only; no SSE, redirects, proxy inheritance or dynamic calls.
"""
import http.client
import json
import re
import ssl
from urllib.parse import urlsplit
from agentjam.adapters.oidc_keys import unique_object

VERSION="2025-06-18"
MAX_RESPONSE=65536

class McpHttp:
    def __init__(self,url,credentials,purpose):
        endpoint=urlsplit(url)
        if (endpoint.scheme!="https" or not endpoint.hostname or endpoint.username
            or endpoint.password or endpoint.query or endpoint.fragment or not endpoint.path
            or any(ord(c)<33 or ord(c)>126 for c in url)):
            raise ValueError("Expected trusted HTTPS MCP endpoint")
        self.endpoint=endpoint
        self.credentials=credentials
        self.purpose=purpose

    def exchange(self,method,params,request_id,session=None):
        token=self.credentials.resolve(self.purpose).reveal()
        if not re.fullmatch(r"[A-Za-z0-9._~+/=-]{1,4096}",token):
            raise ValueError("Invalid MCP credential")
        headers={"Content-Type":"application/json","Accept":"application/json, text/event-stream",
                 "Authorization":"Bearer "+token,"MCP-Protocol-Version":VERSION}
        if session is not None:
            headers["Mcp-Session-Id"]=session
        message={"jsonrpc":"2.0","method":method,"params":params}
        if request_id is not None:
            message["id"]=request_id
        conn=http.client.HTTPSConnection(self.endpoint.hostname,self.endpoint.port or 443,
                                        timeout=5,context=ssl.create_default_context())
        try:
            conn.request("POST",self.endpoint.path,json.dumps(message).encode(),headers)
            response=conn.getresponse()
            if request_id is None:
                if response.status!=202:
                    raise ValueError("MCP notification rejected")
                return None,session
            if response.status!=200 or response.getheader("Content-Type","").split(";")[0].strip().lower()!="application/json":
                raise ValueError("Unsupported MCP response")
            new_session=response.getheader("Mcp-Session-Id")
            if new_session is not None:
                if not re.fullmatch(r"[!-~]{1,256}",new_session) or (session is not None and session!=new_session):
                    raise ValueError("Invalid MCP session")
                session=new_session
            raw=response.read(MAX_RESPONSE+1)
            if len(raw)>MAX_RESPONSE:
                raise ValueError("MCP response too large")
            document=json.loads(raw,object_pairs_hook=unique_object)
            if not isinstance(document,dict) or document.get("jsonrpc")!="2.0" or type(document.get("id")) is not int or document["id"]!=request_id or "error" in document or not isinstance(document.get("result"),dict):
                raise ValueError("Invalid MCP response")
            return document["result"],session
        finally:
            conn.close()
