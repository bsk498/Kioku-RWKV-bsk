"""aqt/reviewer.py for the tests: the RWKV fork's own methods (copied from its
source) around recording stand-ins for the rest."""
import ast, sys, textwrap
src_path, out_path = sys.argv[1], sys.argv[2]
src = open(src_path, encoding="utf-8").read()
tree = ast.parse(src)
want = ["_getTypedAnswer", "_onTypedAnswer", "_review_actions_are_blocked",
        "_current_question_is_rendered", "_answer_actions_are_blocked"]
found = {}
for node in ast.walk(tree):
    if isinstance(node, ast.ClassDef) and node.name == "Reviewer":
        for item in node.body:
            if isinstance(item, ast.FunctionDef) and item.name in want:
                found[item.name] = ast.get_source_segment(src, item)
missing = [w for w in want if w not in found]
assert not missing, missing
body = "\n\n".join(textwrap.indent(textwrap.dedent(found[w]), "    ") for w in want)
open(out_path, "w").write('''from __future__ import annotations
from typing import Any

class ReviewerBottomBar:
    def __init__(self, reviewer): self.reviewer = reviewer

class Reviewer:
    # --- copied from the fork's aqt/reviewer.py ---
''' + body + '''

    # --- stand-ins ---
    def __init__(self, mw=None):
        self.mw = mw; self.calls = []; self.card = None; self.state = None
        self.typeCorrect = None; self.typedAnswer = None; self._question_rendered = True
        self._question_update_id = 7; self._reps = 3; self.web = None; self.bottom = None

    def _showAnswer(self): self.calls.append(("_showAnswer", self.typedAnswer))

    def _answerCard(self, ease): self.calls.append(("_answerCard", ease))
''')
print("fake reviewer with", ", ".join(want))
