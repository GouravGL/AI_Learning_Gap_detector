"""Keep validated live previews and cancellation private to this Streamlit request."""

from queue import Empty, Queue
from threading import Event, Thread

import streamlit as st

from ai.streaming import TeachingCancelled


def reply(service, student, response, message):
    events = Queue()
    cancelled = Event()

    def emit(text):
        if cancelled.is_set():
            raise TeachingCancelled()
        if text:
            events.put(("preview", text))

    def run():
        try:
            service.inspect(student, response, message, stream=emit)
        except TeachingCancelled:
            events.put(("cancelled", None))
        except Exception as exc:
            events.put(("error", exc))
        else:
            events.put(("done", None))

    preview = st.empty()
    control = st.empty()
    pending = st.empty()
    control.button(
        "Cancel reply", key=f"cancel-reply-{response}", on_click=cancelled.set
    )
    worker = Thread(target=run, daemon=True)
    worker.start()
    try:
        while True:
            try:
                kind, value = events.get(timeout=0.15)
            except Empty:
                # A Streamlit stop or rerun interrupts this UI call even before the provider's first token.
                pending.caption(
                    "Stopping reply…"
                    if cancelled.is_set()
                    else "Checking the teaching response…"
                )
                continue
            if kind == "error":
                raise value
            if kind != "preview":
                return
            preview.text(value)
    finally:
        cancelled.set()
        pending.empty()
        preview.empty()
        control.empty()
