import json
import unittest
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.peer_suitability import compare, principal_business, revenue_evidence, announced_exits, financial_accession, sec_profile
from scripts.relative_valuation import catalog_peer_selection


ROOT=Path(__file__).resolve().parents[1]


class PeerSuitabilityTests(unittest.TestCase):
    def test_diversified_retail_and_infrastructure_need_both_revenue_activities(self):
        retail = 'We generate revenue from third-party sellers and consumer merchandise in online stores.'
        cloud = 'We offer compute, storage, and database services to enterprise customers.'
        target = {'sic': '1234', 'business': ('Our stores sell merchandise to consumers and our infrastructure services deliver compute and database capacity. ' * 3), 'revenue_evidence': retail + ' ' + cloud}
        peer = {'sic': '1234', 'business': ('Our stores sell merchandise to consumers and support third-party sellers. ' * 3), 'revenue_evidence': retail}
        self.assertFalse(compare(target, peer)[0])

    def test_saved_diversified_peer_conclusion_is_withheld_without_rewriting_record(self):
        from dashboard_view import withhold_legacy_peer_conclusions
        from scripts.peer_interpretation import interpretation
        run = ROOT / 'runs/AMZN_2026-12-09_21-17-27_EST'
        if not run.exists(): self.skipTest('Saved peer evidence unavailable')
        packet = json.loads((run / 'relative_value.json').read_text())
        original = (run / 'peer_relative_valuation.md').read_text()
        shown = withhold_legacy_peer_conclusions(original, packet['peers'], packet['target'])
        self.assertIn('do not establish comparable retail and technology-infrastructure', shown)
        self.assertNotIn('trades at a peer P/E discount', shown)
        self.assertIn('trades at a peer P/E discount', original)
        self.assertIn('not established', interpretation(packet['target'], packet['peers'], packet['result']))
        import importlib.util
        spec = importlib.util.spec_from_file_location('mixed_relative_value', ROOT / 'Relative Value Test/relative_value.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        self.assertEqual(module.calculate(packet['target'], packet['peers'])['status'], 'not computed')

    def test_generic_words_and_diversified_parent_do_not_qualify(self):
        generic=('Our comprehensive foundation and infrastructure overview is powered by innovation and solutions. ' * 4)
        sales=('Our revenue is generated through subscriptions and software licenses, with revenue from those sources.' * 3)
        profile={'sic':'1234','business':generic,'revenue_evidence':sales}
        self.assertFalse(compare(profile,profile)[0])
        self.assertFalse(compare(profile,{**profile,'selection':'The public parent includes other businesses'})[0])

    def test_saved_lulu_business_comparison_uses_activities_not_sic(self):
        run=ROOT/'runs/LULU_2026-12-09_17-46-00_EST'
        if not run.exists():
            self.skipTest('Saved LULU evidence is unavailable')
        filing=(run/'10-K.txt').read_text()
        target={'sic':'2300','business':principal_business(filing),'revenue_evidence':revenue_evidence(filing)}
        peers=json.loads((run/'peer_relative_valuation.json').read_text())['peers']
        def saved_profile(symbol):
            row=next(x for x in peers if x['ticker']==symbol)['business_evidence']
            return {'sic':row.get('sic'),'business':row.get('business_excerpt',''),
                    'revenue_evidence':row.get('revenue_excerpt','')}
        self.assertTrue(compare(target,saved_profile('NKE'))[0])
        self.assertFalse(compare(target,saved_profile('CRI'))[0])
        self.assertTrue(compare(target,{**saved_profile('NKE'),'sic':''})[0])
        deck=saved_profile('DECK')
        # The saved packet has no revenue excerpt. A wrapped filing sentence
        # must supply the sales evidence before the peer can pass.
        self.assertFalse(compare(target,deck)[0])
        wrapped=('Our brands\nsell\nour\nproducts through\nquality domestic and international retailers and international distributors in\nour\nwholesale channel, and directly to\nglobal consumers through\nour\nDirect-to-Consumer channel, which is comprised of an e-commerce and retail\nstore presence.')
        deck['revenue_evidence']=revenue_evidence('Item 1. Business\n'+wrapped+'\nItem 1A. Risk Factors')
        self.assertFalse(compare(target,deck)[0])
        target['exited_activities']=announced_exits((run/'8-K_exhibit_99_1.txt').read_text())
        self.assertIn('footwear', target['exited_activities'])
        self.assertFalse(compare(target,deck)[0])
        nike=saved_profile('NKE')
        # The stored excerpt ends mid-word; the annual filing continues with
        # this product description, which the production screen reads in full.
        nike['business'] += 'rel, equipment, accessories and services. NIKE is the largest seller of athletic footwear and apparel in the world.'
        self.assertTrue(compare(target,nike)[0])

    def test_shared_generic_classification_and_channels_do_not_establish_products(self):
        target={'sic':'1234','business':('We design and sell industrial precision optical instruments for laboratory analysis. ' * 4),
                'revenue_evidence':'We generate revenue through our retail stores and online distribution channels.'}
        other={'sic':'1234','business':('We design and sell handcrafted kitchen furniture for household consumers. ' * 4),
               'revenue_evidence':'We generate revenue through our retail stores and online distribution channels.'}
        self.assertFalse(compare(target,other)[0])

    def test_legacy_report_hides_unsupported_peer_estimate_without_changing_source(self):
        from dashboard_view import withhold_legacy_peer_conclusions
        text='## Overview\n\nKeep.\n\n## Relative value analysis\n\nImplied relative price: $100.\n\n## Next\n\nKeep too.\n'
        shown=withhold_legacy_peer_conclusions(text,[{'ticker':'OLD'}])
        self.assertNotIn('$100',shown)
        self.assertIn('withheld',shown)
        self.assertIn('## Next',shown)
        self.assertIn('$100',text)
        self.assertEqual(withhold_legacy_peer_conclusions(text,[{'business_suitability':'supported','business_screen_version':'specific-evidence-v2'}]),text)

    def test_mixed_filing_and_later_peer_are_refused(self):
        facts=[{'key':'total_revenue','period':'current','value':1,'filing':'annual'},
               {'key':'diluted_eps','period':'current','value':1,'filing':'later'}]
        with self.assertRaises(ValueError): financial_accession(facts)
        sec=SimpleNamespace(SEC_DATA='https://example.test',
            submissions=lambda client,cik:[SimpleNamespace(form='10-K',accession='annual',filing_date='2026-02-02')])
        client=SimpleNamespace(get_json=lambda url:{'sic':'7372'})
        with self.assertRaisesRegex(ValueError,'after the target release'):
            sec_profile(client,sec,'0000000001','annual','2026-02-01 16:10:00')

    def test_saved_business_sections_do_not_turn_incidental_words_into_peers(self):
        cases={'ADBE':'ADBE_2026-12-09_15-42-17_EST','KO':'KO_2026-12-09_13-31-49_EST',
               'LULU':'LULU_2026-12-09_15-36-14_EST','SNOW':'SNOW_2026-12-09_10-18-35_EST',
               'NVDA':'NVDA_2026-12-08_13-58-29_EST'}
        picks={ticker:{p['ticker'] for p in catalog_peer_selection((ROOT/'runs'/name/'10-K.txt').read_text(),ticker)}
               for ticker,name in cases.items()}
        self.assertFalse(picks['ADBE'] & {'AMD','NVDA','INTC','AVGO'})
        self.assertEqual(picks['KO'],{'KDP','MNST','PEP'})
        self.assertEqual(picks['LULU'],{'NKE','DECK','UA'})
        self.assertFalse(picks['SNOW'] & {'AMD','NVDA','INTC','AVGO'})
        self.assertTrue(picks['NVDA'] <= {'AMD','AVGO','INTC'})

    def test_saved_business_and_revenue_evidence_require_both(self):
        paths={'ADBE':'ADBE_2026-12-09_15-42-17_EST','MSFT':'MSFT_2026-12-08_11-25-52_EST',
               'SNOW':'SNOW_2026-12-09_10-18-35_EST','NVDA':'NVDA_2026-12-08_13-58-29_EST'}
        def profile(ticker,sic):
            text=(ROOT/'runs'/paths[ticker]/'10-K.txt').read_text()
            return {'sic':sic,'business':principal_business(text),'revenue_evidence':revenue_evidence(text)}
        adobe=profile('ADBE','7372')
        self.assertFalse(compare(adobe,profile('MSFT','7372'))[0])
        self.assertFalse(compare(adobe,profile('NVDA','3674'))[0])
        self.assertFalse(compare(adobe,profile('SNOW','7372'))[0])
        missing={**profile('MSFT','7372'),'revenue_evidence':''}
        self.assertFalse(compare(adobe,missing)[0])
        self.assertFalse(compare(adobe,{**missing,'sic':''})[0])

    def test_old_adobe_peer_packet_is_not_eligible_by_default(self):
        import importlib.util
        path=ROOT/'Relative Value Test'/'relative_value.py'
        spec=importlib.util.spec_from_file_location('relative_peer_validation',path)
        rv=importlib.util.module_from_spec(spec);spec.loader.exec_module(rv)
        packet=json.loads((ROOT/'runs/ADBE_2026-12-09_15-42-17_EST/relative_value.json').read_text())
        self.assertEqual(rv.calculate(packet['target'],packet['peers'])['status'],'not computed')

    def test_production_peer_build_checks_business_before_classification(self):
        import checkpoint_1.equity_desk as sec
        import scripts.relative_valuation as relative
        sources={'ADBE':('ADBE_2026-12-09_15-42-17_EST','7372','0000796343'),
                 'NVDA':('NVDA_2026-12-08_13-58-29_EST','3674','0001045810'),
                 'MSFT':('MSFT_2026-12-08_11-25-52_EST','7372','0000789019')}
        def profile(client,service,cik,accession,accepted,target_text=None):
            ticker=next(k for k,v in sources.items() if v[2]==cik)
            text=target_text if target_text is not None else (ROOT/'runs'/sources[ticker][0]/'10-K.txt').read_text()
            return {'sic':sources[ticker][1], 'accession':accession, 'business':principal_business(text),
                    'revenue_evidence':revenue_evidence(text),'filing_url':'https://example.test/filing'}
        peers=[]
        for ticker in ('NVDA','MSFT'):
            name,_,cik=sources[ticker]
            facts=json.loads((ROOT/'runs'/name/'facts.json').read_text())
            peers.append({'ticker':ticker,'cik':cik,'facts':sec.source_facts(facts),'selection':{'basis':'test candidate'}})
        source=ROOT/'runs'/sources['ADBE'][0]
        with tempfile.TemporaryDirectory() as tmp:
            run=Path(tmp)
            for filename in ('facts.json','07_step_7_output.json','market_data.json','02_step_2_output.json','run_manifest.json','10-K.txt'):
                shutil.copy2(source/filename,run/filename)
            with patch.object(relative,'automatic_peer_packet',return_value={'peer_data':peers}), \
                 patch.object(relative,'reader_output',return_value={'valuation_price':{'close':100,'date':'2026-09-10'}}), \
                 patch.object(sec,'EdgarClient',return_value=object()), \
                 patch('scripts.peer_suitability.sec_profile',side_effect=profile):
                result,_=relative.build(run)
            by_ticker={item['ticker']:item for item in result['peers']}
            self.assertEqual(by_ticker['NVDA']['business_suitability'],'not established')
            self.assertEqual(by_ticker['MSFT']['business_suitability'],'not established')
            self.assertEqual(result['classification'],'not established')


if __name__=='__main__': unittest.main()
