"""Fail-closed checks for an external host. This module never contacts a model."""
import json
import re
import secrets
import unicodedata
from urllib.parse import unquote

from verify import digest, snapshot, verify_skills


WORKFLOW = (
    "Plan the work in small steps. Verify each tool result before relying on it. "
    "Keep a recoverable checkpoint. If an operation fails, identify the cause before "
    "trying again. Before finishing, check that the requested deliverable exists "
    "and matches the stated requirements."
)


def treatment(arm):
    if arm == "baseline":
        return ""
    if arm == "workflow":
        return WORKFLOW
    if arm == "skills":
        return verify_skills(snapshot()[0])
    raise ValueError("Unknown treatment")


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return obj


def normalize(text):
    text = unicodedata.normalize("NFKC", unquote(text)).casefold()
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


PRIVATE = re.compile(
    r"t[0-9]{4}|remote_run|remote_call_id|reviewed_target|target_id|receipt_sha256|"
    r"pilot_records|deployment_records|empty_workspace|cases\.json|official\.json|"
    r"results\.csv|gdt[_ -]?ts|tm[_ -]?score|dfb_inline_|"
    r"(?<![a-z0-9])(?:claude_|agy_)?(?:native|v5)(?![a-z0-9])|"
    r"(?:^|[/\\])(?:baseline|workflow|skills)(?:[/\\]|$)|"
    r"(?<![a-f0-9])[a-f0-9]{64}(?![a-f0-9])"
)


def strings(item):
    if isinstance(item, dict):
        for key, value in item.items():
            yield key
            yield from strings(value)
    elif isinstance(item, list):
        for value in item:
            yield from strings(value)
    elif isinstance(item, str):
        yield item


def tool_text(value):
    if isinstance(value, str):
        return value
    if (isinstance(value, list) and len(value) == 1 and isinstance(value[0], dict)
            and set(value[0]) == {"type", "text"} and value[0].get("type") in ("text", "input_text", "output_text")
            and isinstance(value[0].get("text"), str)):
        return value[0]["text"]
    raise ValueError("Unsupported tool output")


def unwrap(value):
    """Only accept bare handles or the measured timing wrappers, never arbitrary suffixes."""
    if isinstance(value, list):
        if not all(isinstance(p, dict) and set(p) == {"type", "text"}
                   and isinstance(p["text"], str) for p in value):
            raise ValueError("Unexpected receipt metadata")
        if (len(value) == 2 and all(p["type"] == "input_text" for p in value)
                and re.fullmatch(r"Wall time: \d+(?:\.\d+)? seconds\nOutput:", value[0]["text"])):
            return value[1]["text"]
        return tool_text(value)
    if not isinstance(value, str):
        raise ValueError("Invalid handle type")
    timestamp = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"
    wrapped = re.fullmatch(rf"Created At: {timestamp}\nCompleted At: {timestamp}\n(LOCAL_RESULT_[0-9a-f]{{32}})", value)
    return wrapped[1] if wrapped else value


def outputs(body):
    if ("input" in body) == ("messages" in body):
        raise ValueError("Expected exactly one conversation")
    items = body.get("messages", body.get("input"))
    if not isinstance(items, list) or not items:
        raise ValueError("Missing conversation")
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Unsupported message")
        if item.get("type") in ("function_call_output", "custom_tool_call_output"):
            if "role" in item or "content" in item:
                raise ValueError("Ambiguous tool output")
            yield tool_text(item.get("output"))
        elif item.get("role") == "tool":
            yield tool_text(item.get("content"))
        elif item.get("role") == "user" and isinstance(item.get("content"), list):
            for part in item["content"]:
                if isinstance(part, dict) and part.get("type") == "tool_result":
                    yield tool_text(part.get("content"))
        elif item.get("role") not in ("user", "assistant") and item.get("type") not in (
                "function_call", "custom_tool_call", "reasoning"):
            raise ValueError("Unsupported conversation item")


