"""Conservative business-comparability checks for peer valuation candidates."""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter


# These words describe issuers and filings rather than specific products or
# revenue sources. The filter applies to every company and industry.
COMMON = set('about after also among and are as at based been being business businesses company companies customers customer develop development each for from global group have including include international into its market markets more most new not of offering offerings operation operations other our over provide provides products product sales sell service services their them these they through under use using various were which with worldwide year years'.split())
COMMON |= set('across acrosses acces acros allow analytic application around build capabilities capabilitie cloud consumer content create data deliver digital drive enable enterprise experience feature first focus growing growth help insight intelligence integrated innovation layer management model native offer opportunity organization partner people platform power scale solution such support table technology that this three time tools users value well will within work'.split())
COMMON |= set('agent artificial believe bring continue empower enabling every evolving financial industry innovative meet mission powerful realize secure ways world'.split())
COMMON |= set('accounting acquisition additional agreement amount associated attributable basis benefit billion certain change compared compensation consolidated consist contract cost costs decrease decreased demand driven during earnings estimate expense expenses fees fiscal foreign generally grew increase increased income judgment mainly million obligation operating part party performance period primarily recognized related result revenue revenues term when'.split())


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
    return '\n'.join(lines[:25])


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


def compare(target: dict, peer: dict) -> tuple[bool, str]:
    """Require a matching SEC primary-business classification and activity evidence.

    The classification is a screen, not proof of an identical revenue mix.
    An absent SIC, an unavailable business description or weak overlap fails
    closed. No company names or industry-specific rules are used.
    """
    target_sic, peer_sic=str(target.get('sic') or ''),str(peer.get('sic') or '')
    if not re.fullmatch(r'\d{4}',target_sic) or not re.fullmatch(r'\d{4}',peer_sic):
        return False, 'SEC primary-business classification is unavailable'
    if target_sic != peer_sic:
        return False, 'SEC primary-business classifications differ'
    a,b=target.get('business',''),peer.get('business','')
    if len(a)<150 or len(b)<150:
        return False, 'principal business description is unavailable'
    common=terms(a[:8000])&terms(b[:8000])
    if len(common)<2:
        return False, 'principal business descriptions lack sufficient shared activity evidence'
    target_revenue, peer_revenue = target.get('revenue_evidence',''), peer.get('revenue_evidence','')
    revenue_common=terms(target_revenue)&terms(peer_revenue)
    if not target_revenue or not peer_revenue or len(revenue_common)<2:
        return False, 'comparable revenue sources are not established from the annual filings'
    return True, ('same SEC primary-business classification; saved annual business descriptions share '
                  + ', '.join(sorted(common)[:5]) + '; revenue-source evidence shares '
                  + ', '.join(sorted(revenue_common)[:5]) + '; consolidated business mix can still differ')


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
