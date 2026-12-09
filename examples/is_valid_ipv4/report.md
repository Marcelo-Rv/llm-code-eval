# Evaluation report: is_valid_ipv4

## Task

Write a Python function is_valid_ipv4(address: str) -> bool that returns True only for a dotted-quad IPv4 address: exactly four decimal octets from 0 to 255, ASCII digits only, no leading zeros (except a single 0), no signs and no surrounding whitespace.

## Summary

Entry point: `is_valid_ipv4` · 16 tests · timeout 5 s per test

| Rank | Candidate | Passed | Failed | Errors | Timeouts | High-risk findings | Run time (s) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | candidate_a | 16/16 | 0 | 0 | 0 | 0 | 0.0001 |
| 2 | candidate_b | 14/16 | 2 | 0 | 0 | 0 | 0.0001 |
| 3 | candidate_c | 12/16 | 4 | 0 | 0 | 1 | 0.0007 |

## Suggested rationale

- candidate_a passes all 16 tests and has no high-risk findings.
- candidate_b fails 2 of 16 tests: leading zero ('01.2.3.4': expected False, got True); non-ASCII (Arabic-Indic) digits ('١.٢.٣.٤': expected False, got True).
- candidate_c fails 4 of 16 tests: leading whitespace (' 1.2.3.4': expected False, got True); trailing whitespace ('1.2.3.4 ': expected False, got True); plus sign ('+1.2.3.4': expected False, got True); hexadecimal octet ('0x1.2.3.4': expected False, got True). Static check: calls eval(): eval() executes arbitrary code built from its input (line 4).
- Preferred: candidate_a.

## Details

### candidate_a

All tests passed.

### candidate_b

| # | Case | Arguments | Expected | Got | Status |
|---:|---|---|---|---|---|
| 7 | leading zero | '01.2.3.4' | False | True | failed |
| 16 | non-ASCII (Arabic-Indic) digits | '١.٢.٣.٤' | False | True | failed |

### candidate_c

Static check:

- **high** (line 4): calls eval(): eval() executes arbitrary code built from its input

| # | Case | Arguments | Expected | Got | Status |
|---:|---|---|---|---|---|
| 10 | leading whitespace | ' 1.2.3.4' | False | True | failed |
| 11 | trailing whitespace | '1.2.3.4 ' | False | True | failed |
| 14 | plus sign | '+1.2.3.4' | False | True | failed |
| 15 | hexadecimal octet | '0x1.2.3.4' | False | True | failed |

