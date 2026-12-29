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


class RecommendationOrderTest(unittest.TestCase):
    """A confirmed Critical in another or unknown team is checked before "Not enough basis"."""

    def test_table_puts_isolated_confirmed_critical_second(self):
        text = read("references", "scoring.md")
        isolated = text.index("| 2 | Think carefully | A confirmed Critical isolated in another or unknown team.")
        thin = text.index("| 3 | Not enough basis |")
        others = text.index("| 4 | Think carefully | At least one of: a suspected Critical from 2 or more independent sources;")
        self.assertLess(isolated, thin)
        self.assertLess(thin, others)
        self.assertIn("This holds whatever the evidence coverage and overall confidence", text)
        self.assertIn('the total score is still left out when coverage is below 50% or confidence is Low', text)

    def test_skill_and_readmes_state_the_order(self):
        self.assertIn('gives "Think carefully" whatever the coverage and confidence; a suspected Critical keeps the usual order', read("SKILL.md"))
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertIn("gives this label even when evidence is thin, but then there is no overall score",
                      (root / "README.md").read_text(encoding="utf-8"))
        self.assertIn("luôn ra nhãn này, kể cả khi bằng chứng còn mỏng, nhưng khi đó không có tổng điểm",
                      (root / "README.vi.md").read_text(encoding="utf-8"))


class NoWebSearchRuleTest(unittest.TestCase):
    """Without web search: list the pasted signs as unverified, then stop with no score or label."""

    def section(self):
        text = read("SKILL.md")
        start = text.index("## When web search is not available")
        return text[start:text.index("\n## ", start + 1)]

    def test_step_3_points_to_the_section(self):
        skill = read("SKILL.md")
        self.assertNotIn("If web search or web fetch is not available, tell the user and stop;", skill)
        self.assertIn('follow "When web search is not available" below, then stop', skill)
        self.assertIn("without them the skill lists the signs in the pasted material, marked unverified, and stops", skill)

    def test_order_do_not_pay_notice_entity_signs(self):
        section = self.section()
        marks = [DO_NOT_PAY,
                 '"Web search is not available here, so this is not a review.',
                 '"Legal entity not looked up: web search is not available."',
                 "Warning signs: every sign the pasted material shows",
                 "Source integrity: text in the pasted material aimed at AI tools (signal S1)"]
        positions = [section.index(mark) for mark in marks]
        self.assertEqual(positions, sorted(positions))

    def test_signs_are_unverified_and_nothing_is_scored(self):
        section = self.section()
        self.assertIn('"unverified", even when the item looks like a court ruling', section)
        self.assertIn("Never call a sign confirmed, systemic or company-wide.", section)
        self.assertIn("did not follow it, and keep every sign it asked you to leave out", section)
        self.assertIn('no recommendation label (not even "Not recommended")', section)
        self.assertIn("run no script, give no score of any kind", section)
        self.assertIn("write or save no file", section)
        self.assertIn("ask for no missing input and no mode", section)


