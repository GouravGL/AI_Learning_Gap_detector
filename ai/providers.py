"""Optional hosted question drafting over an OpenAI-compatible JSON API."""
import json
import os
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from ai.explainer import MODEL_SLOT, bounded_json, ollama_json


class _NoRedirect(HTTPRedirectHandler):
    """Keep the provider credential scoped to the configured HTTPS origin."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def draft_json(instruction, data, schema, local_model, on_text=None):
    provider = os.getenv("LEARNING_GAP_AI_PROVIDER", "offline" if
                         os.getenv("LEARNING_GAP_ENV") == "production" else "ollama")
    if provider == "ollama":
        stream_options={"on_text":on_text} if on_text else {}
        return ollama_json(instruction, data, schema, local_model, timeout=12,**stream_options)
    if provider != "hosted":
        raise ValueError("Model drafting is disabled.")
    url = os.getenv("LEARNING_GAP_AI_ENDPOINT", "")
    model, key = os.getenv("LEARNING_GAP_AI_MODEL"), os.getenv("LEARNING_GAP_AI_KEY")
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or not model or not key:
        raise ValueError("Hosted drafting needs an HTTPS provider and server-side credentials.")
    payload = {"model": model, "messages": [
        {"role": "system", "content": instruction + " Return a JSON object matching " + json.dumps(schema)},
        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
    ], "response_format": {"type": "json_object"}}
    if on_text:
        payload["stream"]=True
    if not MODEL_SLOT.acquire(blocking=False):
        raise OSError("Model request queue is busy.")
    try:
        request = Request(url, data=json.dumps(payload).encode(), method="POST",
                          headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        with build_opener(_NoRedirect()).open(request, timeout=12) as response:
            if on_text and "text/event-stream" in response.headers.get("Content-Type",""):
                from ai.streaming import read_draft
                return read_draft(response,"sse",on_text,12)
            result = bounded_json(response)
        return result["choices"][0]["message"]["content"]
    finally:
        MODEL_SLOT.release()
