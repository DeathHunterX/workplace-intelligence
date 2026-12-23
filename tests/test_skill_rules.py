"""Checks that rules which live only in the skill's instructions stay in place.

Outside v1 scope the skill runs no script, so these rules can only be checked in the text the model reads
(run: python3 -m unittest discover -s tests).
"""

import os
import pathlib
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, "..", "company-review")

DO_NOT_PAY = "Do not pay: this post or offer asks you to pay to be hired, a serious warning sign (signal 2)."
NOTICE = "Outside v1 scope: limited review, no score or recommendation."


def read(*parts):
    with open(os.path.join(SKILL, *parts), encoding="utf-8") as fh:
        return fh.read()


def out_of_scope_section(skill_md):
    start = skill_md.index("Outside v1 scope (not an IT company")
    end = skill_md.index("\n\n", skill_md.index("\n- ", start) + 1)
    return skill_md[start:end]


class OutOfScopePaymentWarningTest(unittest.TestCase):
    def test_skill_puts_the_do_not_pay_warning_first(self):
        section = out_of_scope_section(read("SKILL.md"))
        self.assertIn(DO_NOT_PAY, section)
        self.assertIn("put this warning first in the report, before the limited-review notice", section)
        self.assertIn("It is a warning, not a recommendation label", section)
        # The warning rule comes before the rule that opens the report with the notice.
        self.assertLess(section.index(DO_NOT_PAY), section.index("- Open the report with"))

    def test_template_starts_the_summary_with_the_warning_before_the_notice(self):
        template = read("assets", "report-template.md")
        comment = template[template.index("<!-- Outside v1 scope"):template.index("-->")]
        self.assertIn(DO_NOT_PAY, comment)
        self.assertLess(comment.index(DO_NOT_PAY), comment.index(NOTICE))
        self.assertIn("start the Summary with", comment)

    def test_skill_still_uses_no_label_outside_scope(self):
        section = out_of_scope_section(read("SKILL.md"))
        self.assertIn("do not run `scripts/score.py`", section)
        self.assertIn("do not use any recommendation label", section)
        self.assertNotIn("Not recommended for this post", section)


class UnverifiedPostRuleTest(unittest.TestCase):
    def test_red_flags_states_the_general_rule(self):
        text = read("references", "red-flags.md")
        self.assertRegex(text, re.compile(r"Signs from a post or offer whose issuer is not verified count for that post or offer only"))
        self.assertIn("not only for payment", text)

    def test_scoring_and_skill_repeat_it(self):
        self.assertIn("**Issuer not verified, any sign:**", read("references", "scoring.md"))
        self.assertIn("Every sign from a post or offer whose issuer is not verified counts for that post or offer only",
                      read("SKILL.md"))


class NoScriptRuleTest(unittest.TestCase):
    """Without scripts/score.py there is no score, but warnings and "Not recommended" still apply."""

    def section(self):
        text = read("references", "scoring.md")
        start = text.index("## When the script cannot run")
        return text[start:text.index("\n## ", start + 1)]

    def test_skill_no_longer_scores_by_hand(self):
        skill = read("SKILL.md")
        self.assertNotIn("apply the rules in `references/scoring.md` by hand", skill)
        self.assertIn("If `scripts/score.py` cannot run, give no score of any kind", skill)
        self.assertIn('"When the script cannot run"', skill)
        self.assertNotIn("If code execution is not available, apply the rules in this file by hand", read("references", "scoring.md"))

    def test_no_score_of_any_kind(self):
        section = self.section()
        for item in ("no group scores", "no Workplace Quality Score", "no score cap", "no Role Fit Score"):
            self.assertIn(item, section)
        self.assertIn("No score: the scoring script could not run here.", section)

    def test_not_recommended_still_applies(self):
        section = self.section()
        self.assertIn("a confirmed Critical that is systemic or in the role's team", section)
        self.assertIn("no business registration found or the company stopped operating", section)
        self.assertIn("a confirmed request for candidates to pay money", section)
        self.assertIn("still gets \"Not recommended\" for that post or offer only", section)
        self.assertIn("list every signal at the top of the report", section)

    def test_other_labels_need_the_script(self):
        section = self.section()
        self.assertIn("No recommendation label: the scoring script could not run here", section)
        self.assertIn('Never give "Go ahead", "Continue but clarify first" or "Not enough basis" without the script', section)
        self.assertIn('never give "Think carefully" for any other reason', section)

    def test_isolated_confirmed_critical_keeps_think_carefully(self):
        section = self.section()
        self.assertIn('**"Think carefully":**', section)
        self.assertIn("a confirmed Critical isolated in another team or in a team the evidence does not name", section)
        self.assertIn("`same_team_as_role` false or null", section)
        self.assertIn("when no condition for \"Not recommended\" holds", section)
        self.assertIn('"Think carefully" for a confirmed Critical isolated in another or unknown team', read("SKILL.md"))
        template = read("assets", "report-template.md")
        comment = template[template.index("<!-- When scripts/score.py could not run"):]
        self.assertIn('Use "Think carefully" only for a confirmed Critical isolated in another or unknown team', comment[:comment.index("-->")])

    def test_readmes_describe_think_carefully_without_script(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertIn('A confirmed Critical in another team, or in a team the evidence does not name, still gets "Think carefully".',
                      (root / "README.md").read_text(encoding="utf-8"))
        self.assertIn('Critical đã xác nhận ở nhóm khác, hoặc chưa rõ ở nhóm nào, vẫn ra "Cân nhắc kỹ".',
                      (root / "README.vi.md").read_text(encoding="utf-8"))

    def test_template_has_the_no_script_note(self):
        template = read("assets", "report-template.md")
        comment = template[template.index("<!-- When scripts/score.py could not run"):]
        comment = comment[:comment.index("-->")]
        self.assertIn("No score: the scoring script could not run here.", comment)
        self.assertIn("No recommendation label: the scoring script could not run here", comment)


if __name__ == "__main__":
    unittest.main()
