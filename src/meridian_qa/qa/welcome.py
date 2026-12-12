"""Recognize greetings without sending them through handbook retrieval."""
import re

GREETING = re.compile(
    r"^\s*(?:good\s+(?:morning|afternoon|evening)|hello|hi(?:ya)?|hey|hola|bonjour|"
    r"namaste|namaskar|greetings|ciao|salut|hallo|नमस्ते|नमस्कार)(?!\w)"
    r"(?:\s+(?:there|everyone|bot|assistant)\b)?[\s,.!?:;–—-]*",
    re.IGNORECASE,
)
WELCOME_REPLY = (
    "Hello! What would you like to know about Meridian Vale? I can help with admissions, "
    "programmes and fees, placements, academic policies, and campus life. "
    "You can ask a question like **When do B.Tech applications close for 2027 entry?**"
)


def split_greeting(question):
    match = GREETING.match(question)
    if match:
        remainder = question[match.end():].strip()
        if re.fullmatch(r"(?:how are you|how.s it going|what.s up)[?! .]*", remainder, re.I):
            remainder = ""
        return True, remainder
    return False, question
