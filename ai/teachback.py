"""A short prediction dialogue scoped to one student's already-graded response."""

import re

from datasets.teachback import DIVMOD_PROBE, PROBES
from datasets.teaching_notes import TRANSFER_EXAMPLES


def exchange(topic, prompt, turns, material):
    text = " ".join(prompt.casefold().replace("’", "'").split()).strip(" .?!")
    previous = turns[-1]["method"] if turns else ""
    probe = DIVMOD_PROBE if material.probe == "python-divmod" else PROBES.get(topic)
    if probe and previous in ("teachback:ask", "teachback:hint"):
        labels = {
            "a": 0,
            "b": 1,
            "first": 0,
            "second": 1,
            "first one": 0,
            "second one": 1,
        }
        labels.update({label.casefold(): i for i, label in enumerate(probe.choices)})
        prediction = re.sub(r"^(?:i think |my guess is |option |choice )", "", text)
        parts = re.split(r"[, ]+because\b", prediction, maxsplit=1)
        choice = labels.get(parts[0].strip())
        if choice is not None:
            picked = probe.choices[choice]
            outcome = (
                "Yes."
                if choice == probe.answer
                else f"You picked {picked}. In this example the answer is {probe.choices[probe.answer]}."
            )
            if choice == probe.answer and len(parts) == 2:
                outcome = "Your prediction is correct. Compare your explanation with this rule."
            return (
                "teachback:feedback",
                f"{outcome} {probe.reason}\n\nBack in your question, {material.steps[-1]} Which part would you like to unpack?",
            )
    confused = re.search(
        r"\b(?:i(?:'m| am) (?:still )?(?:lost|confused)|still (?:confused|lost|unclear)|(?:do not|don't|didn't|did not|cannot|can't) (?:get|understand|follow)|doesn.t (?:click|make sense)|another way|different approach|break it down|explain (?:that |it )?again|go over (?:it|that) again)\b",
        text,
    )
    if not confused:
        return None
    if probe and previous == "teachback:ask":
        illustration = (
            material.examples[0] if material.examples else material.foundation
        )
        guide = (
            f"Look at the worked visual, “{material.visual.title}”. "
            if material.visual
            else ""
        )
        return (
            "teachback:hint",
            f"{guide}{illustration}\n\nReturn to the prediction: {probe.question}\nA. {probe.choices[0]}\nB. {probe.choices[1]}\n\nWhich rule would you use first? You can also reply A or B.",
        )
    if probe and previous not in {
        "teachback:hint",
        "teachback:feedback",
        "teachback:worked",
    }:
        bridge = "Let's try a small example together."
        step = re.fullmatch(r"focus:step:(\d+)", previous)
        if step and 1 <= int(step[1]) <= len(material.steps):
            bridge = f"You were asking about step {step[1]}: {material.steps[int(step[1]) - 1]} Let's try the idea on a smaller example."
        return (
            "teachback:ask",
            f"{bridge} {probe.question}\n\nA. {probe.choices[0]}\nB. {probe.choices[1]}\n\nWhat do you predict? Reply A or B. This is an ungraded conversation.",
        )
    if not material.probe and topic in TRANSFER_EXAMPLES and previous != "teachback:worked":
        question, steps = TRANSFER_EXAMPLES[topic]
        return "teachback:worked", question + "\n\n" + "\n".join(
            f"{i}. {v}" for i, v in enumerate(steps, 1)
        ) + "\n\nWhich change in this example affects the result?"
    example = material.examples[0] if material.examples else material.foundation
    return (
        "teachback:bridge",
        f"{example}\n\nNow look at the first step in your problem: {material.steps[0]}\n\nWhich part is unclear: the starting information, the operation, or the result?",
    )
