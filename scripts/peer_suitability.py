"""Conservative business-comparability checks for peer valuation candidates."""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter

SCREEN_VERSION = 'specific-evidence-v2'

# These words describe issuers and filings rather than specific products or
# revenue sources. The filter applies to every company and industry.
COMMON = set('about after also among and are as at based been being business businesses company companies customers customer develop development each for from global group have including include international into its market markets more most new not of offering offerings operation operations other our over provide provides products product sales sell service services their them these they through under use using various were which with worldwide year years'.split())
COMMON |= set('across acrosses acces acros allow analytic application around build capabilities capabilitie cloud consumer content create data deliver digital drive enable enterprise experience feature first focus growing growth help insight intelligence integrated innovation layer management model native offer opportunity organization partner people platform power scale solution such support table technology that this three time tools users value well will within work'.split())
COMMON |= set('agent artificial believe bring continue empower enabling every evolving financial industry innovative meet mission powerful realize secure ways world'.split())
COMMON |= set('accounting acquisition additional agreement amount associated attributable basis benefit billion certain change compared compensation consolidated consist contract cost costs decrease decreased demand driven during earnings estimate expense expenses fees fiscal foreign generally grew increase increased income judgment mainly million obligation operating part party performance period primarily recognized related result revenue revenues term when'.split())
# Business-model and filing boilerplate cannot establish a shared product on
# their own. These exclusions apply across industries, including software.
NONPRODUCT = set('accessorie activitie agentic america annual apparelbrand arrangement assortment assistant awarenes brand branded category channel collaborate commerce core design designed distinctive distribution distributor expand feel fitnes general higher industrie line lifestyle location lower marketing mobile needs offer online operate order percentage point professional program range rate refer report represented retail retailer segment sourcing store strateg strategic strategy style subsidiary subsidiarie third total website while women'.split())
NONPRODUCT |= set('activation categorie center expanded expect fabric generate generated improving increasing inventory massive material number partie plan quality selling serve training usage wholesale'.split())
NONPRODUCT |= set('ability addition authorized base both cash centric combine comprehensive comprised contain control corporation currency developer effort engagement established finished fixed fluctuation foundation fully impact infrastructure level licensed name nature network orchestration overview powered premise prior provider purchase ratably recognize relationship require resource sold some statement structure technical terms than trade transaction united upon used value variety volume workflow'.split())


def principal_business(text: str) -> str:
    """Return the start of Item 1, never the full filing or its risk factors."""
    headings=list(re.finditer(r'(?im)^\s*item\s*1\.?\s+b\s*usiness\.?\s*$', text))
    if headings:
        # The table of contents can repeat the heading. The actual section is
        # the last occurrence before Item 1A; retain a bounded opening only.
        sections=[]
        for heading in headings:
            tail=text[heading.end():heading.end()+35000]
            end=re.search(r'(?im)^\s*item\s*1a\.?\s+risk factors\b',tail)
            sections.append(tail[:end.start()] if end else tail)
        return max(sections,key=len)
    # Small, explicitly supplied business descriptions are also useful for
    # offline testing. Do not turn an unstructured long filing into a profile.
    return text if len(text) <= 3000 else ''


def terms(text: str) -> set[str]:
    words=re.findall(r'[a-z][a-z0-9]{3,}',text.lower())
    counts=Counter(w[:-1] if len(w)>5 and w.endswith('s') else w for w in words if w not in COMMON)
    return {w for w,_ in counts.most_common(100) if w not in COMMON}


def revenue_evidence(text: str) -> str:
    """Extract revenue-source statements from business and management discussion."""
    headings=list(re.finditer(r'(?im)^\s*item\s*7\.?\s+management',text))
    discussion=text[headings[-1].start():headings[-1].start()+50000] if headings else ''
    source=principal_business(text)+'\n'+discussion
    lines=[line.strip() for line in source.splitlines()
           if 40 < len(line) < 1200 and re.search(r'\brevenues?\b',line,re.I)
           and re.search(r'\b(?:subscription|consumption|sales?|licenses?|fees?|generat\w*|sources?|derive\w*|consist\w*|products?|services?)\b',line,re.I)]
    # Some SEC exhibits wrap every few words across physical lines. Recover
    # complete sentences that explicitly describe sales channels as evidence.
    normalized = ' '.join(source.split())
    sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', normalized)
    channels = [s for s in sentences if 40 < len(s) < 1200
                and re.search(r'\b(?:sell|sells|selling|sales?|generate\w*)\b', s, re.I)
                and re.search(r'\b(?:products?|services?|subscriptions?)\b', s, re.I)
                and re.search(r'\b(?:channels?|retail\w*|wholesale|customers?|distributors?|commerce|stores?)\b', s, re.I)]
    return '\n'.join((lines + channels)[:40])


def financial_accession(facts: list[dict]) -> str:
    """Require compared annual financial facts to come from one filing."""
    relevant=[f for f in facts if f.get('value') is not None and (
        (f.get('period') == 'current' and f.get('key') in ('total_revenue','operating_income','diluted_eps'))
        or (f.get('period') == 'prior' and f.get('key') == 'total_revenue'))]
    revenue=[f for f in relevant if f.get('key')=='total_revenue' and f.get('period')=='current']
    if len(revenue)!=1 or not revenue[0].get('filing'):
        raise ValueError('peer revenue filing is not established')
    accession=revenue[0]['filing']
    if any(f.get('filing') != accession for f in relevant):
        raise ValueError('peer financial facts do not share one annual filing')
    return accession


