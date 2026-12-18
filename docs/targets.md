# Target options and base rates

**Status: decided on 18 December 2026.** The recommendation below was adopted as it stands; the
decisions and their reasons are D1-D4 in [decisions.md](decisions.md).
All figures come from `scripts/build_targets.py`; the full tables are in
[base_rates.md](base_rates.md).

## The panels

A **round** is one classification of every county.

- **IPC (official):** the current period of each IPC analysis. 13 rounds, January 2017 to
  September 2025, 1,007 county-rounds. Official phases to October 2022; phases from September 2023
  derived with the 20% rule (see [data_inventory.md](data_inventory.md)).
- **FEWS NET:** the current situation in each Food Security Outlook. 49 rounds, January 2011 to
  June 2026, 3,869 county-rounds, 79 counties.

Names are matched to the 79 COD-AB counties (`src/ssd_ews/counties.py`). Where a source splits a
county (IPC: Baliet and Akoka; FEWS NET 2014-2017: Koch and Mayendit), the county takes the most
severe phase of its parts.

## Four candidate targets

For each county and round:

| Target | Definition | Who can have it |
| :- | :- | :- |
| `p3plus` | phase 3 (Crisis) or worse | every county-round |
| `p4plus` | phase 4 (Emergency) or worse | every county-round |
| `deteriorated` | at least one phase worse than the previous round | county-rounds with a phase in the previous round |
| `entered_p4` | phase 4+ now, phase 1-3 in the previous round | county-rounds in phase 1-3 in the previous round ("at risk") |

The previous round is the series' immediately preceding round. A county missing from it gets no
transition, rather than one compared with an older round.

## What the base rates say

| | IPC, all 13 rounds | FEWS NET, all 49 rounds | FEWS NET, Feb 2016 to Jun 2026 (30 rounds) |
| :- | -: | -: | -: |
| Phase 3+ | 88.2% (888 of 1,007) | 60.1% (2,327 of 3,869) | 85.0% |
| Phase 4+ | 25.3% (255) | 16.5% (640) | 25.1% (594 of 2,368) |
| Deteriorated | 21.7% (200 of 920) | 20.3% (770 of 3,788) | 19.9% (470 of 2,366) |
| Entered 4+, of at risk | 20.1% (135 of 673) | 9.6% (305 of 3,173) | 15.3% (275 of 1,792) |

1. **Phase 3+ is the normal state, not an event.** Since 2017 it covers 74-98% of county-rounds
   a year in FEWS NET and 77-97% in IPC. A model of it would mostly learn which counties are
   *not* in crisis. Not recommended.
2. **Phase 4+ (a level) is dominated by persistence.** Since 2016, 55.2% of counties in phase 4+
   are still there a round later (317 of 574), so "same as now" is hard to beat and says little
   about early warning.
3. **Deterioration by one phase or more** happens in about one county-round in five, but mixes
   very different moves (1 to 2 before 2014, 2 to 3, 3 to 4) and is strongly seasonal: since
   2016, 27.1% of county-rounds in February against 10.4% in October in FEWS NET.
4. **Entering phase 4+ is the rarer, actionable event.** Since February 2016, 275 county-rounds
   entered phase 4+ out of 1,792 at risk (15.3%). 266 of the 275 came from phase 3, so in practice
   it means "Crisis becomes Emergency". 75 of the 79 counties had at least one entry, so the events
   are spread out enough to hold out whole areas. Persistence can never predict it, so any skill a
   model has is visible.
5. **The season matters for every transition target.** Since 2016, FEWS NET's February and June
   rounds see most entries (17.3% and 16.8% of at-risk counties), October rounds fewer (11.6%):
   October follows the harvest. The round's month has to be a feature, and results reported by season.
6. **2011-2013 had no phase 4 at all** in FEWS NET; the first entries come with the civil war
   (April 2014). Training on 2011-2013 would teach the model a different regime.

## Which series to learn from

| | IPC (official) | FEWS NET |
| :- | :- | :- |
| Standing | the official, consensus classification | FEWS NET's own analysis on the IPC scale |
| County-level rounds | 13 (2017-2025) | 49 (2011-2026); 30 since Feb 2016 |
| Spacing | irregular: 4 to 26 months | 4 months since 2016 (one 12-month gap, 2024-2025) |
| Area phase | official to Oct 2022, derived after | published |
| Entries into 4+ | 135 | 305; 275 since Feb 2016 |

The two agree on the exact phase in 740 of 1,007 matched county-rounds (73.5%), on phase 3+
status in 91.5% and on phase 4+ status in 81.9%. Agreement is high since 2023 (92-95% same phase)
and lowest in September 2017, September 2018 and October 2022 (42-49%); in the first two IPC's
September analysis (lean season) is compared with FEWS NET's October round (after the harvest).

## Recommendation (adopted)

- **Target:** `entered_p4`: a county in phase 1-3 now is classified phase 4+ at the next round.
  Report `p4plus` at the next round as a secondary target, because it is what a map of the
  forecast would show and persistence is its natural baseline.
- **Labels:** FEWS NET current situation for training and testing (regular rounds, all counties,
  enough events). IPC as an external check: score the model's forecasts against the official
  IPC classification where an IPC analysis falls within two months of a FEWS NET round.
- **Horizon:** one round ahead, about 4 months: a forecast issued at round *t*, using only
  information available by then, for the phase at round *t+1*. Two rounds (8 months) is a
  possible second experiment, with more lead time and less skill.
- **Unit and window:** county x FEWS NET round, from February 2016 (regular 4-month rounds, the
  post-2013 conflict period). Flood extent exists only from 2019, so either run 2016 onward
  without flood extent as the main model and 2019 onward with it as a sensitivity check
  (recommended), or start in 2019 (218 entries in 20 rounds with a usable FEWS NET projection;
  222 in all rounds).
- **Benchmark to beat:** FEWS NET's own medium-term projection made at round *t* for round *t+1*.
  Since February 2016 it flagged 19.4% of at-risk county-rounds and caught 127 of 271 entries
  (recall 46.9%, precision 39.6%). A model that matches that from open data alone, at the same
  alert rate, would be a defensible result; one that adds to it would be a good one.

### Why not the other options

- `p3plus`: too common to be an event (85% of county-rounds since 2016).
- `p4plus` alone: half of it is persistence; useful as a secondary target, not the headline.
- `deteriorated`: mixes moves of different severity, and its seasonality would dominate.
- IPC labels alone: 12 transitions in 9 years at uneven gaps leave too few time points for a
  time-based test.
