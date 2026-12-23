import json
import unittest

from boundary import Boundary, WORKFLOW, canonical, treatment
from verify import digest, snapshot, verify_skills


PROMPT = "Return the fixture result."
SECRET = "private-job-canary"
TEXT = verify_skills(snapshot()[0])


def fixture(arm="baseline", style="chat"):
    envelope = {"model": "fixture"}
    if treatment(arm):
        envelope["instructions" if style == "responses" else "system"] = treatment(arm)
    guard = Boundary(arm, prompt=PROMPT, private=[SECRET], fixed=envelope)
    messages = [{"role": "user", "content": PROMPT}]
    body = {**envelope, ("input" if style == "responses" else "messages"): messages}
    return guard, body, messages


def original(out="OK", rc=0):
    return dict(type="executor_result", execution_is_replay=False, call_id="host-only",
                result=dict(stdout=out, stderr="", returncode=rc, remote_run=SECRET,
                            child_supervision={"private_path": SECRET}))


class BoundaryTests(unittest.TestCase):
    def test_three_arms_and_three_wire_shapes(self):
        for style in ("chat", "messages", "responses"):
            for arm in ("baseline", "workflow", "skills"):
                for out, rc in (("OK", 0), ("failed", 1), ("long" * 5000, 124)):
                    with self.subTest(style=style, arm=arm, rc=rc):
                        g, body, messages = fixture(arm, style)
                        g.check(canonical(body).encode())
                        public = g.receipt(original(out, rc))
                        self.assertEqual(json.loads(public)["returncode"], rc)
                        self.assertNotIn(SECRET, public)
                        self.assertNotIn("host-only", public)
                        messages.append({
                            "chat": dict(role="tool", content=public),
                            "messages": dict(role="user", content=[dict(type="tool_result", content=public)]),
                            "responses": dict(type="function_call_output", output=public)
                        }[style])
                        wire = canonical(body).encode()
                        self.assertIs(g.check(wire), wire)
                        self.assertEqual((len(g.requests), len(g.links)), (2, 1))

    def test_unknown_malformed_and_replay_stop_session(self):
        for bad in (None, dict(original(), state="unknown"), dict(original(), execution_is_replay=True),
                    dict(original(), result={}), original(SECRET), original("T\u200b0000"),
                    original("DFB_INLINE_unrestored"), original(rc=True)):
            g, body, _ = fixture()
            with self.assertRaises(ValueError):
                g.receipt(bad)
            with self.assertRaises(ValueError):
                g.check(canonical(body).encode())

    def test_missing_tampered_duplicate_or_foreign_output(self):
        for action in ("missing", "tamper", "duplicate", "foreign"):
            g, body, messages = fixture()
            g.check(canonical(body).encode())
            text = g.receipt(original())
            if action == "foreign":
                text = fixture()[0].receipt(original())
            if action == "tamper":
                text = text.replace("OK", "FAKE")
            if action != "missing":
                messages.extend([dict(role="tool", content=text)] * (2 if action == "duplicate" else 1))
            with self.assertRaises(ValueError):
                g.check(canonical(body).encode())

    def test_no_hidden_context(self):
        fragment = next(line for line in TEXT.splitlines() if len(line) > 80)
        for value in (SECRET, "%54%30%30%30%30", "foo/skills/out", "remote_run", "0" * 64,
                      "official.json", TEXT, fragment, WORKFLOW.split(". ")[1], "/run/workflow/output"):
            g, body, messages = fixture()
            g.check(canonical(body).encode())
            messages.append(dict(role="assistant", content=value))
            with self.assertRaises(ValueError):
                g.check(canonical(body).encode())

    def test_question_envelope_history_and_duplicates(self):
        for edit in ("question", "envelope", "new", "duplicate", "replace", "system"):
            g, body, messages = fixture()
            g.check(canonical(body).encode())
            messages.append(dict(role="assistant", content="OK"))
            g.check(canonical(body).encode())
            if edit == "question":
                messages[0]["content"] = "other"
            if edit == "envelope":
                body["model"] = "other"
            if edit == "new":
                messages.append(dict(role="user", content="extra hint"))
            if edit == "replace":
                messages.pop()
            if edit == "system":
                messages.append(dict(role="system", content="extra hint"))
            wire = canonical(body).encode()
            if edit == "duplicate":
                wire = b'{"model":"other",' + wire[1:]
            with self.assertRaises(ValueError):
                g.check(wire)

    def test_no_prefilled_turns_or_foreign_roles(self):
        for first in (True, False):
            g, body, messages = fixture()
            if not first:
                g.check(canonical(body).encode())
            messages.append(dict(role="assistant" if first else "external", content="extra"))
            with self.assertRaises(ValueError):
                g.check(canonical(body).encode())

    def test_condition_must_match(self):
        self.assertEqual(digest(WORKFLOW.encode()), "dbe446be3ec0750870646d277e9bbc818580afa8fdce905a666de0f9214e7ea0")
        for arm, text in (("baseline", TEXT), ("skills", ""), ("skills", TEXT + TEXT),
                          ("workflow", ""), ("workflow", TEXT), ("workflow", WORKFLOW * 2),
                          ("baseline", WORKFLOW), ("skills", WORKFLOW + TEXT), ("workflow", {WORKFLOW: ""})):
            fixed = dict(model="demo", system=text)
            g = Boundary(arm, private=[SECRET], prompt=PROMPT, fixed=fixed)
            with self.assertRaises(ValueError):
                g.check(canonical(dict(fixed, messages=[dict(role="user", content=PROMPT)])).encode())

    def test_wrapped_long_result(self):
        g, body, messages = fixture()
        g.check(canonical(body).encode())
        out = "Z" * 65536 + "end"
        handle = g.receipt(original(out), indirect=True)
        for wrapped in (handle, [dict(type="text", text=handle)],
                        [dict(type="input_text", text="Wall time: 0.0009 seconds\nOutput:"),
                         dict(type="input_text", text=handle)],
                        "Created At: 2026-01-01T00:00:00Z\nCompleted At: 2026-01-01T00:00:01Z\n" + handle):
            self.assertEqual(json.loads(g.restore(wrapped))["stdout"], out)
        messages.append(dict(role="tool", content=g.restore(handle)))
        g.check(canonical(body).encode())

    def test_foreign_tampered_and_unrestored_handles(self):
        other = fixture()[0].receipt(original(), indirect=True)
        for wrap in (lambda h: other, lambda h: h + "hint", lambda h: "prefix\n" + h,
                     lambda h: [dict(type="text", text=h, extra="hint")],
                     lambda h: [dict(type="input_text", text="Output:"), dict(type="input_text", text=h)]):
            g, body, _ = fixture()
            handle = g.receipt(original(), indirect=True)
            with self.assertRaises(ValueError):
                g.restore(wrap(handle))
            with self.assertRaises(ValueError):
                g.restore(handle)
        g, body, messages = fixture()
        g.check(canonical(body).encode())
        messages.append(dict(role="assistant", content=other))
        with self.assertRaises(ValueError):
            g.check(canonical(body).encode())

    def test_reordered_handles(self):
        g, body, messages = fixture()
        g.check(canonical(body).encode())
        handles = [g.receipt(original(s), indirect=True) for s in ("one", "two")]
        messages.extend(dict(role="tool", content=g.restore(h)) for h in reversed(handles))
        with self.assertRaises(ValueError):
            g.check(canonical(body).encode())
