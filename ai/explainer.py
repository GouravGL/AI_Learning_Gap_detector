"""Ollama selects student-friendly wording drawn from approved evidence."""
import json
import os
from threading import BoundedSemaphore
from urllib.request import ProxyHandler, Request, build_opener
from urllib.error import URLError

from pydantic import BaseModel, ConfigDict, ValidationError


class Explanation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    selected_reason: str
    correct_reason: str
    foundation: str
    worked_example: str
    follow_up: str


def curated_choices(q, choice, example=None):
    selected = q["options"][choice]
    correct = q["options"][q["answer"]]["text"]
    wrong = selected["text"]
    why = q["explanation"]
    tag = selected["misconception"]
    resource = q["resources"][0]
    if example is None:
        example = q
    result = example["options"][example["answer"]]["text"]
    worked = f'{example["prompt"]} {example["explanation"]} Result: {result}.'
    return {
        "selected_reason": [f"You chose {wrong}. One possible reason is this distractor pattern: {tag}. {why}",
                            f"Choosing {wrong} may reflect this pattern: {tag}. {why}"],
        "correct_reason": [f"The correct answer is {correct}. {why}", f"{why} This gives {correct}."],
        "foundation": [resource["body"], why],
        "worked_example": [worked],
        "follow_up": [resource["practice"], f'Review {resource["title"]}, then answer another question.'],
    }


def select_model(names, preferred):
    for candidate in (preferred, "llama3", "llama3.2", "llama3.1", "qwen2.5", "qwen3", "gemma3", "mistral", "phi4", "gemma2"):
        for name in sorted(names):
            if name == candidate or name.split(":")[0] == candidate:
                return name
    raise ValueError("No compatible local text model")


MODEL_SLOT = BoundedSemaphore(1)


def ollama_payload(options, model, timeout=30):
    return ollama_json(
        "Choose exactly one provided string for each field. Return a JSON object with the same keys "
        "and selected strings as values. Do not write new facts, links or assessment results.",
        options, "json", model, timeout)


def bounded_json(response, maximum=64_000):
    raw = response.read(maximum + 1)
    if len(raw) > maximum:
        raise ValueError("Provider response exceeds the configured size limit.")
    return json.loads(raw)


def ollama_json(instruction, data, schema, model, timeout=30, on_text=None):
    # A stopped stream can still be closing its connection when the learner retries.
    if not MODEL_SLOT.acquire(timeout=min(2, timeout) if on_text else 0):
        raise OSError("Local model is busy")
    try:
        if on_text:
            on_text("")
        return _generate(instruction, data, schema, model, timeout, on_text)
    finally:
        MODEL_SLOT.release()


def _generate(instruction, data, schema, model, timeout, on_text=None):
    local = build_opener(ProxyHandler({}))
    port = int(os.getenv("LEARNING_GAP_OLLAMA_PORT","11434"))
    if not 0 < port <= 65535:
        raise ValueError("Invalid local model port")
    base = f"http://127.0.0.1:{port}"
    with local.open(base+"/api/tags", timeout=2) as response:
        installed = bounded_json(response, 256_000)["models"]
    model = select_model([item["name"] for item in installed], model)
    prompt = instruction + "\n" + json.dumps(data, ensure_ascii=False)
    request = Request(base+"/api/generate",
                      data=json.dumps({"model": model, "prompt": prompt, "format": schema,
                                       "stream": on_text is not None, "options": {"temperature": 0}}).encode(),
                      headers={"Content-Type": "application/json"})
    with local.open(request, timeout=timeout) as response:
        if on_text is not None:
            from ai.streaming import read_draft
            return read_draft(response,"ndjson",on_text,timeout)
        return bounded_json(response)["response"]


def explain(q, choice, example=None, *, use_ai=True, transport=ollama_payload):
    if choice == q["answer"]:
        raise ValueError("Mistake explanations require an incorrect answer.")
    options = curated_choices(q, choice, example)
    fallback = Explanation.model_validate({key: strings[0] for key, strings in options.items()})
    model = os.environ.get("LEARNING_GAP_OLLAMA_MODEL", "llama3")
    if use_ai and model and os.getenv("LEARNING_GAP_ENV") != "production" and os.getenv("LEARNING_GAP_AI_PROVIDER", "ollama") == "ollama":
        try:
            result = Explanation.model_validate_json(transport(options, model))
            if all(value in options[field] for field, value in result.model_dump().items()):
                return result, "Ollama · validated curated wording"
        except (OSError, URLError, ValueError, TypeError, KeyError, ValidationError):
            pass
    return fallback, "Curated offline explanation"
