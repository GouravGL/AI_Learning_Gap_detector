from secrets import token_urlsafe
from contextlib import nullcontext
import json


from ai import providers
from database import backend


def test_remote_postgres_requires_hostname_and_verified_tls(monkeypatch):
    calls = []
    monkeypatch.setattr(backend, "ThreadedConnectionPool",
                        lambda *args, **options: calls.append(options))
    backend.Postgres("postgresql://operator@db.example.org/learning?sslmode=require")
    assert calls[-1]["sslmode"] == "verify-full"
    assert calls[-1]["sslrootcert"] == backend.certifi.where()
    backend.Postgres("postgresql://operator@localhost/learning")
    assert "sslmode" not in calls[-1]








def test_hosted_provider_sends_only_reviewed_input_to_configured_endpoint(monkeypatch):
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "hosted")
    monkeypatch.setenv("LEARNING_GAP_AI_ENDPOINT", "https://model.example.org/v1")
    monkeypatch.setenv("LEARNING_GAP_AI_MODEL", "test-model")
    monkeypatch.setenv("LEARNING_GAP_AI_KEY", token_urlsafe(24))
    schema, material = {"type":"object"}, {"excerpt":"Reviewed text"}

    class Opener:
        def open(self, request, timeout):
            assert request.full_url == "https://model.example.org/v1"
            assert timeout == 12 and json.loads(request.data)["messages"][-1]["content"] == json.dumps(material)
            content = b'{"choices":[{"message":{"content":"{}"}}]}'
            return nullcontext(type("Response", (), {"read": lambda *_: content})())

    def check_opener(handler):
        assert handler.redirect_request(None,None,302,"",{},"https://other.example.org") is None
        return Opener()

    monkeypatch.setattr(providers, "build_opener", check_opener)
    assert providers.draft_json("Draft one question.",material,schema,"unused") == "{}"
