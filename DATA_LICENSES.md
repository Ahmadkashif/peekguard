# Data licences

## ASOS Digital Experiments Dataset

- **By:** C. H. Bryan Liu, Ângelo Cardoso, Paul Couturier and Emma J. McCoy, "Datasets for Online Controlled Experiments", 2021, https://arxiv.org/abs/2111.10198
- **From:** https://osf.io/64jsb/ (file `asos_digital_experiments_dataset.csv`, 2,737,991 bytes, SHA-256 `aa0cc3f8304fac545f232ec0bc363373f932919f6e72e28908958bc10651ce22`)
- **Fetched:** 2026-12-31, through OSF's public API
- **Licence, as named on the OSF project page:** "CC-By Attribution 4.0 International" (https://creativecommons.org/licenses/by/4.0/)
- **In this repo:** yes, whole, as `src/peekguard/asos.csv.gz`. The only change is the compression. When the tool reads it, it leaves out 779 rows with a missing variance and 8 rows with no variance at all.
- **What is in it:** 24,153 rows of totals and averages for 78 experiments. No data about single people.
- `demo/index.html` holds results worked out from it, rounded.

Everything called synthetic or simulated is made by the code here.
