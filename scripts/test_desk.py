import importlib.util
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


SPEC = importlib.util.spec_from_file_location("desk", Path(__file__).parents[1] / "desk.py")
desk = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(desk)


class DeskTests(unittest.TestCase):
    def test_report_consolidates_repeated_sections_and_uncited_multiple(self):
        team = ('Filings read: 10-K\n## Overview\nFirst sourced fact.\n\n'
                '## Market Positioning and Growth Outlook\nMarket fact.\n\n'
                '## Overview\nSecond sourced fact.\n\n'
                '## Investment Recommendation\n**Valuation limit:** P/E is around 48x.\n')
        clean = desk.client_team_report(team)
        main, appendix = desk.organized_team_sections(clean)
        self.assertEqual(main.count('## Overview'), 1)
        self.assertIn('First sourced fact.', main)
        self.assertIn('Second sourced fact.', main)
        self.assertNotIn('48x', main + appendix)
        self.assertIn('Filings read: 10-K', appendix)

    def test_discount_fallback_requires_same_release_and_eligible_observations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = root/'EXM_2'; old = root/'EXM_1'
            run.mkdir(); old.mkdir()
            selection = {'8-K': {'accession':'accession-a','accepted':'2026-10-28 16:04:44'}}
            for path in (run, old):
                (path/'02_step_2_output.json').write_text(json.dumps(selection))
            (run/'run_manifest.json').write_text(json.dumps({'ticker':'EXM'}))
            (run/'market_data.json').write_text(json.dumps({'valuation_price':{'date':'2026-10-28'}}))
            (old/'discount_inputs.json').write_text(json.dumps({'status':'available','marker':'saved'}))
            with patch('subprocess.run', side_effect=TimeoutError('unavailable')), patch('scripts.cost_of_equity.estimate', return_value={'cost_of_equity':.1}):
                desk.save_discount_inputs(run, selection['8-K']['accepted'])
                self.assertEqual(json.loads((run/'discount_inputs.json').read_text())['marker'], 'saved')
                selection['8-K']['accession'] = 'different'
                (old/'02_step_2_output.json').write_text(json.dumps(selection))
                desk.save_discount_inputs(run, '2026-10-28 16:04:44')
                self.assertEqual(json.loads((run/'discount_inputs.json').read_text())['status'], 'unavailable')

    def test_unavailable_discount_inputs_do_not_stop_the_desk(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / 'market_data.json').write_text(json.dumps({'valuation_price': {'date': '2026-10-28'}}))
            with patch('subprocess.run', side_effect=TimeoutError('internal provider text')):
                desk.save_discount_inputs(run, '2026-10-28 16:04:44')
            evidence = json.loads((run / 'discount_inputs.json').read_text())
            self.assertEqual(evidence['status'], 'unavailable')
            self.assertNotIn('internal provider text', json.dumps(evidence))

    def test_discount_inputs_reject_wrong_archived_vintage(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / 'market_data.json').write_text(json.dumps({'valuation_price': {'date': '2026-10-28'}}))
            (run / 'discount_benchmark.json').write_text(json.dumps({'source': 'LSEG Data Library', 'rows': [{'date': '2026-10-28', 'close': 100}]}))
            response = SimpleNamespace(text='observation_date,DGS10_20261210\n2026-10-26,5.0\n', raise_for_status=lambda: None)
            with patch('subprocess.run', return_value=SimpleNamespace(returncode=0)), patch('requests.get', return_value=response):
                desk.save_discount_inputs(run, '2026-10-28 16:04:44')
            self.assertEqual(json.loads((run / 'discount_inputs.json').read_text())['status'], 'unavailable')
    def test_unavailable_valuation_does_not_leave_price_pending_after_price_is_saved(self):
        report = ('## Valuation Insights\nValuation assessment: not assessed pending the worksheet price.\n'
                  '## Investment Recommendation\n**Valuation limit:** The valuation assessment is pending the worksheet\'s filing-time price.\n')
        worksheet = ('## Price, value, and liquidity\n- not computed: insufficient valuation evidence.\n'
                     '- Price: 100.00 on 2026-01-01; source: saved market data.\n')
        result = desk.add_worksheet_valuation(report, worksheet)
        self.assertNotIn('pending', result)
        self.assertIn('limits on the value estimate', result)
        self.assertIn('not computed: insufficient valuation evidence', result)
    def test_client_brief_keeps_recent_cash_flow_with_the_valuation_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            worksheet = ('## Price, value, and liquidity\n- not computed: valuation evidence is incomplete.\n'
                         '- Latest trailing cash flow, year ended 2026-09-30: operating cash flow $10.00 billion; purchases of property and equipment $12.00 billion.\n'
                         '## Recommendation\n- **Recommendation: Hold.** Valuation evidence is incomplete.\n')
            brief = desk.write_client_brief(run, 'TEST', worksheet, '').read_text()
            self.assertIn('Latest trailing cash flow', brief)
            self.assertIn('valuation evidence is incomplete', brief)
    def test_peer_exclusion_details_follow_the_appendix_heading(self):
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)
            (run/'verified_report.md').write_text('Team context\n')
            (run/'worksheet_2026-01-01.md').write_text('- **Recommendation: Hold.** Missing evidence.\n')
            (run/'peer_relative_valuation.md').write_text('## Peer-relative valuation\n\nPeer discussion.\n\n## Peer suitability audit\n\n- Candidate excluded.\n')
            report=desk.final_report(run,'TEST',{}).read_text()
            self.assertLess(report.index('Peer discussion.'),report.index('## Appendix — verification and methodology'))
            self.assertGreater(report.index('Candidate excluded.'),report.index('## Appendix — verification and methodology'))

    def test_saved_lulu_replay_displays_checked_valuation_and_corrected_judgment(self):
        import shutil
        source = Path(__file__).parents[1] / 'runs/LULU_2026-12-09_17-46-00_EST'
        if not source.exists():
            self.skipTest('Saved LULU evidence is unavailable')
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory) / 'run'
            shutil.copytree(source, run)
            original = next(run.glob('worksheet_*.md')).read_text()
            text = desk.final_report(run, 'LULU', {}).read_text()
            self.assertIn(r'\$65.54, \$88.63 and \$129.58', text)
            self.assertIn('not conventional free cash flow to equity', text)
            self.assertNotIn('Valuation assessment: not assessed pending', text)
            self.assertNotIn('capital spending exceeds its cash generation', text)
            self.assertIn('operating cash flow exceeded capital spending', text)
            self.assertIn('net revenue outlook for 2026 was cut', text)
            self.assertNotIn('neutral disclosure context', text)
            self.assertLess(text.index('## Overview'), text.index('## Verification record'))
            self.assertEqual(next(run.glob('worksheet_*.md')).read_text(), original)
            hook_spec = importlib.util.spec_from_file_location('report_hook', Path(__file__).parents[1] / '.codex/hooks/verify_worksheet.py')
            hook = importlib.util.module_from_spec(hook_spec)
            hook_spec.loader.exec_module(hook)
            report = run / 'final_desk_report.md'
            settings = Path(__file__).parents[1] / 'worksheet_settings.json'
            sheet = next(run.glob('worksheet_*.md'))
            self.assertEqual(hook.verify_final_report(report, sheet, settings, run / 'market_data.json'), [])
            report.write_text(text.replace('Annual operating cash flow exceeded capital spending; other cash needs', 'Cash was not checked; other cash needs'))
            self.assertTrue(hook.verify_final_report(report, sheet, settings, run / 'market_data.json'))

    def test_prompt_echo_is_rejected_and_next_research_section_survives(self):
        raw = ('## Investment Recommendation\n### System:\nSecret agent instruction.\n'
               '## Identity\nYou are an Investment Advisor.\n## Output\n'
               'Follow these output instructions.\n## Peer-relative valuation\nComparable peer data.\n')
        cleaned = desk.client_team_report(raw)
        self.assertNotIn('### System:', cleaned)
        self.assertNotIn('## Identity', cleaned)
        self.assertNotIn('output instructions', cleaned)
        self.assertIn('Research text was unavailable', cleaned)
        self.assertIn('Comparable peer data.', cleaned)

    def test_malformed_bullets_and_machine_disclaimer_are_cleaned(self):
        raw = ('## Future Developments and Strategic Recommendations\n'
               '*   First supported observation. *   Second supported observation. '
               'Please note that this is a machine-generated response based on instructions.')
        cleaned = desk.client_team_report(raw)
        self.assertIn('First supported observation.\n\n* Second supported observation.', cleaned)
        self.assertNotIn('machine-generated', cleaned)

    def test_latest_saved_lulu_instruction_echo_is_not_displayed(self):
        path = Path(__file__).parents[1] / 'runs/LULU_2026-12-09_13-36-03_EST/final_desk_report.md'
        if not path.exists():
            self.skipTest('Saved LULU run is unavailable')
        cleaned = desk.sanitize_client_text(path.read_text())
        for phrase in ('### System:', '## Identity', '## How I Read a Company', '## Criteria I Score', '## Numeric decision triggers', 'machine-generated response'):
            self.assertNotIn(phrase, cleaned)
        self.assertIn('## Peer-relative valuation', cleaned)
        self.assertIn('**Recommendation: Hold.**', cleaned)

    def test_top_screen_ticker_uses_highest_ranked_in_window_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "registry.json").write_text(json.dumps([
                {"stage": "registered", "symbol": {"value": "WAIT"}, "total_points": "99"},
                {"stage": "in its window", "symbol": {"value": "LOW"}, "total_points": "2"},
                {"stage": "in its window", "symbol": {"value": "TOP"}, "total_points": "3"},
            ]))
            self.assertEqual(desk.top_screen_ticker(run), "TOP")

    def test_top_screen_ticker_refuses_no_ranked_ticker(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "registry.json").write_text("[]")
            with self.assertRaisesRegex(RuntimeError, "no ranked name"):
                desk.top_screen_ticker(run)

    def test_top_screen_ticker_uses_the_only_eligible_unranked_name_when_ranking_is_blank(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "registry.json").write_text(json.dumps([
                {"stage": "in its window", "symbol": {"value": "ONLY"}, "unranked_reason": "first price is blank"},
            ]))
            self.assertEqual(desk.top_screen_ticker(run), "ONLY")

    def test_matching_registry_copies_only_the_matching_ticker_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = Path(tmp) / "registry.json"
            registry.write_text(json.dumps([
                {"new_company_cik": "0000000001", "symbol": {"value": "OTHER"}},
                {"new_company_cik": "0000000002", "symbol": {"value": "MATCH"}, "registration": {"accession": "0000000000-00-000001"}},
            ]))
            rows = desk.matching_registry_rows("MATCH", "0000000002", [registry])
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["symbol"]["value"], "MATCH")

    def test_uses_saved_earnings_8_k_accepted_time_for_the_market_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "02_step_2_output.json").write_text(json.dumps({
                "8-K": {"accepted": "2026-11-24 16:09:13"}
            }))
            self.assertEqual(desk.earnings_accepted_time(run), "2026-11-24 16:09:13")

    def test_final_filing_list_includes_peer_filings_read_for_relative_valuation(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "02_step_2_output.json").write_text(json.dumps({
                "8-K": {"form": "8-K", "accession": "0000000000-00-000001"}
            }))
            (run / "07_step_7_output.json").write_text(json.dumps({
                "peer_data": [{"ticker": "PEER", "facts": [
                    {"key": "total_revenue", "filing": "0000000000-00-000002"}
                ]}]
            }))
            self.assertIn("peer filing (0000000000-00-000002)", desk.filings_read(run))

    def test_final_report_keeps_one_authoritative_worksheet_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "verified_report.md").write_text(
                "## Verification Marks\n\n| Report line | Number | Mark |\n|---:|---:|---|\n"
                "| 4 | 10 | correct |\n\n## Verifier Semantic Check\n\nSemantic review.\n\n"
                "## Overview\nTeam context\n"
            )
            (run / "investment_report.md").write_text(
                "## Overview\nSource-gated team context\n\n## Investment Recommendation\nMain support.\n"
            )
            (run / "worksheet_2026-01-01.md").write_text(
                "## View\n- View: less than the price.\n\n"
                "## Recommendation\n- **Recommendation: Sell.** Supported low value is below the price.\n"
            )
            (run / "02_step_2_output.json").write_text(json.dumps({"8-K": {"form": "8-K", "accession": "0000000000-00-000001"}}))
            (run / "peer_relative_valuation.md").write_text("## Peer-relative valuation\n- Relative valuation conclusion: not established.\n")
            (run / "guidance_credibility.md").write_text("## Guidance credibility monitor\n- Credibility conclusion: not established.\n")
            (run / "bull_bear_thesis.md").write_text("## Filing-bounded Bull / Base / Bear thesis matrix\n- Matrix context.\n")
            (run / "peer_relative_valuation.json").write_text(json.dumps({"classification": "not established", "reason": "no safely mapped peer"}))
            (run / "guidance_monitor.json").write_text(json.dumps({"result_vs_guidance": []}))
            report = desk.final_report(run, "TEST", {"agent team": 1.0})
            text = report.read_text()
            self.assertEqual(report.name, "final_desk_report.md")
            self.assertEqual(text.count("View: less than the price."), 1)
            self.assertIn("sole authoritative client view", text)
            self.assertIn("- **Recommendation: Sell.** Supported low value is below the price.", text)
            self.assertIn("**Recommendation: Sell.**", text)
            self.assertIn("## Peer-relative valuation", text)
            self.assertIn("## Guidance credibility monitor", text)
            self.assertIn("## Verification record", text)
            self.assertTrue(text.startswith('# Final desk report: TEST\n\n## Investment Recommendation\n'))
            self.assertLess(text.index("## Investment Recommendation"), text.index("Filings read:"))
            self.assertLess(text.index("## Investment Recommendation"), text.index("## Verification record"))
            self.assertIn("### Verification Marks", text)
            self.assertIn("### Verifier Semantic Check", text)
            self.assertGreater(text.index("### Verification Marks"), text.index("## Overview"))
            self.assertIn("### Relative value analysis", text)
            self.assertIn("## Filing-bounded Bull / Base / Bear thesis matrix", text)
            self.assertIn("## External analyst-consensus context", text)
            self.assertIn("required report section is missing", text)
            self.assertIn("Source-gated team context", text)
            self.assertNotIn("Team context", text)
            brief = run / "client_brief.html"
            self.assertTrue(brief.exists())
            self.assertIn("TEST investment brief", brief.read_text())
            self.assertIn("Semantic review</span><strong>Not established", brief.read_text())
            recommendation_section = text.split("## Investment Recommendation", 1)[-1].split("## Overview", 1)[0]
            self.assertIn("**Recommendation: Sell.**", recommendation_section)
            self.assertTrue(text.rstrip().endswith("Any remaining errors are my own."))

    def test_verifier_evidence_displays_semantic_warning(self):
        verified = 'Filings read: 10-K\n## Verification Marks\nMarks.\n## Verifier Semantic Check\n**Semantic review unavailable.** Review manually.\n## Overview\nNarrative.\n'
        result = desk.verifier_evidence(verified)
        self.assertIn('Semantic review unavailable', result)
        self.assertNotIn('Narrative.', result)

    def test_current_decision_is_added_without_a_model_rewrite(self):
        report = "## Overview\nContext\n\n## Investment Recommendation\nSupport\n\n## Next section\nText\n"
        decision = "- **Recommendation: Buy.** The printed low value exceeds the price."
        amended = desk.add_current_decision(report, decision)
        section = amended.split("## Investment Recommendation", 1)[1].split("## Next section", 1)[0]
        self.assertIn("### Current worksheet decision", section)
        self.assertIn(decision, section)
        self.assertEqual(amended.count(decision), 1)

    def test_checked_valuation_is_shown_inside_existing_section(self):
        report = '## Overview\nContext\n\n## Valuation Insights\nFinancial facts.\n\n## Investment Recommendation\nView.\n'
        worksheet = ('## Price, value, and liquidity\n'
                     '- Low value per share: 10; mid value per share: 20; high value per share: 30.\n'
                     '- Discount-rate sensitivity, all other base assumptions held fixed: test.\n'
                     '- Automatic scenario basis: assumptions are illustrative.\n'
                     '- Price: 15.\n\n## View\n')
        amended = desk.add_worksheet_valuation(report, worksheet)
        section = amended.split('## Valuation Insights', 1)[1].split('## Investment Recommendation', 1)[0]
        self.assertIn('Low value per share: 10', section)
        self.assertIn('Discount-rate sensitivity', section)
        self.assertIn('not a validated investment target', section)
        self.assertIn('Financial facts.', section)
        missing = desk.add_worksheet_valuation(report, '## Price, value, and liquidity\n- not computed: missing debt.\n\n## View\n')
        self.assertIn('not computed: missing debt', missing.split('## Valuation Insights',1)[1].split('## Investment Recommendation',1)[0])

    def test_client_brief_shows_specific_worksheet_valuation_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            worksheet = ('## Price, value, and liquidity\n- not computed: missing current debt.\n'
                         '## Recommendation\n- **Recommendation: Hold.** Data limit.\n')
            result = desk.write_client_brief(run, 'TEST', worksheet, '')
            self.assertIn('not computed: missing current debt', result.read_text())

    def test_final_report_leads_with_checked_guidance_monitor(self):
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)
            (run/'verified_report.md').write_text('Team context\n')
            (run/'worksheet_2026-01-01.md').write_text('- **Recommendation: Hold.** Range remains uncertain.\n')
            (run/'8-K_exhibit_99_1.txt').write_text('For 2026, net revenue is expected to be $10 million to $12 million.\n')
            scenario={'period':'2026','metric':'net revenue','target':'$10 million to $12 million',
                      'source_file':'8-K_exhibit_99_1.txt','line':'1'}
            (run/'bull_bear_thesis.json').write_text(json.dumps({'annual_guidance_scenario':scenario}))
            report=desk.final_report(run,'TEST',{}).read_text()
            lead=report.split('## Investment Recommendation',1)[1].split('## Verification record',1)[0]
            self.assertIn('What could change the view',lead)
            self.assertIn(r'\$10 million to \$12 million',lead)
            scenario['target']='$90 million to $100 million'
            (run/'bull_bear_thesis.json').write_text(json.dumps({'annual_guidance_scenario':scenario}))
            report=desk.final_report(run,'TEST',{}).read_text()
            self.assertNotIn('$90 million',report)

    def test_legacy_run_without_thesis_matrix_replays_with_a_limitation(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "verified_report.md").write_text("Team context\n")
            (run / "worksheet_2026-01-01.md").write_text("- **Recommendation: Hold.** Missing evidence.\n")
            (run / "peer_relative_valuation.md").write_text("## Peer-relative valuation\n")
            (run / "guidance_credibility.md").write_text("## Guidance credibility monitor\n")
            text = desk.final_report(run, "TEST", {}).read_text()
            self.assertIn("predates the thesis-matrix feature", text)

    def test_partial_saved_run_reassembles_with_add_on_limitations(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "verified_report.md").write_text("Team context\n")
            (run / "worksheet_2026-01-01.md").write_text("- **Recommendation: Hold.** Missing evidence.\n")
            text = desk.final_report(run, "TEST", {}).read_text()
            self.assertIn("did not finish this add-on", text)

    def test_verified_report_ends_with_the_checked_worksheet_decision(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "verified_report.md"
            report.write_text("Filings read: 8-K (0000000000-00-000001)\nVerified body\n")
            decision = "- **Recommendation: Hold.** Required valuation input is not available."
            desk.append_final_decision(report, decision)
            text = report.read_text()
            self.assertIn("## Final client decision", text)
            self.assertTrue(text.rstrip().endswith(decision))

    def test_saved_conference_call_requires_an_https_source_and_preserves_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / "call.txt"; source.write_text("Official call text")
            run = root / "run"; run.mkdir()
            with self.assertRaisesRegex(ValueError, "HTTPS"):
                desk.save_conference_call(run, source, "http://example.test/call")
            desk.save_conference_call(run, source, "https://investor.example.test/call")
            self.assertEqual((run / "conference_call.txt").read_text(), "Official call text")
            self.assertEqual(json.loads((run / "conference_call_source.json").read_text())["source_url"], "https://investor.example.test/call")

    def test_final_report_includes_saved_relative_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "verified_report.md").write_text("Team context\n")
            (run / "worksheet_2026-01-01.md").write_text("- **Recommendation: Hold.** Missing evidence.\n")
            (run / "relative_value.md").write_text("## Relative value analysis\n\nRelative view.\n", encoding="utf-8")
            (run / "peer_relative_valuation.md").write_text("## Peer-relative valuation\n", encoding="utf-8")
            (run / "guidance_credibility.md").write_text("## Guidance credibility monitor\n", encoding="utf-8")
            (run / "bull_bear_thesis.md").write_text("## Filing-bounded Bull / Base / Bear thesis matrix\n\nMatrix view.\n", encoding="utf-8")
            text = desk.final_report(run, "TEST", {}).read_text()
            self.assertIn("### Relative value analysis\nRelative view.", text)
            self.assertIn("**Recommendation: Hold.**", text)
            self.assertLess(text.index("## Relative value analysis"), text.index("## Worksheet — sole authoritative client view"))
            self.assertIn("## Filing-bounded Bull / Base / Bear thesis matrix\n\nMatrix view.", text)


if __name__ == "__main__":
    unittest.main()