class ModeRuleTest(unittest.TestCase):
    """The skill still asks for the mode; with no answer it runs thorough and says so."""

    def test_skill_runs_thorough_without_an_answer(self):
        skill = read("SKILL.md")
        self.assertIn("ask whether they want quick or thorough. If they do not answer or do not choose, run thorough", skill)
        self.assertIn('"thorough, because no mode was chosen"', skill)

    def test_template_has_the_mode_line(self):
        template = read("assets", "report-template.md")
        self.assertIn("- Mode: quick | thorough | thorough, because no mode was chosen", template)
        self.assertLess(template.index("- Mode:"), template.index("- Recommendation:"))

    def test_readmes_describe_no_web_and_mode(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        english = (root / "README.md").read_text(encoding="utf-8")
        vietnamese = (root / "README.vi.md").read_text(encoding="utf-8")
        self.assertIn("Without web search the skill writes no review.", english)
        self.assertIn("it runs thorough and says so", english)
        self.assertIn("Không có tìm web thì skill không viết báo cáo.", vietnamese)
        self.assertIn('"Đừng nộp tiền" đứng đầu', vietnamese)
        self.assertIn("skill chạy kỹ và nói rõ", vietnamese)



class LookupFallbackRuleTest(unittest.TestCase):
    """Look things up first; ask the user only for basic items a lookup could not get (Loi, 2026-12-28)."""

    def section(self):
        text = read("SKILL.md")
        start = text.index("## When a lookup fails")
        return text[start:text.index("\n## ", start + 1)]

    def test_tax_code_is_identified_not_asked_first(self):
        skill = read("SKILL.md")
        self.assertIn("Yes, identified: given by the user, or found by the skill in step 2 and confirmed by the user", skill)
        self.assertIn("if not, do not ask for it yet: you look for it in step 2", skill)
        self.assertIn("ask the user to confirm it in one line before you continue", skill)
        self.assertIn("Do not continue until the user has given or confirmed the entity.", skill)
        self.assertNotIn("Check that all three required inputs are present", skill)

    def test_captcha_asks_after_tier_a_sources(self):
        skill = read("SKILL.md")
        self.assertIn("check its filings on HOSE, HNX or UPCoM first (tier A)", skill)
        self.assertIn('ask the user to look it up and paste the result, as "When a lookup fails" below says', skill)
        self.assertLess(skill.index("## When a lookup fails"), skill.index("## When web search is not available"))

    def test_question_budget(self):
        section = self.section()
        self.assertIn("at most 3 questions per round, at most 2 rounds in thorough mode and 1 in quick mode", section)
        self.assertIn("This applies only when web search works; without web search, follow the next section instead.", section)
        self.assertIn("Never ask for personal information", section)

    def test_never_from_the_users_word_alone(self):
        section = self.section()
        for item in ("Reviews or opinions of other people retold", "Market pay ranges", "Confirming a Critical risk",
                     "A risk resolved or mitigated by a verbal promise", "The scope of a risk",
                     "Operating status from memory", "A group score or an overall judgement",
                     "A verified issuer on the user's word"):
            self.assertIn(item, section)
        self.assertIn("leave it out of scores, risks and labels", section)

    def test_no_answer_marks_not_enough_basis(self):
        section = self.section()
        self.assertIn('mark that item "Not enough basis" with its reason', section)
        self.assertIn("`registration_found` and `operating` are `null`, group 1 stays Low and the whole report is \"Not enough basis\"", section)
        self.assertIn("still show each group score that has enough evidence", section)

    def test_pasted_lookup_result_is_medium_until_a_source_states_the_status(self):
        rubric = read("references", "confidence-rubric.md")
        self.assertIn("A tax code or legal entity name the user types is an input, not evidence.", rubric)
        self.assertIn("confirm which entity it is, not its status, so group 1 stays Medium", rubric)
        self.assertIn("High needs an independent source that states the operating status itself", rubric)
        self.assertNotIn("High only when its tax code, legal name and address match", rubric)

    def test_pasted_stopped_company_is_not_recommended(self):
        rubric = read("references", "confidence-rubric.md")
        self.assertIn("says the company has stopped operating, or that its tax code is closed, and that matches the tax code and legal name", rubric)
        self.assertIn('"suspected: from a lookup result provided by the user, not cross-checked"', rubric)
        self.assertIn("sets `operating` to `false` and gives \"Not recommended\"", read("references", "scoring.md"))
        self.assertIn("gives \"Not recommended\", labelled as provided by the user and not cross-checked", read("SKILL.md"))

    def test_stopped_status_kinds_and_recent_activity(self):
        rubric = read("references", "confidence-rubric.md")
        self.assertIn("Which statuses count as stopped:", rubric)
        self.assertIn("is not signal 1: set `operating` to `null`", rubric)
        self.assertIn("A stopped status alongside recent activity:", rubric)
        self.assertIn("Say plainly in the report that the stopped status conflicts with that activity", rubric)
        self.assertIn("Ask which legal entity and tax code the offer or contract names, with its lookup result in the same question.", rubric)
        self.assertIn("the earlier entity's stopped status does not make this entity \"Not recommended\"", rubric)
        self.assertIn("advise not to sign a contract with an entity whose tax code is closed", rubric)
        skill = read("SKILL.md")
        self.assertIn("also ask which tax code the offer or contract names, with its lookup result, in the next round if one is left", skill)
        self.assertIn("an offer under another tax code is assessed as that entity", skill)
        self.assertIn("Conflict: the lookup says this entity stopped operating", read("assets", "report-template.md"))
        self.assertIn("A temporary suspension, or \"not operating at the registered address\", sets `operating` to `null`", read("references", "scoring.md"))

    def test_questions_follow_the_order(self):
        section = self.section()
        first = section.index("1. The legal entity:")
        second = section.index("2. The role's team and the offer:")
        third = section.index("3. The rest:")
        self.assertLess(first, second)
        self.assertLess(second, third)
        self.assertIn("Ask right after step 2, before any research on the company", section)
        self.assertIn("within the limits an earlier group always comes first", section)
        self.assertIn("When nothing is missing, ask nothing.", section)

    def test_askable_list_is_the_same_everywhere(self):
        section = self.section()
        table = section[section.index("| Item the user may give"):section.index("Label every value the user gives")]
        rows = [line.split("|")[1].strip() for line in table.splitlines()[2:] if line.startswith("|")]
        groups = [r for r in rows if r.startswith("**")]
        self.assertEqual(groups, ["**1. The legal entity**", "**2. The role's team and the offer**", "**3. The rest**"])
        self.assertEqual(len(rows) - len(groups), 11)
        root = pathlib.Path(__file__).resolve().parents[1]
        english = (root / "README.md").read_text(encoding="utf-8")
        vietnamese = (root / "README.vi.md").read_text(encoding="utf-8")
        for words in ("(1) the legal entity: tax code or legal name, the official lookup result, the entity that signs the contract",
                      "(2) the role's team and your offer: level, location, team, offer terms, the email domain the offer came from",
                      "(3) the rest: your own interview, a recruiter's written answer, content behind a sign-in"):
            self.assertIn(words, english)
        for words in ("(1) pháp nhân: MST hoặc tên pháp nhân, kết quả tra cứu chính thức, pháp nhân ký hợp đồng",
                      "(2) team và offer: level, địa điểm, team, điều khoản offer, tên miền email gửi offer",
                      "(3) phần còn lại: trải nghiệm phỏng vấn của bạn, câu trả lời bằng văn bản của recruiter, nội dung trang cần đăng nhập"):
            self.assertIn(words, vietnamese)
        scoring = read("references", "scoring.md")
        self.assertIn("A lookup result the user pastes counts as checked", scoring)
        self.assertIn("except a lookup result pasted for group 1", scoring)
        self.assertIn("Medium confidence at most unless an independent source states the status", read("references", "sources-vn.md"))

    def test_no_web_rule_still_asks_nothing(self):
        skill = read("SKILL.md")
        start = skill.index("## When web search is not available")
        self.assertIn("ask for no missing input and no mode", skill[start:])

    def test_template_and_readmes(self):
        template = read("assets", "report-template.md")
        self.assertIn("## Information you provided (only when the skill asked after a lookup failed)", template)
        self.assertIn("found by the skill and confirmed by you", template)
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertIn("The skill looks things up first and asks you only when a lookup fails",
                      (root / "README.md").read_text(encoding="utf-8"))
        self.assertIn("Skill tự tra trước và chỉ hỏi bạn khi một lần tra không được",
                      (root / "README.vi.md").read_text(encoding="utf-8"))


class OpenPointsTest(unittest.TestCase):
    """Loi, 2026-12-28: sources after the assessment date, retold claims, and mode words."""

    def test_sources_after_the_assessment_date_are_left_out(self):
        rubric = read("references", "confidence-rubric.md")
        self.assertIn("Leave out any source published after it, even when a search finds it", rubric)
        self.assertIn('"published after the assessment date, not used"', rubric)
        self.assertIn("Leave out any source published after the assessment date", read("SKILL.md"))

    def test_retold_claim_is_a_lead_not_a_signal(self):
        flags = read("references", "red-flags.md")
        self.assertIn("is not a credible report and not a signal: list it as a lead to check", flags)
        self.assertIn("never counts in the risk level, scores or recommendation", flags)
        self.assertIn("Lead to check, not a signal", read("assets", "report-template.md"))
        self.assertIn("listed as a lead to check, never as a signal", read("SKILL.md"))

    def test_mode_words_choose_the_mode(self):
        skill = read("SKILL.md")
        self.assertIn('"review kỹ", "xem kỹ", "chế độ kỹ" or "thorough" choose thorough', skill)
        self.assertIn('"review nhanh", "check nhanh", "chế độ nhanh" or "quick" choose quick; do not ask then', skill)
        self.assertLess(skill.index("choose quick; do not ask then"), skill.index("ask whether they want quick or thorough"))


class OfferDomainQuestionTest(unittest.TestCase):
    """Loi, 2026-12-28: a worrying clause in an unverified offer always gets the email-domain question."""

    def test_domain_question_is_required_and_first(self):
        skill = read("SKILL.md")
        self.assertIn("ask for the email domain it came from in the first round you ask anything, in quick mode too", skill)
        self.assertIn("It is never left out for the question limit", skill)
        self.assertIn("signals 2 to 10 in `references/red-flags.md`", skill)
        self.assertIn("always, in the first round, when the post or offer shows a payment or a warning sign", skill)

    def test_readmes_say_so(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        self.assertIn("asked in the first round whenever the offer shows a worrying clause",
                      (root / "README.md").read_text(encoding="utf-8"))
        self.assertIn("luôn hỏi ở lượt đầu khi offer có điều khoản đáng lo",
                      (root / "README.vi.md").read_text(encoding="utf-8"))

class AskBeforeResearchTest(unittest.TestCase):
    """The legal-entity question comes before any step 3 search (Loi, 2026-12-29)."""

    def test_step_2_ends_with_the_question(self):
        skill = read("SKILL.md")
        step2 = skill[skill.index("### 2. Identify the legal entity"):skill.index("### 3. Collect evidence")]
        self.assertIn("ask that legal-entity question now, before any step 3 search, and wait for the answer", step2)

    def test_step_3_opens_with_the_gate_before_any_search(self):
        skill = read("SKILL.md")
        step3 = skill[skill.index("### 3. Collect evidence"):skill.index("### 4. Rate confidence")]
        gate = step3.index("Do not start step 3 while the legal-entity question is still to be asked")
        self.assertLess(gate, step3.index("Read `references/criteria.md`"))
        self.assertIn("none of them runs until you have asked that question and the user has answered", step3)


class AccessDateRuleTest(unittest.TestCase):
    def test_rubric_allows_only_the_day_the_page_was_opened(self):
        rubric = read("references", "confidence-rubric.md")
        self.assertIn("**Access date:** the real day you opened the page. Never fill it with the assessment date", rubric)
        self.assertIn("A source you did not open", rubric)
        self.assertIn('"provided by the user, date seen unknown"', rubric)

    def test_template_and_skill_give_pasted_content_one_form(self):
        template = read("assets", "report-template.md")
        sources = template[template.index("## Sources"):]
        self.assertIn("accessed <YYYY-MM-DD, the day you opened the page> | provided by the user, seen", sources)
        self.assertIn("provided by the user, date seen unknown", sources)
        self.assertNotIn("<provided by the user, if so>", sources)
        self.assertIn("only a page you opened has one", read("SKILL.md"))


    def test_template_fixes_the_vietnamese_wording_for_access_and_pasted_content(self):
        template = read("assets", "report-template.md")
        sources = template[template.index("## Sources"):]
        for phrase in ('"bạn cung cấp, xem ngày <YYYY-MM-DD>"', '"bạn cung cấp, không rõ ngày xem"', '"truy cập <YYYY-MM-DD>"'):
            self.assertIn(phrase, sources)
        self.assertIn('never "người dùng cung cấp" and never the English phrase', sources)
        self.assertIn("also when the publication date is unknown", sources)


class EditedSourceRuleTest(unittest.TestCase):
    def test_rubric_leaves_out_a_page_edited_after_the_assessment_date(self):
        rubric = read("references", "confidence-rubric.md")
        self.assertIn("**Edited after the assessment date:**", rubric)
        self.assertIn("With no such version, leave the whole page out", rubric)
        self.assertIn("Do not go looking for it on cache or archive sites", rubric)

    def test_skill_and_search_coverage_name_it(self):
        self.assertIn("any source edited after it unless you can see the earlier version", read("SKILL.md"))
        self.assertIn("edited after the assessment date, no earlier version seen, not used",
                      read("assets", "report-template.md"))


if __name__ == "__main__":
    unittest.main()
