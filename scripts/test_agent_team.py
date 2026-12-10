import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location("agent_team", Path(__file__).parents[1] / "agent_team.py")
agent_team = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(agent_team)


class AgentTeamTests(unittest.TestCase):
    def test_unsourced_advisor_claims_use_disclosed_segment_and_risk_evidence(self):
        root = Path(__file__).parents[1]
        run = root / 'runs/AMZN_2026-12-09_21-17-27_EST'
        if not run.exists(): self.skipTest('Saved filing evidence unavailable')
        facts = agent_team.json.loads((run / 'facts.json').read_text())
        report = ('## Investment Recommendation\n\n**Main support:** Uncited claim.\n\n'
                  '**Main risk:** Uncited claim.\n\n**Monitor:** Uncited claim.\n')
        result = agent_team.repair_advisor_evidence(report, run, facts)
        self.assertIn('AWS segment sales increased 39%', result)
        self.assertIn('One risk disclosed in the annual filing', result)
        self.assertNotIn('Uncited claim', result)
        self.assertFalse([row for row in agent_team.verification_rows(result, run, facts) if row['mark'] != 'correct'])

    def test_semantic_review_conflicting_with_saved_current_year_is_disclosed_and_saved(self):
        facts={'fiscal_year_end':'2026-06-30','prior_fiscal_year_end':'2025-06-30','concepts':{'total_revenue':{'current':{'end':'2026-06-30','val':10},'prior':{'end':'2025-06-30','val':9}}}}
        raw='There are no comparable annual results provided in the filings for the current fiscal year (2026).'
        with tempfile.TemporaryDirectory() as tmp, patch.object(agent_team,'verifier_model',return_value=raw) as call:
            result=agent_team.verifier_node({'run_dir':tmp,'model':'test','report':'Filings read: 10-K\n## Overview\nNo numeric claim.\n','facts':facts})
            self.assertEqual(call.call_count,1)
            self.assertEqual(result['semantic_status'],'unavailable')
            self.assertIn('conflicts with the saved annual facts',Path(result['verified_report']).read_text())
            self.assertEqual((Path(tmp)/'semantic_verification_raw.md').read_text().strip(),raw)

    def test_verifier_rejects_markdown_prompt_echo_without_answer(self):
        with patch.dict(agent_team.os.environ, {'API_KEY': 'test'}), patch.object(
                agent_team, 'direct_model_completion', return_value='### System:\nInstructions\n\n### User:\nPacket'):
            self.assertEqual(agent_team.verifier_model({'model': 'test'}, '', {}, {}), '__DETERMINISTIC_SEMANTIC_FALLBACK__')

    def test_verifier_extracts_markdown_assistant_after_echo(self):
        with patch.dict(agent_team.os.environ, {'API_KEY': 'test'}), patch.object(
                agent_team, 'direct_model_completion', return_value='### System:\nInstructions\n\n### Assistant:\nReview complete.'):
            self.assertEqual(agent_team.verifier_model({'model': 'test'}, '', {}, {}), 'Review complete.')

    def test_verifier_discloses_unavailable_semantic_review(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(agent_team, 'verifier_model', return_value='__DETERMINISTIC_SEMANTIC_FALLBACK__') as call:
            state = {'run_dir': tmp, 'model': 'test', 'report': 'Filings read: 10-K\n## Overview\nNo numeric claim.\n', 'facts': {'concepts': {}}}
            result = agent_team.verifier_node(state)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(result['semantic_status'], 'unavailable')
            self.assertIn('Semantic review unavailable', Path(result['verified_report']).read_text())
            self.assertEqual(agent_team.json.loads((Path(tmp) / 'semantic_verification.json').read_text())['status'], 'unavailable')

    def test_verifier_preserves_model_warnings(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(agent_team, 'verifier_model', return_value='A claim lacks support.'):
            state = {'run_dir': tmp, 'model': 'test', 'report': 'Filings read: 10-K\n## Overview\nNo numeric claim.\n', 'facts': {'concepts': {}}}
            result = agent_team.verifier_node(state)
            text = Path(result['verified_report']).read_text()
            self.assertEqual(result['semantic_status'], 'completed')
            self.assertIn('A claim lacks support.', text)
            self.assertIn('does not mean every claim is supported', text)

    def test_verifier_discloses_truncated_provider_response(self):
        with patch.dict(agent_team.os.environ, {'API_KEY': 'test'}), patch.object(agent_team, 'direct_model_completion', side_effect=ValueError('provider completion was not complete: length')) as call:
            result = agent_team.verifier_model({'model': 'test'}, '', {}, {})
            self.assertEqual(result, '__DETERMINISTIC_SEMANTIC_FALLBACK__')
            self.assertTrue(call.call_args.kwargs['require_complete'])

    def test_source_gate_preserves_generated_filing_inventory(self):
        report = 'Filings read: 10-K (0000123456-26-000001)\n## Overview\n'
        self.assertEqual(agent_team.source_gate(report, Path('.'), {}), report)

    def test_positive_operating_cash_flow_cannot_be_described_as_cash_burn(self):
        facts = {'concepts': {'cash_from_operations': {'tag': 'us-gaap:NetCashProvidedByUsedInOperatingActivities', 'current': {'val': 1200, 'start': '2025-01-01', 'end': '2025-12-31'}}}}
        text = '## Investment Recommendation\n\n**Insight: High cash burn threatens growth.**\n\n**Valuation limit:** Negative operating margin and high cash burn.\n'
        result = agent_team.guard_report_semantics(text, Path('.'), facts)
        self.assertNotIn('cash burn', result.lower())
        self.assertIn('operating cash flow', result.lower())
        self.assertIn('1,200', result)
        marks = agent_team.verification_rows(result, Path('.'), facts)
        self.assertTrue(marks)
        self.assertTrue(all(mark['mark'] == 'correct' for mark in marks))

    def test_product_revenue_guidance_keeps_its_metric(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '8-K_exhibit_99_1.txt').write_text('Product revenue of $6.232 billion, representing 39% year-over-year growth.\n')
            text = 'Management guided revenue of $6.232 billion, representing 39% growth. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=1] -->'
            result = agent_team.guard_report_semantics(text, run, {'concepts': {}})
            self.assertIn('guided product revenue', result)

    def test_loss_makes_cash_conversion_not_meaningful(self):
        facts = {'concepts': {
            'net_income': {'tag': 'net', 'current': {'val': -100, 'end': '2025-12-31'}},
            'cash_from_operations': {'tag': 'cfo', 'current': {'val': 150, 'end': '2025-12-31'}},
            'capex': {'tag': 'capex', 'current': {'val': 25, 'end': '2025-12-31'}}}}
        text = agent_team.deterministic_financial_section(facts, [])
        self.assertIn('not meaningful when net income is not positive', text)
        self.assertNotIn('Cash conversion: -150.00%', text)
        self.assertIn('operating cash flow exceeded capital spending', text)

    def test_negative_cash_flow_proxy_is_not_called_positive(self):
        facts = {'concepts': {
            'net_income': {'tag': 'net', 'current': {'val': -100, 'end': '2025-12-31'}},
            'cash_from_operations': {'tag': 'cfo', 'current': {'val': 10, 'end': '2025-12-31'}},
            'capex': {'tag': 'capex', 'current': {'val': 25, 'end': '2025-12-31'}}}}
        section = agent_team.deterministic_financial_section(facts, [])
        self.assertIn('cash-flow proxy improves', section)
        self.assertNotIn('remains positive', section)

    def test_model_positive_proxy_claim_is_corrected_for_zero_and_negative(self):
        for cfo in (25, 10):
            facts = {'concepts': {
                'cash_from_operations': {'tag': 'cfo', 'current': {'val': cfo, 'end': '2025-12-31'}},
                'capex': {'tag': 'capex', 'current': {'val': 25, 'end': '2025-12-31'}}}}
            line = '**Insight: The cash-flow proxy is positive.**'
            result = agent_team.guard_report_semantics(line, Path('.'), facts)
            self.assertNotIn('is positive', result)
            self.assertIn('did not exceed', result)

    def test_model_process_note_does_not_enter_client_narrative(self):
        text = 'The filing reports revenue. Note: The comparable_sales_table field in the JSON packet was empty, so it was not included.\n'
        clean = agent_team.sanitize_role_output(text)
        self.assertIn('The filing reports revenue.', clean)
        self.assertNotIn('JSON packet', clean)

    def test_malformed_insight_heading_is_normalized(self):
        text = '### **Insight: * **Demand momentum:** Customers adopted the platform.**'
        clean = agent_team.sanitize_role_output(text)
        self.assertEqual(clean, '**Insight: Demand momentum: Customers adopted the platform.**')

    def test_missing_advisor_risk_and_limit_get_filing_bounded_fallbacks(self):
        facts = {'concepts': {
            'cash_from_operations': {'tag': 'cfo', 'current': {'val': 150, 'end': '2025-12-31'}},
            'capex': {'tag': 'capex', 'current': {'val': 25, 'end': '2025-12-31'}},
            'net_income': {'tag': 'net', 'current': {'val': -100, 'end': '2025-12-31'}},
            'operating_income': {'tag': 'op', 'current': {'val': -80, 'end': '2025-12-31'}}}}
        report = '## Investment Recommendation\n\n**Main support:** Evidence.\n\n**Monitor:** Check cash.\n'
        result = agent_team.repair_investment_context(report, facts)
        self.assertIn('**Main risk:**', result)
        self.assertIn('operating loss', result)
        self.assertIn('**Valuation limit:**', result)

    def test_unsupported_high_capital_spending_risk_is_not_asserted(self):
        facts = {'concepts': {
            'cash_from_operations': {'tag': 'cfo', 'current': {'val': 1200, 'end': '2025-12-31'}},
            'capex': {'tag': 'capex', 'current': {'val': 100, 'end': '2025-12-31'}},
            'operating_income': {'tag': 'op', 'current': {'val': -80, 'end': '2025-12-31'}}}}
        result = agent_team.guard_report_semantics('**Main risk:** High capital spending constrains cash generation.\n', Path('.'), facts)
        self.assertNotIn('High capital spending', result)
        self.assertIn('operating loss', result)

    def test_qualitative_insight_with_fabricated_xbrl_source_is_not_retained(self):
        facts = {'concepts': {'total_revenue': {'tag': 'revenue', 'current': {'val': 100, 'end': '2025-12-31'}}}}
        text = '**Insight: The market will expand.** <!-- [source: xbrl|tag=fake|period=2025-12-31|value=999] -->\n'
        result = agent_team.validate_insight_sources(text, Path('.'), facts)
        self.assertNotIn('The market will expand', result)
        self.assertIn('not established', result.lower())

    def test_repeated_financial_insight_gets_distinct_advisor_monitor(self):
        facts = {'concepts': {
            'cash_from_operations': {'tag': 'cfo', 'current': {'val': 50, 'end': '2025-12-31'}},
            'capex': {'tag': 'capex', 'current': {'val': 10, 'end': '2025-12-31'}}}}
        financial = agent_team.deterministic_financial_section(facts, []).splitlines()[-1]
        report = '## Valuation Insights\n' + financial + '\n## Investment Recommendation\n' + financial + '\n'
        result = agent_team.validate_insight_sources(report, Path('.'), facts)
        self.assertEqual(result.count('operating cash flow exceeded capital spending'), 1)
        self.assertIn('free-cash-flow proxy was 40', result)

    def test_advisor_insight_does_not_imply_positive_cash_flow(self):
        facts = {'concepts': {
            'cash_from_operations': {'tag': 'cfo', 'current': {'val': 10, 'end': '2025-12-31'}},
            'capex': {'tag': 'capex', 'current': {'val': 25, 'end': '2025-12-31'}}}}
        insight = agent_team.filing_insight_for_section('Investment Recommendation', facts)
        self.assertIn('proxy was -15', insight)
        self.assertNotIn('positive', insight)
        self.assertTrue(all(row['mark'] == 'correct' for row in agent_team.verification_rows(insight, Path('.'), facts)))

    def test_missing_research_insight_gets_a_sourced_revenue_monitor(self):
        facts = {'concepts': {'total_revenue': {'tag': 'rev', 'current': {'val': 120, 'end': '2025-12-31'}, 'prior': {'val': 100, 'end': '2024-12-31'}}}}
        report = '## Overview\nReported context.\n\n## Valuation Insights\nDetails.\n'
        result = agent_team.validate_insight_sources(report, Path('.'), facts)
        self.assertIn('Annual revenue changed 20.00%', result.split('## Valuation Insights')[0])
        self.assertIn('source: ratio', result)

    def test_distinct_filing_insights_use_saved_financial_facts(self):
        def fact(tag, value):
            return {'tag': tag, 'current': {'val': value, 'end': '2025-12-31'}}
        facts = {'concepts': {'total_revenue': fact('rev', 120), 'operating_income': fact('op', -12), 'net_income': fact('net', -8)}}
        facts['concepts']['total_revenue']['prior'] = {'val': 100, 'end': '2024-12-31'}
        report = '\n'.join('## ' + section + '\n**Insight: An unsupported forecast.**' for section in ('Overview', 'Market Positioning and Growth Outlook', 'Future Developments and Strategic Recommendations'))
        result = agent_team.validate_insight_sources(report, Path('.'), facts)
        self.assertIn('revenue changed 20.00%', result)
        self.assertIn('operating margin was -10.00%', result)
        self.assertIn('reports a net loss', result)
        self.assertNotIn('Not established', result)
        self.assertEqual(len(set(line for line in result.splitlines() if line.startswith('**Insight:'))), 3)
        marks = agent_team.verification_rows(result, Path('.'), facts)
        self.assertTrue(all(row['mark'] == 'correct' for row in marks), marks)

    def test_existing_line_does_not_support_unrelated_insight(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-K.txt').write_text('The company sells office furniture.\n')
            line = '**Insight: Demand will double.** <!-- [source: line|file=10-K.txt|line=1] -->'
            self.assertIn('Not established', agent_team.validate_insight_sources(line, run, {'concepts': {}}))
            quote = '**Insight: The company sells office furniture.** <!-- [source: line|file=10-K.txt|line=1] -->'
            self.assertEqual(agent_team.validate_insight_sources(quote, run, {'concepts': {}}), quote)

    def test_advisor_fallback_keeps_following_lines_separate(self):
        facts = {'concepts': {
            'cash_from_operations': {'tag': 'cfo', 'current': {'val': 150, 'end': '2025-12-31'}},
            'capex': {'tag': 'capex', 'current': {'val': 25, 'end': '2025-12-31'}},
            'net_income': {'tag': 'net', 'current': {'val': 10, 'end': '2025-12-31'}}}}
        report = '## Investment Recommendation\n\n**Insight: Unsupported.**\n\nNext paragraph.\n'
        result = agent_team.repair_investment_context(report, facts)
        self.assertIn('-->\n\nNext paragraph.', result)

    def test_qualitative_insight_cannot_use_invented_ratio_inputs(self):
        facts = {'concepts': {'cash': {'tag': 'cash', 'current': {'val': 100, 'end': '2025-12-31'}}}}
        text = '**Insight: Cash generation is strong.** <!-- [source: ratio|operation=subtract|inputs=999;1|result=998|definition=cash minus spending] -->\n'
        result = agent_team.validate_insight_sources(text, Path('.'), facts)
        self.assertIn('not established', result.lower())
    def test_cloud_brands_in_explicit_competitor_list_resolve_to_parents(self):
        filing = "Our competition includes the following:\n•\nAmazon Web Services (AWS), Microsoft Azure, and Google Cloud Platform."
        peers = agent_team.discover_peer_tickers(filing, [], "SNOW")
        self.assertEqual({p["ticker"] for p in peers}, {"AMZN", "MSFT", "GOOGL"})
        self.assertTrue(all("other businesses" in p["basis"] for p in peers))

    def test_later_material_8_k_is_saved_as_a_recent_event(self):
        earnings = agent_team.sec.Filing("8-K", "0000000000-00-000010", "2026-11-17", "earnings.htm", "2026-11-17")
        event = agent_team.sec.Filing("8-K", "0000000000-00-000011", "2026-12-04", "event.htm", "2026-12-04")

        class EventClient:
            def get(self, _url):
                class Response:
                    content = b"<html><body>Item 5.02 Departure of Directors or Certain Officers</body></html>"
                return Response()

        with patch.object(agent_team.sec, "accepted_time", return_value="2026-12-04 16:00:00"):
            selected = agent_team.latest_material_event(EventClient(), "0000000001", [event, earnings], earnings)
        self.assertIsNotNone(selected)
        self.assertEqual(selected.accession, event.accession)

    def test_earnings_release_is_not_duplicated_as_a_recent_event(self):
        earnings = agent_team.sec.Filing("8-K", "0000000000-00-000010", "2026-11-17", "earnings.htm", "2026-11-17")
        self.assertIsNone(agent_team.latest_material_event(object(), "0000000001", [earnings], earnings))

    def test_recent_material_event_source_is_eligible_for_numeric_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "recent_material_event_8-K.txt").write_text("The board approved $150 million.\n")
            mark, _ = agent_team.machine_mark(
                "The board approved $150 million.", "$150",
                {"kind": "line", "file": "recent_material_event_8-K.txt", "line": "1"}, run, {"concepts": {}},
            )
            self.assertEqual(mark, "correct")

    def test_model_client_has_a_bounded_timeout(self):
        captured = {}

        class Client:
            pass

        def fake_client(**kwargs):
            captured.update(kwargs)
            return Client()

        with patch.object(agent_team, "AsyncOpenAI", side_effect=fake_client), \
             patch.object(agent_team, "set_default_openai_client"), \
             patch.object(agent_team, "set_tracing_disabled"):
            agent_team.agents_model("test-key", "test-model")

        self.assertEqual(captured["timeout"], 120.0)
        self.assertEqual(captured["max_retries"], 2)

    def test_verifier_marks_a_null_ratio_as_unsupported_instead_of_crashing(self):
        mark, detail = agent_team.machine_mark(
            "Price-to-earnings: not computed.", "1",
            {"kind": "ratio", "operation": "divide", "inputs": "null;8.68", "result": "null", "definition": "price / EPS"},
            Path("."), {},
        )
        self.assertEqual(mark, "unsupported")
        self.assertIn("cannot be read", detail)

    def test_pre_price_advisor_defers_the_final_rating_to_the_worksheet(self):
        instructions = (Path(__file__).parents[1] / "roles" / "investment_advisor.md").read_text()
        self.assertIn("must not issue the final Buy, Hold, or Sell rating", instructions)
        self.assertIn("sole authoritative client view", instructions)

    def test_roles_require_distinct_bold_insights_for_each_section(self):
        research = (Path(__file__).parents[1] / "roles" / "research_analyst.md").read_text()
        financial = (Path(__file__).parents[1] / "roles" / "financial_analyst.md").read_text()
        advisor = (Path(__file__).parents[1] / "roles" / "investment_advisor.md").read_text()
        self.assertIn("three distinct standalone bold insight lines", research)
        self.assertIn("**Insight:", financial)
        self.assertIn("**Insight:", advisor)

    def test_roles_require_business_mechanism_and_falsifiable_monitor(self):
        research = (Path(__file__).parents[1] / "roles" / "research_analyst.md").read_text()
        advisor = (Path(__file__).parents[1] / "roles" / "investment_advisor.md").read_text()
        manager = (Path(__file__).parents[1] / "roles" / "strategy_manager.md").read_text()
        self.assertIn("business cause of the number", research)
        self.assertIn("falsifiable monitor", research)
        self.assertIn("business model, strategy, or guidance", advisor)
        self.assertIn("Team Ledger evidence chain", manager)
        self.assertIn("recent_material_sec_event", research)

    def test_role_output_sanitizer_removes_instruction_echo_and_heading_levels(self):
        raw = (
            "#### Demand momentum: 3/5 — Filing-backed demand evidence.\n\n"
            "### Main support:\n\nSupport.\n\n"
            "**Insight:** A filing-backed investor implication.\n<!-- [source: line|file=8-K.txt|line=8] -->\n\n"
            "### Citation Contract\n\nUse these exact hidden source records after the sentence."
        )
        cleaned = agent_team.sanitize_role_output(raw)
        self.assertIn("**Demand momentum:** 3/5", cleaned)
        self.assertIn("**Main support:**", cleaned)
        self.assertIn("**Insight: A filing-backed investor implication.**", cleaned)
        self.assertIn("file=8-K.txt|line=8", cleaned)
        self.assertNotIn("Citation Contract", cleaned)
        self.assertNotIn("####", cleaned)

    def test_role_output_sanitizer_normalizes_two_line_market_score(self):
        raw = "**Demand momentum:** Demand declined.\nScore: 2/5, Source: 8-K.txt:L17"
        cleaned = agent_team.sanitize_role_output(raw)
        self.assertIn("**Demand momentum:** 2/5 — Demand declined.", cleaned)
        self.assertIn("file=8-K.txt|line=17", cleaned)

    def test_role_output_sanitizer_normalizes_bulleted_bold_market_score(self):
        raw = "* **Expansion capacity: 4/5 —** Stores and digital channels are expanding."
        cleaned = agent_team.sanitize_role_output(raw)
        self.assertEqual(cleaned, "**Expansion capacity:** 4/5 — Stores and digital channels are expanding.")

    def test_role_output_sanitizer_formats_heading_insight_with_separate_source(self):
        raw = "#### **Insight:** A specific operational monitor.\n<!-- [source: line|file=8-K.txt|line=8] -->"
        cleaned = agent_team.sanitize_role_output(raw)
        self.assertEqual(cleaned, "**Insight: A specific operational monitor.** <!-- [source: line|file=8-K.txt|line=8] -->")

    def test_future_normalizer_prefers_operating_action_to_board_appointment(self):
        content = (
            "A director joined the board.\n\n"
            "**Insight: The board appointment may help growth.** <!-- [source: line|file=8-K.txt|line=2] -->\n\n"
            "Management increased marketing investment and identified competition as a risk.\n\n"
            "**Insight: Marketing must convert into demand despite competition.** <!-- [source: line|file=8-K.txt|line=8] -->"
        )
        normalized = agent_team.normalize_section_insight("Future Developments and Strategic Recommendations", content)
        self.assertNotIn("director joined", normalized)
        self.assertIn("increased marketing investment", normalized)
        self.assertIn("Marketing must convert", normalized)

    def test_n_a_score_placeholder_requires_rework(self):
        outputs = {
            "Research Analyst": "## Overview\nEvidence.\n\n**Insight: Distinct overview.** <!-- [source: line|file=8-K.txt|line=2] -->\n\n## Market Positioning and Growth Outlook\nEvidence.\n\n**Insight: Distinct market.** <!-- [source: line|file=8-K.txt|line=3] -->\n\n## Future Developments and Strategic Recommendations\nEvidence.\n\n**Insight: Distinct future.** <!-- [source: line|file=8-K.txt|line=4] -->",
            "Financial Analyst": "## Valuation Insights\n**Valuation: N/A**\n\n**Insight: Distinct financial.** <!-- [source: line|file=8-K.txt|line=5] -->",
            "Investment Advisor": "## Investment Recommendation\nEvidence.\n\n**Insight: Distinct advisor.** <!-- [source: line|file=8-K.txt|line=6] -->",
        }
        failure = agent_team.placeholder_failure(outputs)
        self.assertEqual(failure["role"], "Financial Analyst")
        self.assertIn("N/A", failure["feedback"])

    def test_research_placeholder_requires_a_section_rework(self):
        outputs = {
            "Research Analyst": (
                "## Overview\nReported evidence.\n\n**Insight: Overview monitor.** <!-- [source: line|file=8-K.txt|line=2] -->\n\n"
                "## Market Positioning and Growth Outlook\n"
                "Demand momentum: 3/5 - the saved evidence does not establish the model's numeric detail in this draft.\n"
                "Expansion capacity: 3/5 - capacity evidence.\nStrategic durability: 3/5 - durability evidence.\n\n"
                "**Insight: Market monitor.** <!-- [source: line|file=8-K.txt|line=3] -->\n\n"
                "## Future Developments and Strategic Recommendations\nPlan evidence.\n\n"
                "**Insight: Future monitor.** <!-- [source: line|file=8-K.txt|line=4] -->"
            ),
            "Financial Analyst": "## Valuation Insights\nFinancial evidence.\n\n**Insight: Financial monitor.** <!-- [source: ratio|operation=divide|inputs=2;1|result=2|definition=test] -->",
            "Investment Advisor": "## Investment Recommendation\n**Main support:** x\n**Main risk:** y\n**Monitor:** z\n**Valuation limit:** q\n\n**Insight: Advisor monitor.** <!-- [source: line|file=8-K.txt|line=5] -->",
        }
        failure = agent_team.structure_failure(outputs)
        self.assertEqual(failure["part"], "Market Positioning and Growth Outlook")

    def test_insight_check_requires_one_insight_in_each_research_section(self):
        outputs = {
            "Research Analyst": (
                "## Overview\nEvidence.\n\n**Insight: One.** <!-- [source: line|file=8-K.txt|line=2] -->\n\n"
                "## Market Positioning and Growth Outlook\nDemand momentum: 3/5 - evidence.\nExpansion capacity: 3/5 - evidence.\nStrategic durability: 3/5 - evidence.\n\n"
                "**Insight: Two.** <!-- [source: line|file=8-K.txt|line=3] -->\n\n"
                "**Insight: Duplicate list item.** <!-- [source: line|file=8-K.txt|line=4] -->\n\n"
                "## Future Developments and Strategic Recommendations\nPlan evidence.\n\n**Insight: Three.** <!-- [source: line|file=8-K.txt|line=5] -->"
            ),
            "Financial Analyst": "## Valuation Insights\nEvidence.\n\n**Insight: Four.** <!-- [source: ratio|operation=divide|inputs=2;1|result=2|definition=test] -->",
            "Investment Advisor": "## Investment Recommendation\nEvidence.\n\n**Insight: Five.** <!-- [source: line|file=8-K.txt|line=6] -->",
        }
        failure = agent_team.insight_failure(outputs, "Revenue grew 10%.")
        self.assertEqual(failure["part"], "Market Positioning and Growth Outlook")

    def test_compiler_normalizes_an_unsupported_insight_list_to_one_cited_monitor(self):
        section = (
            "Management updated its outlook. <!-- [source: line|file=8-K.txt|line=12] -->\n\n"
            "**Insight:** First unsupported list item.\n\n"
            "**Insight:** Second unsupported list item.\n\n"
            "Note: These insights are based on the filing."
        )
        normalized = agent_team.normalize_section_insight("Future Developments and Strategic Recommendations", section)
        self.assertEqual(normalized.count("**Insight:"), 1)
        self.assertIn("next execution test", normalized)
        self.assertIn("file=8-K.txt|line=12", normalized)
        self.assertNotIn("unsupported list item", normalized)

    def test_market_rework_does_not_replace_complete_scorecards_with_an_incomplete_retry(self):
        prior = (
            "## Overview\nOverview.\n\n"
            "## Market Positioning and Growth Outlook\n"
            "Demand momentum: 2/5 - evidence.\nExpansion capacity: 3/5 - evidence.\nStrategic durability: 3/5 - evidence.\n\n"
            "## Future Developments and Strategic Recommendations\nFuture."
        )
        retry = "## Market Positioning and Growth Outlook\nDemand momentum: 2/5 - replacement evidence."
        state = {"role_outputs": {"Research Analyst": prior}, "rework": {"role": "Research Analyst", "part": "Market Positioning and Growth Outlook", "feedback": "test"}}
        with patch.object(agent_team, "call_role", return_value=retry), patch.object(agent_team, "record", side_effect=lambda state, *_args, **_kwargs: {}):
            result = agent_team.rework_node(state)
        market = agent_team.research_section(result["role_outputs"]["Research Analyst"], "Market Positioning and Growth Outlook")
        self.assertIn("Expansion capacity: 3/5", market)

    def test_replace_section_replaces_instead_of_appending_a_failed_section(self):
        prior = "## Valuation Insights\nValuation: N/A\n\n**Insight: Old.** <!-- [source: line|file=8-K.txt|line=5] -->"
        revised = "## Valuation Insights\nValuation evidence is limited.\n\n**Insight: New.** <!-- [source: line|file=8-K.txt|line=6] -->"
        replacement = agent_team.replace_section(prior, "Valuation Insights", revised)
        self.assertNotIn("N/A", replacement)
        self.assertIn("Insight: New", replacement)

    def test_bold_colon_heading_rework_replaces_the_prior_section_without_duplication(self):
        prior = (
            "**Overview:**\nOverview evidence.\n\n"
            "**Market Positioning and Growth Outlook:**\nOld market evidence.\n\n"
            "**Future Developments and Strategic Recommendations:**\nFuture evidence."
        )
        revised = (
            "**Market Positioning and Growth Outlook:**\nReplacement market evidence."
        )
        replacement = agent_team.replace_section(prior, "Market Positioning and Growth Outlook", revised)
        self.assertNotIn("Old market evidence", replacement)
        self.assertEqual(replacement.count("Market Positioning and Growth Outlook"), 1)
        self.assertEqual(
            agent_team.section_text(replacement, "Market Positioning and Growth Outlook"),
            "Replacement market evidence.",
        )
        self.assertIn("Future evidence.", replacement)

    def test_compile_rejects_a_section_that_contains_another_required_heading(self):
        roles = {
            "Research Analyst": (
                "**Overview:**\nOverview evidence.\n\n"
                "**Market Positioning and Growth Outlook:**\nMarket evidence.\n\n"
                "**Future Developments and Strategic Recommendations:**\nClean future evidence."
            ),
            "Financial Analyst": "## Valuation Insights\nFinancial evidence.",
            "Investment Advisor": "## Investment Recommendation\nAdvisor evidence.",
        }
        manager = (
            "## Overview\nOverview evidence.\n\n"
            "## Market Positioning and Growth Outlook\nMarket evidence.\n\n"
            "## Valuation Insights\nFinancial evidence.\n\n"
            "## Future Developments and Strategic Recommendations\nBad future intro.\n\n"
            "## Market Positioning and Growth Outlook\nDuplicated market evidence.\n\n"
            "## Investment Recommendation\nAdvisor evidence."
        )
        compiled, _ = agent_team.guaranteed_report(manager, roles)
        future = agent_team.section_text(compiled, "Future Developments and Strategic Recommendations")
        self.assertEqual(future, "Clean future evidence.")
        self.assertEqual(compiled.count("## Market Positioning and Growth Outlook"), 1)

    def test_canonical_markup_repairs_legacy_file_then_line_citation(self):
        report = "Revenue increased. <!-- [source: 8-K_exhibit_99_1.txt|line=13] -->"
        repaired = agent_team.canonical_source_markup(report)
        self.assertIn("[source: line|file=8-K_exhibit_99_1.txt|line=13]", repaired)

    def test_canonical_markup_does_not_invent_a_source_for_unknown_shorthand(self):
        report = "Revenue increased. <!-- [source: earnings release|line=13] -->"
        self.assertEqual(agent_team.canonical_source_markup(report), report)

    def test_section_text_reads_bold_role_headings_without_copying_all_sections(self):
        text = (
            "**Overview**\nFirst section.\n\n"
            "**Market Positioning and Growth Outlook**\nSecond section.\n\n"
            "**Future Developments and Strategic Recommendations**\nThird section."
        )
        self.assertEqual(agent_team.section_text(text, "Overview"), "First section.")
        self.assertEqual(agent_team.section_text(text, "Market Positioning and Growth Outlook"), "Second section.")

    def test_research_section_repair_separates_scorecards_from_overview(self):
        raw = (
            "**Overview**\nRevenue momentum is strong.\n\n"
            "**Demand momentum: 4/5**\nDemand evidence.\n\n"
            "**Expansion capacity: 3/5**\nCapacity evidence.\n\n"
            "**Strategic durability: 4/5**\nDurability evidence.\n\n"
            "**Future Developments and Strategic Recommendations**\nFuture evidence."
        )
        overview = agent_team.research_section(raw, "Overview")
        market = agent_team.research_section(raw, "Market Positioning and Growth Outlook")
        future = agent_team.research_section(raw, "Future Developments and Strategic Recommendations")
        self.assertIn("Revenue momentum is strong.", overview)
        self.assertNotIn("Demand momentum", overview)
        self.assertIn("Demand momentum: 4/5", market)
        self.assertIn("Strategic durability: 4/5", market)
        self.assertIn("Future evidence.", future)

    def test_deterministic_financial_section_uses_exact_xbrl_and_ratio_records(self):
        facts = {"concepts": {
            "total_revenue": {"label": "Revenue", "tag": "rev", "current": {"val": 1200, "start": "2025-01-01", "end": "2025-12-31"}, "prior": {"val": 1000, "start": "2024-01-01", "end": "2024-12-31"}},
            "operating_income": {"label": "Operating income", "tag": "op", "current": {"val": 240, "start": "2025-01-01", "end": "2025-12-31"}},
            "cash_from_operations": {"label": "Cash from operations", "tag": "cfo", "current": {"val": 300, "start": "2025-01-01", "end": "2025-12-31"}},
            "capex": {"label": "Capital spending", "tag": "capex", "current": {"val": 75, "start": "2025-01-01", "end": "2025-12-31"}},
        }}
        ratios = [{"name": "Revenue growth", "value": 0.2, "inputs": [{"value": 1200}, {"value": 1000}]},
                  {"name": "Operating margin", "value": 0.2, "inputs": [{"value": 1200}, {"value": 1000}, {"value": 240}]}]
        section = agent_team.deterministic_financial_section(facts, ratios)
        self.assertIn("[source: xbrl|tag=rev|period=2025-01-01:2025-12-31|value=1200]", section)
        self.assertIn("[source: ratio|operation=percent_change|inputs=1200;1000|result=0.2", section)

    def test_deterministic_financial_section_adds_cash_conversion_and_free_cash_flow_proxy(self):
        facts = {"concepts": {
            "net_income": {"label": "Net income", "tag": "net", "current": {"val": 100, "start": "2025-01-01", "end": "2025-12-31"}},
            "cash_from_operations": {"label": "Cash from operations", "tag": "cfo", "current": {"val": 150, "start": "2025-01-01", "end": "2025-12-31"}},
            "capex": {"label": "Capital spending", "tag": "capex", "current": {"val": 25, "start": "2025-01-01", "end": "2025-12-31"}},
        }}
        section = agent_team.deterministic_financial_section(facts, [])
        self.assertIn("Free cash flow proxy: 125", section)
        self.assertIn("Cash conversion: 150.00%", section)
        self.assertIn("Cash conversion was 150.00%", section)

    def test_deterministic_financial_section_handles_unavailable_facts(self):
        facts = {"concepts": {
            "cash_from_operations": {"label": "Cash from operations", "tag": "cfo", "current": None},
            "capex": {"label": "Capital spending", "tag": "capex", "current": None},
        }}
        section = agent_team.deterministic_financial_section(facts, [])
        self.assertIn("Cash generation and capital spending", section)

    def test_attach_deterministic_sources_cites_an_exact_saved_filing_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "8-K_exhibit_99_1.txt").write_text("Revenue was $114.5 billion, up 12 percent.\n")
            text = "Revenue was $114.5 billion."
            repaired = agent_team.attach_deterministic_sources(text, run, {"concepts": {}})
            self.assertIn("[source: line|file=8-K_exhibit_99_1.txt|line=1]", repaired)

    def test_attach_deterministic_sources_prefers_the_saved_earnings_exhibit(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            value = "Revenue was $114.5 billion."
            (run / "8-K_exhibit_99_1.txt").write_text(value + "\n")
            (run / "8-K.txt").write_text(value + "\n")
            repaired = agent_team.attach_deterministic_sources(value, run, {"concepts": {}})
            self.assertIn("file=8-K_exhibit_99_1.txt|line=1", repaired)

    def test_attach_deterministic_sources_adds_a_correct_source_when_model_source_is_wrong(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "8-K_exhibit_99_1.txt").write_text("Revenue was $114.5 billion.\n")
            report = "Revenue was $114.5 billion. <!-- [source: xbrl|tag=wrong|period=2025-12-31|value=1] -->"
            repaired = agent_team.attach_deterministic_sources(report, run, {"concepts": {}})
            self.assertIn("file=8-K_exhibit_99_1.txt|line=1", repaired)

    def test_attach_deterministic_sources_uses_the_line_that_supports_the_complete_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "8-K_exhibit_99_1.txt").write_text(
                "Revenue was $114.5 billion, up 12 percent.\n"
                "Management also called $114.5 billion a record.\n"
            )
            repaired = agent_team.attach_deterministic_sources(
                "Revenue was $114.5 billion, up 12 percent.", run, {"concepts": {}}
            )
            self.assertIn("file=8-K_exhibit_99_1.txt|line=1", repaired)

    def test_lulu_quarterly_revenue_rejects_unrelated_annual_xbrl_facts(self):
        run = Path(__file__).resolve().parents[1] / 'runs/LULU_2026-12-09_10-18-35_EST'
        facts = agent_team.json.loads((run/'facts.json').read_text())
        claim = 'In the third quarter of fiscal 2026, net revenue decreased 9% to $2.3 billion.'
        for number, key in [('9%', 'stock_compensation'), ('$2.3', 'cash_from_operations')]:
            entry = facts['concepts'][key]; item = entry['prior']
            record = agent_team.xbrl_record(entry, item)
            fields = agent_team.source_fields(agent_team.SOURCE.findall(record)[0])
            self.assertEqual(agent_team.machine_mark(claim, number, fields, run, facts)[0], 'unsupported')
            self.assertEqual(agent_team.line_source_for_display_number(number, claim, run, facts),
                             '[source: line|file=8-K_exhibit_99_1.txt|line=13]')
            self.assertEqual(agent_team.machine_mark(claim, number,
                {'kind':'line','file':'8-K_exhibit_99_1.txt','line':'13'}, run, facts)[0], 'correct')

    def test_financial_line_requires_metric_direction_unit_and_quarter(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp); release = run/'8-K_exhibit_99_1.txt'
            release.write_text('For the third quarter of 2026:\nComparable sales decreased 9%.\nNet revenue increased 9% to $2.3 million.\n')
            fields = {'kind':'line','file':release.name,'line':'2'}
            claim = 'In the third quarter of 2026, revenue decreased 9% to $2.3 billion.'
            self.assertEqual(agent_team.machine_mark(claim, '9%', fields, run, {'concepts':{}})[0], 'unsupported')
            self.assertIsNone(agent_team.line_source_for_display_number('9%', claim, run, {'concepts':{}}))
            self.assertIsNone(agent_team.line_source_for_display_number('$2.3', claim, run, {'concepts':{}}))
            release.write_text('For the second quarter of 2026:\nNet revenue decreased 9% to $2.3 billion.\n')
            self.assertIsNone(agent_team.line_source_for_display_number('9%', claim, run, {'concepts':{}}))
            release.write_text('For the third quarter of 2026:\nNet revenue decreased 9% to $2.3 billion.\n')
            for number in ('9%', '$2.3'):
                self.assertEqual(agent_team.line_source_for_display_number(number, claim, run, {'concepts':{}}),
                                 '[source: line|file=8-K_exhibit_99_1.txt|line=2]')

    def test_matching_ratio_must_measure_the_claimed_metric(self):
        source = {'kind':'ratio','operation':'divide','inputs':'9;100','result':'0.09',
                  'definition':'net income / total assets'}
        self.assertEqual(agent_team.machine_mark('Revenue grew 9%.', '9%', source, Path('.'), {'concepts':{}})[0], 'unsupported')
        source.update(operation='percent_change', inputs='109;100', definition='(revenue - prior revenue) / prior revenue')
        self.assertEqual(agent_team.machine_mark('Revenue grew 9%.', '9%', source, Path('.'), {'concepts':{}})[0], 'correct')
        self.assertNotEqual(agent_team.machine_mark('Revenue fell 9%.', '9%', source, Path('.'), {'concepts':{}})[0], 'correct')
        source.update(inputs='91;100', result='-0.09')
        self.assertEqual(agent_team.machine_mark('Revenue fell 9%.', '9%', source, Path('.'), {'concepts':{}})[0], 'correct')
        self.assertEqual(agent_team.machine_mark('Revenue fell 9% in the third quarter of 2026.', '9%', source, Path('.'), {'concepts':{}})[0], 'unsupported')
        source.update(operation='divide', inputs='9;100', result='0.09', definition='net income / total assets')
        self.assertEqual(agent_team.machine_mark('Return on invested capital was 9%.', '9%', source, Path('.'), {'concepts':{}})[0], 'unsupported')

    def test_direction_after_the_number_must_also_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp); (run/'8-K_exhibit_99_1.txt').write_text('Revenue increased 9%.\n')
            fields = {'kind':'line','file':'8-K_exhibit_99_1.txt','line':'1'}
            self.assertEqual(agent_team.machine_mark('A 9% decline in revenue.', '9%', fields, run, {'concepts':{}})[0], 'unsupported')
            self.assertEqual(agent_team.machine_mark('Revenue was 9%.', '9%', fields, run, {'concepts':{}})[0], 'unsupported')

    def test_value_before_metric_and_period_mismatch_do_not_bypass_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp); path = run/'8-K_exhibit_99_1.txt'
            path.write_text('For the third quarter of 2026:\nOperating cash flow was $2.3 billion.\n')
            claim = 'In the third quarter of 2026, $2.3 billion in revenue was reported.'
            self.assertIsNone(agent_team.line_source_for_display_number('$2.3', claim, run, {'concepts':{}}))
            path.write_text('For the third quarter of 2025:\nNet revenue was $2.3 billion.\n')
            self.assertIsNone(agent_team.line_source_for_display_number('$2.3', claim, run, {'concepts':{}}))
            path.write_text('For the third quarter of 2026:\nOperating cash flow was $2.3 billion.\n')
            claim = 'Operating cash flow rose to $1 billion and $2.3 billion in revenue was reported in the third quarter of 2026.'
            self.assertIsNone(agent_team.line_source_for_display_number('$2.3', claim, run, {'concepts':{}}))

    def test_adjusted_and_reported_revenue_are_not_interchangeable(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp); (run/'8-K_exhibit_99_1.txt').write_text('Adjusted revenue increased 9%.\n')
            self.assertIsNone(agent_team.line_source_for_display_number('9%', 'Revenue increased 9%.', run, {'concepts':{}}))
            (run/'8-K_exhibit_99_1.txt').write_text('Management expects revenue to increase 9%.\n')
            self.assertIsNone(agent_team.line_source_for_display_number('9%', 'Revenue increased 9%.', run, {'concepts':{}}))

    def test_xbrl_revenue_fact_requires_compatible_period(self):
        item = {'val': 2_300_000_000, 'start':'2025-01-01', 'end':'2025-12-31', 'fy':2025, 'fp':'FY'}
        entry = {'label':'Revenue', 'tag':'us-gaap:Revenues', 'current':item}
        facts = {'concepts':{'total_revenue':entry}}
        fields = agent_team.source_fields(agent_team.SOURCE.findall(agent_team.xbrl_record(entry,item))[0])
        self.assertEqual(agent_team.machine_mark('Annual revenue was $2.3 billion.', '$2.3', fields, Path('.'), facts)[0], 'correct')
        self.assertEqual(agent_team.machine_mark('Annual revenue was $2.3 billion.', '$2.3', {**fields, 'period':'2025-12-31'}, Path('.'), facts)[0], 'correct')
        self.assertEqual(agent_team.machine_mark('Third quarter fiscal 2025 revenue was $2.3 billion.', '$2.3', fields, Path('.'), facts)[0], 'unsupported')
        self.assertEqual(agent_team.machine_mark('Q3 FY2025 revenue was $2.3 billion.', '$2.3', fields, Path('.'), facts)[0], 'unsupported')
        previous = {'val': 2_300_000_000, 'start':'2024-01-01', 'end':'2024-12-31', 'fy':2025, 'fp':'FY'}
        entry['prior'] = previous
        prior_fields = agent_team.source_fields(agent_team.SOURCE.findall(agent_team.xbrl_record(entry,previous))[0])
        self.assertEqual(agent_team.machine_mark('Fiscal 2025 revenue was $2.3 billion.', '$2.3', prior_fields, Path('.'), facts)[0], 'unsupported')
        self.assertEqual(agent_team.machine_mark('Fiscal 2024 revenue was $2.3 billion.', '$2.3', prior_fields, Path('.'), facts)[0], 'correct')

    def test_source_gate_removes_an_unsupported_numeric_insight_but_keeps_its_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "8-K_exhibit_99_1.txt").write_text("The installed base reached a new high.\n")
            report = "**Insight: The installed base grew 25%.** <!-- [source: line|file=8-K_exhibit_99_1.txt|line=1] -->"
            gated = agent_team.source_gate(report, run, {"concepts": {}})
            self.assertNotIn("25%", gated)
            self.assertIn("file=8-K_exhibit_99_1.txt|line=1", gated)

    def test_source_gate_keeps_market_score_when_it_removes_unsupported_detail(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "8-K_exhibit_99_1.txt").write_text("Comparable sales declined.\n")
            report = "- **Demand momentum:** 2/5 - Comparable sales declined 9%. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=1] -->"
            gated = agent_team.source_gate(report, run, {"concepts": {}})
            self.assertIn("Demand momentum:** 2/5", gated)
            self.assertIn("Comparable sales declined", gated)
            self.assertNotIn("9%", gated)
            self.assertNotIn("saved evidence does not establish", gated)

    def test_source_gate_retains_label_when_score_is_bold(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '8-K_exhibit_99_1.txt').write_text('Expansion plans include new locations.\n')
            report = 'Expansion capacity: **5/5 —** Expansion plans include 20 new locations. <!-- [source: line|file=8-K_exhibit_99_1.txt|line=1] -->'
            result = agent_team.source_gate(report, run, {'concepts': {}})
            self.assertIn('Expansion capacity: **5/5 —**', result)
            self.assertNotIn('20', result)
            self.assertNotIn("The saved evidence does not establish the model's numeric detail", result)

    def test_source_gate_keeps_supported_qualitative_sentence_in_mixed_paragraph(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "8-K_exhibit_99_1.txt").write_text("The company sells technical apparel.\n")
            report = ("The company sells technical apparel. Revenue increased 25%. "
                      "<!-- [source: line|file=8-K_exhibit_99_1.txt|line=1] -->")
            gated = agent_team.source_gate(report, run, {"concepts": {}})
            self.assertIn("The company sells technical apparel.", gated)
            self.assertNotIn("Revenue increased 25%", gated)
            self.assertNotIn("saved evidence does not establish", gated)

    def test_investment_repair_uses_sec_cash_flow_when_advisor_support_is_gated(self):
        facts = {"concepts": {
            "cash_from_operations": {"tag": "us-gaap:NetCashProvidedByUsedInOperatingActivities", "current": {"start": "2025-01-01", "end": "2025-12-31", "val": 120, "accn": "x"}},
            "capex": {"tag": "us-gaap:PaymentsToAcquirePropertyPlantAndEquipment", "current": {"start": "2025-01-01", "end": "2025-12-31", "val": 40, "accn": "x"}},
            "net_income": {"tag": "us-gaap:NetIncomeLoss", "current": {"start": "2025-01-01", "end": "2025-12-31", "val": 100, "accn": "x"}},
        }}
        report = "**Main support:** The saved evidence does not establish the model's numeric detail in this draft.\n\n**Monitor:** The saved evidence does not establish the model's numeric detail in this draft."
        repaired = agent_team.repair_investment_context(report, facts)
        self.assertIn("free-cash-flow proxy of 80", repaired)
        self.assertIn("cash conversion was 120.00%", repaired)
        self.assertIn("source: ratio", repaired)

    def test_qualitative_market_score_is_not_treated_as_a_filing_fact(self):
        line = "Demand momentum: 4/5 — revenue increased $114.5 billion."
        self.assertEqual(agent_team.report_claim_numbers(line), ["$114.5"])

    def test_fiscal_year_label_is_not_treated_as_a_numeric_claim(self):
        self.assertEqual(agent_team.report_claim_numbers("Revenue increased in fiscal year 2026."), [])

    def test_wrong_number_in_an_insight_refuses_client_output(self):
        report = "## Overview\n\n**Insight: Revenue was $101.** <!-- [source: line|file=8-K.txt|line=1] -->"
        marks = [{"line": "3", "number": "$101", "mark": "wrong"}]
        failures = agent_team.insight_verification_failures(report, marks)
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["number"], "$101")

    def test_wrong_number_outside_an_insight_does_not_trigger_the_insight_refusal(self):
        report = "## Overview\nRevenue was $101. <!-- [source: line|file=8-K.txt|line=1] -->"
        marks = [{"line": "2", "number": "$101", "mark": "wrong"}]
        self.assertEqual(agent_team.insight_verification_failures(report, marks), [])

    def test_seeded_four_percentage_point_growth_error_is_marked_and_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary)
            (run / "8-K_exhibit_99_1.txt").write_text("Revenue grew 10% year over year.\n")
            seeded = "**Insight: Revenue grew 14% year over year.** <!-- [source: line|file=8-K_exhibit_99_1.txt|line=1] -->"
            marks = agent_team.verification_rows(seeded, run, {"concepts": {}})
            self.assertEqual(marks[0]["mark"], "wrong")
            self.assertEqual(len(agent_team.insight_verification_failures(seeded, marks)), 1)

    def test_clean_growth_claim_passes_the_same_verifier_check(self):
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary)
            (run / "8-K_exhibit_99_1.txt").write_text("Revenue grew 10% year over year.\n")
            clean = "**Insight: Revenue grew 10% year over year.** <!-- [source: line|file=8-K_exhibit_99_1.txt|line=1] -->"
            marks = agent_team.verification_rows(clean, run, {"concepts": {}})
            self.assertEqual(marks[0]["mark"], "correct")
            self.assertEqual(agent_team.insight_verification_failures(clean, marks), [])

    def test_supported_price_to_earnings_multiple_is_not_a_false_error(self):
        line = "P/E: 48.42x. <!-- [source: ratio|operation=divide|inputs=1005.16;20.76|result=48.41811175337187|definition=price / diluted EPS] -->"
        source = agent_team.source_fields(agent_team.SOURCE.findall(line)[0])
        mark, _ = agent_team.machine_mark(line, "48.42", source, Path("."), {"concepts": {}})
        self.assertEqual(mark, "correct")

    def test_structure_failure_requires_all_three_market_scores(self):
        outputs = {
            "Research Analyst": "## Overview\nEvidence.\n\n**Insight: Monitor.** <!-- [source: line|file=8-K.txt|line=1] -->\n\n## Market Positioning and Growth Outlook\nDemand momentum: 4/5 — evidence.\n\n**Insight: Monitor.** <!-- [source: line|file=8-K.txt|line=2] -->\n\n## Future Developments and Strategic Recommendations\nFiling monitor.\n\n**Insight: Monitor.** <!-- [source: line|file=8-K.txt|line=3] -->",
            "Financial Analyst": "## Valuation Insights\nEvidence.\n\n**Insight: Monitor.** <!-- [source: line|file=8-K.txt|line=4] -->",
            "Investment Advisor": "## Investment Recommendation\nMain support: evidence.\n\n**Insight: Monitor.** <!-- [source: line|file=8-K.txt|line=5] -->",
        }
        failure = agent_team.structure_failure(outputs)
        self.assertEqual(failure["role"], "Research Analyst")
        self.assertIn("Expansion capacity", failure["feedback"])

    def test_advisor_label_normalizer_preserves_the_advisor_content(self):
        raw = "Main support: evidence\nMain risk: risk\nMonitor: trigger\nValuation limit: limit"
        normalized = agent_team.normalize_advisor_labels(raw)
        self.assertIn("**Main support:** evidence", normalized)
        self.assertIn("**Valuation limit:** limit", normalized)

    def test_research_evidence_ids_are_resolved_and_unknown_ids_are_rejected(self):
        catalog = [{'id': 'E001', 'text': 'The company sells equipment to customers.', 'source': 'line|file=10-K.txt|line=1'}]
        raw = ('## Overview\n\n**Evidence:** [E001] **Interpretation:** If demand increases, earnings could improve.\n\n'
               '**Evidence:** [E999] **Interpretation:** If demand grows, earnings could improve.\n\n'
               '## Market Positioning and Growth Outlook\n\n'
               '**Demand momentum:** **Evidence:** [E001] **Interpretation:** If orders rise, sales could grow.\n')
        result = agent_team.resolve_evidence_research(raw, catalog)
        self.assertIn('The company sells equipment to customers.', result)
        self.assertIn('[source: line|file=10-K.txt|line=1]', result)
        self.assertIn('**Interpretation:**', result)
        self.assertNotIn('invented item', result)
        self.assertNotIn('[E999]', result)

    def test_research_citation_gate_keeps_supported_paragraphs(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-K.txt').write_text('The company sells equipment to customers.\n')
            source = '<!-- [source: line|file=10-K.txt|line=1] -->'
            body = ('## Overview\n\nSupported evidence. ' + source + '\n\nUnsupported paragraph.\n\n'
                    '## Market Positioning and Growth Outlook\n\n**Demand momentum:** Supported evidence. ' + source)
            result = agent_team.retain_cited_research(body, run, {})
            self.assertIn('Supported evidence.', result)
            self.assertNotIn('Unsupported paragraph.', result)

    def test_semantic_rejection_removes_only_exact_rejected_research_sentence(self):
        report = ('## Overview\n\n**Interpretation:** The product dominates its market. '
                  'Customers face other options. <!-- [source: line|file=10-K.txt|line=1] -->\n\n'
                  '## Market Positioning and Growth Outlook\n\nEvidence.\n\n'
                  '## Valuation Insights\n\nThe product dominates its market.\n')
        reviewed, removed = agent_team.apply_semantic_rejections(report, 'REJECT: The product dominates its market.')
        self.assertEqual(removed, ['The product dominates its market.'])
        self.assertNotIn('The product dominates its market.', agent_team.section_text(reviewed, 'Overview'))
        self.assertIn('Customers face other options.', agent_team.section_text(reviewed, 'Overview'))
        self.assertIn('The product dominates its market.', agent_team.section_text(reviewed, 'Valuation Insights'))

    def test_overview_recovers_product_list_from_split_filing_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-K.txt').write_text('Item 1. Business\nProducts\nWidget\n®\nis a line of devices. The Widget line includes Widget Pro and Widget Air.\nItem 1A. Risk Factors\n')
            citation = '<!-- [source: line|file=10-K.txt|line=5] -->'
            report = ('## Overview\n\n**Reported evidence:** A supported statement. ' + citation + '\n\n'
                      '## Market Positioning and Growth Outlook\n\n**Demand momentum:** Evidence. ' + citation)
            result = agent_team.retain_cited_research(report, run, {})
            self.assertIn('The Widget line includes Widget Pro and Widget Air.', result)
            self.assertIn('file=10-K.txt|line=5', result)

    def test_research_retains_valid_facts_when_interpretation_fails(self):
        catalog = [{'id': 'E001', 'text': 'The company sells equipment to customers.', 'source': 'line|file=10-K.txt|line=1'}]
        raw = ('## Overview\n\n**Evidence:** [E001] **Interpretation:** Revenue will grow 999 percent.\n\n'
               '## Market Positioning and Growth Outlook\n\n'
               '**Demand momentum:** **Evidence:** [E001] **Interpretation:** Revenue will grow 999 percent.\n')
        result = agent_team.resolve_evidence_research(raw, catalog)
        self.assertIn('The company sells equipment to customers.', result)
        self.assertNotIn('999', result)
        self.assertIn('**Demand momentum:**', result)

    def test_missing_demand_interpretation_keeps_reported_volume_driver(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '8-K_exhibit_99_1.txt').write_text(
                'Sales increased 17% to $20 billion from $17 billion last year. The increase was primarily due to higher sales volume.\n')
            citation = '<!-- [source: line|file=8-K_exhibit_99_1.txt|line=1] -->'
            report = ('## Overview\n\nA company sells goods. ' + citation + '\n\n'
                      '## Market Positioning and Growth Outlook\n\n'
                      '**Demand momentum:** Sales increased 17% to $20 billion from $17 billion last year. ' + citation + '\n\n'
                      '**Expansion capacity:** Funding context. ' + citation + '\n\n'
                      '**Strategic durability:** Competition context. ' + citation)
            result = agent_team.retain_cited_research(report, run, {})
            self.assertIn('The increase was primarily due to higher sales volume.', result)
            self.assertIn('Higher volume can spread fixed operating costs', result)
            self.assertIn('file=8-K_exhibit_99_1.txt|line=1', result)

    def test_research_subheadings_preserve_three_independent_assessments(self):
        catalog = [{'id': 'E001', 'text': 'The company sells equipment to customers.',
                    'source': 'line|file=10-K.txt|line=1'}]
        raw = ('## Overview\n\n**Evidence:** [E001] **Interpretation:** Sales depend on customer demand.\n\n'
               '## Market Positioning and Growth Outlook\n\n'
               '### Demand momentum\n**Evidence:** [E001] **Interpretation:** Orders affect revenue.\n\n'
               '### Expansion capacity\n**Evidence:** [E001] **Interpretation:** Distribution can limit growth.\n\n'
               '### Strategic durability\n**Evidence:** [E001] **Interpretation:** Competition affects margins.')
        output = agent_team.resolve_evidence_research(agent_team.sanitize_role_output(raw), catalog)
        market = agent_team.research_section(output, 'Market Positioning and Growth Outlook')
        for label in ('Demand momentum', 'Expansion capacity', 'Strategic durability'):
            self.assertEqual(market.count('**' + label + ':**'), 1)
        self.assertIn('Distribution can limit growth.', market)
        self.assertIn('Competition affects margins.', market)

    def test_research_packet_excludes_interim_filed_after_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-K.txt').write_text('Item 1. Business\nThe company sells equipment.\nItem 1A. Risk Factors\nRisk.\nItem 1B.\nItem 7. Management discussion.\nAnnual results.\nItem 7A.\n')
            (run / '10-Q.txt').write_text('Item 2. Management discussion.\nConfidential future operating trend.\nItem 3.\n')
            filings = {'8-K': {'filed': '2026-01-01'}, '10-Q': {'filed': '2026-01-02'}}
            self.assertEqual(agent_team.research_packet(run, filings, {})['context']['interim_mda'], '')
            filings['10-Q']['filed'] = '2025-12-31'
            self.assertIn('Confidential future operating trend', agent_team.research_packet(run, filings, {})['context']['interim_mda'])

    def test_comparable_sales_table_checks_row_column_and_basis(self):
        run = Path(__file__).resolve().parents[1] / 'runs/COST_2026-12-10_11-19-49_EST'
        if not run.exists():
            self.skipTest('Saved filing unavailable')
        facts = agent_team.json.loads((run / 'facts.json').read_text())
        context = agent_team.comparable_sales_context(run)
        self.assertIn('fourth-quarter comparable-sales growth of 9.4%', context)
        self.assertFalse([x for x in agent_team.verification_rows(context, run, facts) if x['mark'] != 'correct'])
        source = {'kind': 'line', 'file': '8-K_exhibit_99_1.txt', 'line': '34'}
        for text in ('The fiscal-year comparable-sales growth was 9.4% for Total Company.',
                     'The fourth-quarter adjusted comparable-sales growth was 9.4% for Total Company.',
                     'The fourth-quarter comparable-sales growth was 9.4% for Canada.'):
            self.assertNotEqual(agent_team.machine_mark(text, '9.4%', source, run, facts)[0], 'correct')

    def test_research_packet_selects_mda_not_market_risk_heading(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-K.txt').write_text('Item 1.\nBusiness\nProducts and services.\nItem 1A.\nRisk Factors\nSupplier risks.\nItem 1B.\nOther.\nItem 7.\nManagement discussion of operations.\nItem 7A.\nMarket risk.\n')
            context = agent_team.research_packet(run, {}, {})['context']
            self.assertIn('Management discussion of operations', context['mda_or_interim_filing'])
            self.assertNotIn('Market risk.', context['mda_or_interim_filing'])
            self.assertIn('Products and services', context['business_or_interim_filing'])
            self.assertIn('Supplier risks', context['risk_factors'])

    def test_research_sections_can_be_qualitative_and_cited(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / '10-K.txt').write_text('A company sells goods.\n')
            cite = '<!-- [source: line|file=10-K.txt|line=1] -->'
            overview = 'A company sells goods. ' + cite
            market = '\n\n'.join('**' + label + ':** A company sells goods. ' + cite for label in ('Demand momentum', 'Expansion capacity', 'Strategic durability'))
            body = '## Overview\n\n' + overview + '\n\n## Market Positioning and Growth Outlook\n\n' + market
            self.assertIn('**Strategic durability:** A company sells goods.', agent_team.retain_cited_research(body, run, {}))
            outputs = {'Research Analyst': body, 'Investment Advisor': '## Investment Recommendation\n**Main support:** x\n**Main risk:** x\n**Monitor:** x\n**Valuation limit:** x'}
            self.assertIsNone(agent_team.structure_failure(outputs))

    def test_roles_state_numeric_decision_triggers_without_making_them_filing_facts(self):
        research = (Path(__file__).parents[1] / "roles" / "research_analyst.md").read_text()
        financial = (Path(__file__).parents[1] / "roles" / "financial_analyst.md").read_text()
        advisor = (Path(__file__).parents[1] / "roles" / "investment_advisor.md").read_text()
        self.assertIn("score is optional", research)
        self.assertIn("at least net income", financial)
        self.assertRegex(advisor, r"falls by at\s+least 2 percentage points")

    def test_auto_peer_discovery_uses_public_competitors_named_in_the_saved_filing(self):
        filing = "Our business competes with Sample Rival and Example Systems in the relevant market."
        tickers = [
            {"ticker": "SELF", "title": "Test Issuer Inc."},
            {"ticker": "RIVL", "title": "Sample Rival, Inc."},
            {"ticker": "EXSY", "title": "Example Systems Corporation"},
        ]
        selected = agent_team.discover_peer_tickers(filing, tickers, "SELF")
        self.assertEqual([item["ticker"] for item in selected], ["RIVL", "EXSY"])
        self.assertTrue(all("saved 10-K" in item["basis"] for item in selected))

    def test_auto_peer_discovery_does_not_treat_generic_industry_words_as_company_names(self):
        filing = "We compete with global cloud providers and financial-services companies."
        tickers = [
            {"ticker": "SELF", "title": "Test Issuer Inc."},
            {"ticker": "GLOB", "title": "Global Holdings Inc."},
            {"ticker": "FINC", "title": "Financial Services Corporation"},
        ]
        self.assertEqual(agent_team.discover_peer_tickers(filing, tickers, "SELF"), [])

    def test_auto_peer_discovery_rejects_short_or_generic_title_fragments(self):
        filing = "Competitors can provide products at little or no profit, even at a loss."
        tickers = [
            {"ticker": "SELF", "title": "Test Issuer Inc."},
            {"ticker": "T", "title": "AT&T Inc."},
            {"ticker": "BIZ", "title": "Business Holdings Inc."},
        ]
        self.assertEqual(agent_team.discover_peer_tickers(filing, tickers, "SELF"), [])

    def test_unmappable_automatic_peer_is_excluded_without_stopping_the_target_run(self):
        class Client:
            pass

        with patch.object(agent_team.sec, "resolve_ticker", return_value=("0000000001", "Peer")), \
             patch.object(agent_team.sec, "collect_peer_facts", side_effect=ValueError("no safe revenue mapping")):
            peer, exclusion = agent_team.collect_peer(Client(), {"ticker": "PEER", "basis": "saved filing"})
        self.assertIsNone(peer)
        self.assertEqual(exclusion["ticker"], "PEER")
        self.assertIn("no safe revenue mapping", exclusion["reason"])

    def test_peer_without_a_usable_10_k_is_excluded_without_stopping_the_target_run(self):
        class Client:
            pass

        with patch.object(agent_team.sec, "resolve_ticker", return_value=("0000000001", "Peer")), \
             patch.object(agent_team.sec, "collect_peer_facts", side_effect=StopIteration):
            peer, exclusion = agent_team.collect_peer(Client(), {"ticker": "PEER", "basis": "saved filing"})
        self.assertIsNone(peer)
        self.assertEqual(exclusion["ticker"], "PEER")


if __name__ == "__main__":
    unittest.main()