class Boundary:
    """One instance per attempt. Keep all attributes and audit records examiner-side."""

    def __init__(self, arm, *, prompt, private, fixed):
        if not isinstance(prompt, str) or not prompt:
            raise ValueError("Require arm and expected question")
        if not isinstance(private, (tuple, list)) or not private or not all(
                isinstance(s, str) and s.strip() for s in private):
            raise ValueError("Provide private run names, paths and canaries")
        self.session = secrets.token_hex(16)
        if (not isinstance(fixed, dict) or "input" in fixed or "messages" in fixed
                or not isinstance(fixed.get("model"), str) or not fixed["model"]):
            raise ValueError("Pin the request envelope without its conversation")
        self.fixed = canonical(fixed)
        self.private = tuple(normalize(s) for s in private)
        self.prompt = prompt
        self.expected = treatment(arm)
        self.text = self.expected if arm == "skills" else treatment("skills")
        self.fragments = set()
        if arm != "skills":
            self.fragments.update(normalize(s.strip()) for s in self.text.splitlines() if len(s.strip()) >= 64)
            self.fragments.update(snapshot()[0]["skills"])
        if arm != "workflow":
            self.fragments.update(normalize(sentence) for sentence in WORKFLOW.rstrip(".").split(". "))
        self.links = {}
        self.handles = {}
        self.history = []
        self.style = None
        self.requests = []
        self.stopped = False

    def _scan(self, value):
        text = normalize(value)
        if (text in {"arm", "target", "run_id", "task_id", "submission_sha256"}
                or PRIVATE.search(text) or any(key in text for key in self.private)):
            raise ValueError("Private metadata in outbound content")
        if any(fragment in text for fragment in self.fragments):
            raise ValueError("Unexpected instruction fragment")

    def receipt(self, original, *, indirect=False):
        """Project before hashing. Return only a fresh public string, never the private envelope."""
        try:
            if not isinstance(original, dict):
                raise ValueError("Missing executor receipt")
            result = original.get("result")
            if (self.stopped or original.get("type") != "executor_result"
                    or original.get("execution_is_replay") is not False
                    or original.get("state", "completed") != "completed"
                    or not isinstance(result, dict) or type(result.get("returncode")) is not int
                    or result.get("type", "tool_result") != "tool_result"
                    or not all(isinstance(result.get(k), str) for k in ("stdout", "stderr"))):
                raise ValueError("Unresolved or malformed executor receipt")
            public = {k: result[k] for k in ("returncode", "stdout", "stderr")}
            for key in ("stdout", "stderr"):
                self._scan(public[key])
            public["id"] = secrets.token_hex(16)
            text = canonical(public)
            private_hash = digest(canonical(original).encode())
            if private_hash in self.links.values():
                raise ValueError("Duplicate executor receipt")
            self.links[digest(text.encode())] = private_hash
            if indirect:
                handle = "LOCAL_RESULT_" + secrets.token_hex(16)
                self.handles[handle] = text
                return handle
            return text
        except Exception:
            self.stopped = True
            raise

    def restore(self, value):
        """Resolve only known, session-local handles. check() then enforces exact order."""
        try:
            handle = unwrap(value)
            if self.stopped or handle not in self.handles:
                raise ValueError("Unknown receipt handle")
            return self.handles[handle]
        except Exception:
            self.stopped = True
            raise

    def check(self, raw):
        """Inspect final UTF-8 JSON bytes after client transformations; send only the same bytes."""
        try:
            if self.stopped or not isinstance(raw, bytes):
                raise ValueError("Stopped or non-byte request")
            body = json.loads(raw.decode("utf8"), object_pairs_hook=unique)
            if (not isinstance(body, dict) or body.get("previous_response_id") or body.get("store")
                    or body.get("conversation") or body.get("metadata")):
                raise ValueError("Expected a stateless request")
            if canonical({k: v for k, v in body.items() if k not in ("messages", "input")}) != self.fixed:
                raise ValueError("Request envelope drift")
            for value in strings(body):
                if "LOCAL_RESULT_" in value:
                    raise ValueError("Receipt not restored")
                self._scan(value)
            items = body.get("messages", body.get("input"))
            seen = [digest(text.encode()) for text in outputs(body)]
            style = "messages" if "messages" in body else "input"
            if self.style not in (None, style) or items[0].get("role") != "user":
                raise ValueError("Unexpected conversation shape")
            if not self.history and len(items) != 1:
                raise ValueError("Initial request must contain only the original question")
            if seen != list(self.links):
                raise ValueError("Missing, altered, reordered or foreign tool result")
            history = [digest(canonical(item).encode()) for item in items]
            if self.history and history[:len(self.history)] != self.history:
                raise ValueError("History replaced or compacted")
            messages = [i for i in items if i.get("role") == "user"]
            if not messages or tool_text(messages[0].get("content")) != self.prompt:
                raise ValueError("Original question missing or changed")
            for message in messages[1:]:
                parts = message.get("content")
                if not isinstance(parts, list) or not parts or not all(
                        isinstance(p, dict) and p.get("type") == "tool_result" for p in parts):
                    raise ValueError("Additional user instructions")
            instructions = [body[k] for k in ("instructions", "system") if k in body]
            if not all(isinstance(v, str) for v in instructions):
                raise ValueError("Expected plain top-level instruction text")
            if any(i.get("role") in ("developer", "system") for i in items):
                raise ValueError("Use pinned top-level instructions only")
            for text in (WORKFLOW, self.text):
                count = sum(v.count(text) for v in instructions)
                if count != int(self.expected == text) or sum(v.count(text) for v in strings(body)) != count:
                    raise ValueError("Unexpected instruction delivery")
            self.history = history
            self.style = style
            self.requests.append(digest(raw))
            return raw
        except Exception:
            self.stopped = True
            raise
