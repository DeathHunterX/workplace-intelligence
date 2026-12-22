"""Checks that rules which live only in the skill's instructions stay in place.

Outside v1 scope the skill runs no script, so these rules can only be checked in the text the model reads
(run: python3 -m unittest discover -s tests).
"""

import os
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


if __name__ == "__main__":
    unittest.main()
