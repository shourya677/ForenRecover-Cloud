# Recovery Performance Metrics

## 1. Measurement Definitions

Recovery point age is the elapsed time between
the backup snapshot and simulated incident.

Nominal RTO is the measured interval between incident
occurrence and verified restoration completion.

These are achieved laboratory measurements, not
predefined contractual recovery objectives.

## 2. Per-Drill Measurements

| Drill | Recovery point age (s) | Nominal RTO (s) |
|---|---:|---:|
| DRILL-001 | 313.949643 | 705.782330 |
| DRILL-002 | 2.111773 | 702.789447 |
| DRILL-003 | 2.331821 | 698.878921 |

## 3. Aggregate Performance

| Metric | Average duration (seconds) |
|---|---:|
| Recovery point age | 106.131079 |
| Nominal RTO | 702.483566 |
| Restore and verification | 0.817837 |
| Guest recovery workflow | 1.760633 |

## 4. Recovery Success Rate

Recovery success rate = verified restored files /
expected files x 100.

Recorded result = 100 / 100 x 100 = 100 percent.

## 5. Timing Interpretation

Nominal RTO includes operator and laboratory workflow
delays. It must not be confused with Restic restoration
execution time.

DRILL-001 reused an existing snapshot after an interrupted
preparation attempt. Its recovery point age is consequently
higher than the other experiments.

Cross-system clock uncertainty prevents treating nominal
RTO as a precisely synchronized benchmark.

Recovery point age does not demonstrate that an equivalent
amount of business data was actually lost.

## 6. Benchmark Limitations

- Three experiments only.
- Small synthetic file workload.
- Single host and guest configuration.
- Operator-transcribed guest measurements.
- Cross-system clock uncertainty.
- No enterprise-scale throughput benchmark.
- No predefined RPO or RTO compliance threshold.
