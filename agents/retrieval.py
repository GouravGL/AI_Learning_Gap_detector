"""Small local lexical index. Only authored notes and examples enter this cache."""
from functools import lru_cache
import re

from datasets.content import TOPICS
from agents.models import Source

EXAMPLES = {
    "variables":"If int score starts at 8 and you assign 3 to it, the new stored value is 3.",
    "operators":"With integer operands, 17 / 4 gives 4. Four groups of four fit, with one left over.",
    "conditionals":"For a limit of 10, the test value >= 10 accepts 10 itself. Try 9, 10 and 11.",
    "loops":"Start i at 1 and repeat while i < 4, increasing i each time. The body sees 1, 2 and 3. At 4 it stops.",
    "arrays":"In int marks[] = {12, 18}, marks[0] is 12 and marks[1] is 18. Index 2 is outside the array.",
    "functions":"If bump receives int x by value and increments x, the caller's integer keeps its original value.",
    "pointers":"If p holds the address of n, writing 9 through *p changes n to 9. Draw an arrow from p to n.",
    "structures":"After copying a structure that contains an integer field, changing that integer in the copy leaves the original integer alone.",
}


@lru_cache(maxsize=1)
def index():
    return {key: {"definition":body,"example":EXAMPLES[key],"practice":practice,
                  "prerequisites":", ".join(parents) or "No prerequisite concepts in the catalog."}
            for key, _, parents, body, practice in TOPICS}


def resolve(text, fallback):
    words = set(re.findall(r"[a-z]+",text.lower()))
    synonyms = {"iteration":"loops", "while":"loops", "dereference":"pointers", "indirection":"pointers",
                "subscript":"arrays","indexing":"arrays","branch":"conditionals","precedence":"operators",
                "parameter":"functions","members":"structures","assignment":"variables"}
    for word in re.findall(r"[a-z]+",text.lower()):
        if word in synonyms:
            return synonyms[word]
    for key, title, *_ in TOPICS:
        if any(word in words or word.rstrip("s") in words for word in (key, *title.lower().split())
               if len(word)>2 and word not in {"and","data","statements","expressions"}):
            return key
    return fallback


def retrieve(topic, kind):
    return [Source(ref=f"notes/{topic}/{key}",text=value) for key,value in index().get(topic,{}).items()
            if key in kind]
