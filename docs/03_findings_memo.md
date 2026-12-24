# Findings memo

**To:** Emergency department program director (fictional)
**Subject:** Why we miss the length-of-stay targets, and what would change the result
**Period:** October 2025 to September 2026, simulated data

## The answer

Two different problems sit behind the misses. **Admitted patients miss because they wait for an
inpatient bed; low-urgency patients miss because they wait for a doctor, most of all overnight.**
They need different fixes.

| Group | Target | Within target | 90th percentile stay |
| --- | --- | --- | --- |
| Low urgency, sent home | 90% in 4 h | 78.5% | 5.8 h |
| High urgency, sent home | 90% in 8 h | **90.4% (met)** | 7.9 h |
| Admitted | 90% in 8 h | 25.3% | 43.6 h |

## What is behind it

1. **Admitted patients who miss the target spend 19 of their 25 hours waiting to leave** after the
   decision to admit. Those who meet it wait about two hours.
2. **For patients sent home, the difference is mostly the wait for a doctor:** 4.3 hours for those who
   miss the target, against 31 minutes (low urgency) and 43 minutes (high urgency) for those who meet it.
3. **The bed queue reaches the waiting room.** With 0-4 admitted patients waiting for a bed, a new
   arrival waits 0.6 hours for a doctor on average. With 20 or more, it is 5.1 hours, and 35% leave
   without being seen. The averages cover only patients who were seen, so they understate the wait.
4. **Overnight is the weak point for low urgency:** 46% of those arriving in the hour after midnight
   finish in time, against 88% at 6 p.m.
5. **Monday and Tuesday are the weakest days for low urgency:** 72% and 71% within target, against
   88% on Friday.

## What would change it

Each option was tested alone against today, on the same simulated patients over 20 simulated years.
Changes are in percentage points within target.

| Option | Admitted | High urgency | Low urgency |
| --- | --- | --- | --- |
| 10% more inpatient beds opening | **+11.1** | +3.0 | +4.3 |
| Bed handover 1 hour faster | +4.9 | +0.4 | +0.4 |
| A second doctor overnight, midnight to 8 a.m. | -0.1 | +0.4 | **+4.7** |
| One more doctor, 1 p.m. to 10 p.m. | +0.6 | +0.5 | +2.9 |
| Three more treatment spaces | -1.1 | +1.2 | +1.4 |
| Beds open 3 hours earlier in the day | -2.4 | +0.5 | +0.3 |

## Recommendation

1. **Take the bed queue to the hospital, not the department.** More beds opening gives the
   largest gain for admitted and high-urgency patients and nearly the largest for low urgency. A
   faster handover is the next best for admitted patients.
2. **For low urgency, look at overnight cover first.** It does more than an extra afternoon doctor,
   whose shift is one hour longer.
3. **Do not expect any single option to reach 90% for admitted patients.** The best one reaches 34%.

## Read with care

- **"Beds open earlier" looks worse because of a model limit.** In the model, the number of beds stays
  the same and only the time moves. Beds then open before the evening rush of admission decisions, and
  only five can be held empty. In a real hospital, earlier discharges may also free more bed time, so
  this result is not a reason to reject the idea.
- Costs are not included. "10% more beds" is far larger than one doctor's shift.
- This is a simulation of a fictional department. It shows the method, not advice for a real one.
