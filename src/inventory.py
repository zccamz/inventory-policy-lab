"""Weekly order-up-to inventory simulation for one SKU.

Dates and lead times are in calendar days. The input is a sparse history of
nonnegative integer unit sales, with missing dates interpreted as zero. Supply
capacity is unlimited and unmet demand is lost. All figures are in units.
"""

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from math import ceil


REVIEW_DAYS = 7
DAY = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class DayResult:
    date: date
    demand: int
    opening_on_hand: int  # Before today's receipts.
    received: int
    ordered: int
    target: int | None
    fulfilled: int
    lost: int
    closing_on_hand: int
    outstanding: int  # Pipeline after today's orders.


def _daily_units(demand: Mapping[date, int], day: date) -> int:
    units = demand.get(day, 0)
    if not isinstance(units, int) or isinstance(units, bool) or units < 0:
        raise ValueError(f"Demand for {day} must be a nonnegative integer")
    return units


def _order_up_to_target(
    history: deque[int], protection_days: int, quantile_rank: int | None
) -> int:
    """Use the observed history through yesterday to set the review target."""
    if quantile_rank is None:
        # Ceiling of mean daily demand multiplied by the protection horizon.
        return (sum(history) * protection_days + len(history) - 1) // len(history)

    values = list(history)
    rolling_sum = sum(values[:protection_days])
    totals = [rolling_sum]
    for i in range(protection_days, len(values)):
        rolling_sum += values[i] - values[i - protection_days]
        totals.append(rolling_sum)
    totals.sort()
    return totals[quantile_rank - 1]


def simulate(
    demand: Mapping[date, int],
    *,
    start: date,
    end: date,
    lead_days: int = 7,
    quantile: float | None = None,
    lookback_days: int = 56,
) -> list[DayResult]:
    """Replay a single SKU from start through end, both dates inclusive.

    Start with zero stock and an empty pipeline. At the opening of each date,
    receive outstanding deliveries. On Mondays, order the positive difference
    between the target and the current on-hand plus outstanding inventory.
    The order arrives at the opening of the date exactly lead_days later.
    Then serve today's demand, carry leftover stock, and discard unmet demand.

    A None quantile selects a trailing-mean target. A quantile in (0, 1]
    selects the nearest-rank empirical quantile of all overlapping protection-
    period totals fully contained in the past lookback_days. A protection
    period covers lead_days plus the seven days until the next order review.
    The caller supplies pre-start history even when scoring a shorter period.
    """
    if end < start:
        raise ValueError("end must be on or after start")
    if not isinstance(lead_days, int) or isinstance(lead_days, bool) or lead_days < 1:
        raise ValueError("lead_days must be a positive integer")
    if not isinstance(lookback_days, int) or isinstance(lookback_days, bool) or lookback_days < 1:
        raise ValueError("lookback_days must be a positive integer")

    protection_days = lead_days + REVIEW_DAYS
    quantile_rank = None
    if quantile is not None:
        if not 0 < quantile <= 1:
            raise ValueError("quantile must be in (0, 1]")
        if lookback_days < protection_days:
            raise ValueError("lookback_days must cover at least one protection period")
        window_count = lookback_days - protection_days + 1
        quantile_rank = ceil(Fraction(str(quantile)) * window_count)

    history = deque(
        (_daily_units(demand, start - offset * DAY) for offset in range(lookback_days, 0, -1)),
        maxlen=lookback_days,
    )
    pipeline: dict[date, int] = {}
    on_hand = 0
    results = []
    day = start
    while day <= end:
        opening_on_hand = on_hand
        received = pipeline.pop(day, 0)
        on_hand += received

        target = None
        ordered = 0
        if day.weekday() == 0:
            target = _order_up_to_target(history, protection_days, quantile_rank)
            ordered = max(0, target - on_hand - sum(pipeline.values()))
            if ordered:
                pipeline[day + lead_days * DAY] = ordered

        units = _daily_units(demand, day)
        fulfilled = min(units, on_hand)
        on_hand -= fulfilled
        results.append(DayResult(
            date=day, demand=units, opening_on_hand=opening_on_hand,
            received=received, ordered=ordered, target=target, fulfilled=fulfilled,
            lost=units - fulfilled, closing_on_hand=on_hand, outstanding=sum(pipeline.values()),
        ))
        history.append(units)
        day += DAY
    return results
