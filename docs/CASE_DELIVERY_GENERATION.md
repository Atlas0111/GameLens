# Private candidate case delivery

After the existing final design CI evidence has been collected and validated, run:

```sh
python scripts/generate_case_delivery.py
```

The generator writes five files per case (40 total) to ignored `build/case_delivery/C01` through `C08`: executive_summary.md, results.json, figures.json, decision_memo.md and reproduction.md. Figures contain structured, source-linked data rather than rendered charts. SQL and Python remain in the tracked case directories. Output is deterministic and bound to the evidence and analysis source hashes. Existing identical output is accepted; stale or altered output is rejected.

CI renders and verifies the packages in a temporary directory, then retains only a small manifest digest and counts in the existing evidence JSON. No new upload, dependency or simulation. Do not copy these private synthetic fixture results into the public site. Generated candidate packages do not satisfy full analytical acceptance, causal inference, advanced models or formal freeze gates.
