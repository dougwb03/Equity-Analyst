"""Estimate a dated cost-of-equity sensitivity from saved market observations.

The one-year daily beta uses unadjusted closing prices. The equity-risk premium
is an explicit assumption; neither the estimate nor CAPM is a fact or a promise.
"""
from __future__ import annotations

import datetime as dt
import math


def estimate(stock: dict, evidence: dict, premium: float, as_of: str, accepted: str) -> dict | None:
    try:
        cutoff = dt.date.fromisoformat(as_of)
        moment = dt.datetime.fromisoformat(accepted.replace('Z', '+00:00'))
        if moment.tzinfo is not None:
            from zoneinfo import ZoneInfo
            moment = moment.astimezone(ZoneInfo('America/New_York')).replace(tzinfo=None)
        from pandas.tseries.holiday import USFederalHolidayCalendar
        holidays = {day.date() for day in USFederalHolidayCalendar().holidays(start=cutoff-dt.timedelta(days=14), end=moment.date()+dt.timedelta(days=7))}
        def available(day):
            publication = day + dt.timedelta(days=1)
            while publication.weekday() >= 5 or publication in holidays:
                publication += dt.timedelta(days=1)
            return dt.datetime.combine(publication, dt.time(16, 15)) < moment
        benchmark = evidence['benchmark']
        treasury = evidence['treasury']
        if (evidence.get('status') != 'available' or 'LSEG' not in str(stock.get('source', '')) or benchmark.get('symbol') != 'SPY'
                or 'LSEG' not in str(benchmark.get('source', ''))
                or treasury.get('series') != 'DGS10' or treasury.get('source') != 'Federal Reserve via ALFRED'
                or treasury.get('vintage_date') != (moment.date() - dt.timedelta(days=1)).isoformat()
                or isinstance(premium, bool) or not isinstance(premium, (int, float))
                or not math.isfinite(premium) or not 0 < premium < .15):
            return None
        def closes(rows):
            result = {}
            for row in rows:
                day = dt.date.fromisoformat(str(row['date']))
                value = row['close']
                if day > cutoff or day < cutoff - dt.timedelta(days=370):
                    continue
                if day in result or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                    raise ValueError('invalid price history')
                result[day] = float(value)
            return result
        target, market = closes(stock['rows']), closes(benchmark['rows'])
        dates = sorted(target.keys() & market.keys())
        if len(dates) < 61 or (cutoff - dates[-1]).days > 7:
            return None
        x, y = [], []
        for prior, current in zip(dates, dates[1:]):
            if (current - prior).days > 7:
                return None
            a, b = market[current] / market[prior] - 1, target[current] / target[prior] - 1
            if max(abs(a), abs(b)) > .4:
                return None  # Unadjusted split or extreme move needs review.
            x.append(a); y.append(b)
        mx, my = sum(x) / len(x), sum(y) / len(y)
        variance = sum((v - mx) ** 2 for v in x)
        if variance <= 0:
            return None
        beta = sum((a - mx) * (b - my) for a, b in zip(x, y)) / variance
        candidates = []
        for row in treasury['observations']:
            day = dt.date.fromisoformat(str(row['date']))
            value = row['yield_percent']
            if day <= cutoff and 0 <= (cutoff - day).days <= 7 and available(day) and isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 < value < 20:
                candidates.append((day, float(value)))
        if not candidates or beta <= 0 or not math.isfinite(beta):
            return None
        day, yield_percent = max(candidates)
        cost = yield_percent / 100 + beta * premium
        if not math.isfinite(cost) or cost <= 0:
            return None
        return {'method': 'historical_capm', 'beta': beta, 'observations': len(x),
                'benchmark': 'SPY', 'start': dates[0].isoformat(), 'end': dates[-1].isoformat(),
                'risk_free_date': day.isoformat(), 'risk_free_percent': yield_percent,
                'equity_risk_premium': float(premium), 'cost_of_equity': cost}
    except (KeyError, TypeError, ValueError, OverflowError, ZeroDivisionError):
        return None