def comparable_evidence(target: dict, peer: dict) -> tuple[set[str], set[str], set[str]]:
    """Find non-generic product evidence and independent sales-channel evidence."""
    business = terms(target.get('business', '')[:8000]) & terms(peer.get('business', '')[:8000])
    revenue = terms(target.get('revenue_evidence', '')) & terms(peer.get('revenue_evidence', ''))
    exited = set(target.get('exited_activities') or ())
    return business - NONPRODUCT - exited, revenue, revenue - NONPRODUCT - exited


def mixed_retail_and_infrastructure(profile: dict) -> bool:
    """Identify two distinct disclosed revenue activities, not incidental cloud use."""
    evidence = profile.get('revenue_evidence') or profile.get('mix_revenue_evidence') or profile.get('revenue_excerpt') or ''
    text = ' '.join(str(evidence).split()).lower()
    retail = (re.search(r'\bthird.party sellers?\b', text)
              or (re.search(r'\b(?:retail|e.commerce|online stores?)\b', text)
                  and re.search(r'\b(?:merchandise|fulfillment|consumer goods|grocery)\b', text)))
    infrastructure = re.search(r'\b(?:cloud (?:computing|infrastructure|services?)|(?:compute|computing)[^.;]{0,100}\bstorage[^.;]{0,100}\bdatabase)\b', text)
    return bool(retail and infrastructure)


def saved_mix_mismatch(target: dict, peers: list[dict]) -> bool:
    """Refuse a saved consolidated comparison when a second business is unchecked."""
    profile = target.get('business_profile') or {}
    if not mixed_retail_and_infrastructure(profile):
        return False
    supported = [p for p in peers if p.get('business_suitability') == 'supported']
    return bool(supported and any(not mixed_retail_and_infrastructure(p.get('business_evidence') or {}) for p in supported))


def announced_exits(text: str) -> list[str]:
    """Identify explicitly announced product or business exits, not speculation."""
    found = set()
    for match in re.finditer(r'\b(?:the company|our company|we)\s+plans? to exit (?:the )?([a-z][a-z-]{2,30}) (?:category|business|segment|market|product line)\b', text, re.I):
        found.update(terms(match.group(1)))
    return sorted(found)


def compare(target: dict, peer: dict) -> tuple[bool, str]:
    """Require shared economic activity and sales evidence; SIC is context."""
    if re.search(r'parent includes other businesses|diversified public parent', str(peer.get('selection', '')), re.I):
        return False, 'the named competing business is part of a diversified public parent; consolidated comparability is not established'
    target_sic, peer_sic=str(target.get('sic') or ''),str(peer.get('sic') or '')
    a,b=target.get('business',''),peer.get('business','')
    if len(a)<150 or len(b)<150:
        return False, 'principal business description is unavailable'
    target_revenue, peer_revenue = target.get('revenue_evidence',''), peer.get('revenue_evidence','')
    if mixed_retail_and_infrastructure(target) != mixed_retail_and_infrastructure(peer):
        return False, 'the filings do not establish comparable consolidated retail and technology-infrastructure revenue activities'
    common,revenue_common,revenue_specific=comparable_evidence(target,peer)
    if not target_revenue or not peer_revenue or len(revenue_common)<2:
        return False, 'comparable revenue sources are not established from the annual filings'
    if len(common)<2 or not (common & revenue_specific):
        reason = 'principal products and revenue activities lack sufficient specific overlap'
        return False, reason + (' after excluding announced target exits in the saved release' if target.get('exited_activities') else '')
    sic = ('same SEC classification' if re.fullmatch(r'\d{4}',target_sic) and target_sic==peer_sic
           else 'different SEC classifications' if re.fullmatch(r'\d{4}',target_sic) and re.fullmatch(r'\d{4}',peer_sic)
           else 'SEC classification unavailable')
    exit_note = '; announced target exits are excluded from activity matching' if target.get('exited_activities') else ''
    revenue_labels = revenue_specific | (revenue_common & {'retail', 'retailer', 'store', 'commerce', 'channel', 'wholesale', 'subscription', 'license'})
    return True, (sic + exit_note + '; saved business evidence shares '
                  + ', '.join(sorted(common)[:5]) + '; revenue evidence shares '
                  + ', '.join(sorted(revenue_labels or revenue_common)[:5]) + '; consolidated business mix can still differ')


def sec_profile(client, sec, cik: str, accession: str, accepted: str, target_text: str | None = None) -> dict:
    """Obtain SEC classification and the matching pre-release annual business section."""
    submission=client.get_json(f'{sec.SEC_DATA}/submissions/CIK{cik}.json')
    sic=str(submission.get('sic') or '')
    if target_text is not None:
        return {'sic':sic,'sic_description':submission.get('sicDescription',''),
                'business':principal_business(target_text), 'accession':accession,
                'revenue_evidence':revenue_evidence(target_text),
                'sic_source':'SEC submissions metadata (current classification)'}
    filing=next((f for f in sec.submissions(client,cik) if f.form=='10-K' and f.accession==accession),None)
    if filing is None: raise ValueError('peer annual filing matching the financial facts is unavailable')
    cutoff=dt.datetime.fromisoformat(accepted.replace('Z','+00:00'))
    filed=dt.date.fromisoformat(filing.filing_date)
    if filed>cutoff.date(): raise ValueError('peer annual filing was filed after the target release')
    if filed==cutoff.date():
        moment=dt.datetime.fromisoformat(sec.accepted_time(client,cik,filing).replace('Z','+00:00'))
        if moment>cutoff: raise ValueError('peer annual filing was accepted after the target release')
    text=sec.plain_text(client.get(sec.filing_url(cik,filing)).content)
    return {'sic':sic,'sic_description':submission.get('sicDescription',''),
            'business':principal_business(text),'accession':accession,
            'revenue_evidence':revenue_evidence(text),
            'filing_url':sec.filing_url(cik,filing),
            'sic_source':'SEC submissions metadata (current classification)'}
