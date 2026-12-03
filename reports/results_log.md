# Results log

## 3 Dec 2026: daily data
- Built `daily.parquet`: Nifty 8,856 days (3 Jul 1990 to 3 Dec 2026), Bank Nifty 6,694 (from 3 Jan 2000), India VIX 4,402 (from 2 Mar 2009).
- Every Nifty trading day since those start dates has a Bank Nifty and a VIX row.
- NSE against Kaggle, 2015: the older set has no differences above 0.05%. The newer set has wrong closes on 1 Nifty, 4 Bank Nifty and 4 VIX days.
- NSE against the newer set, 1 Jan to 19 May 2026: no close differs by more than 0.05%.
- Tests: 8 passed.
