# Boat Race Prediction

Fetches public boat race programs from `boatrace.jp`, predicts the most likely
1着 boat per race, and stores predictions alongside actual results so you can
review hit rate.

## Quick start

```bash
pip install -r requirements.txt
export BOATRACE_UA="your-app/0.1 (+contact: you@example.com)"
python3 scripts/fetch_and_predict.py --start 2026-04-25 --end 2026-05-01
python3 scripts/show_latest_predictions.py
```

`BOATRACE_UA` is required — set it to a string identifying your application
and a contact email so the source site can reach you if there is a problem.
The fetcher caches every page on disk under `data/cache/` and waits at least
`BOATRACE_INTERVAL` seconds (default `1.5`) between requests.

## Layout

```
boatrace/
  config.py      runtime config from environment
  fetcher.py     HTTP client with caching + rate limiting
  parser.py     HTML → RaceCard / Racer dataclasses
  predictor.py  heuristic baseline + sklearn logistic regression
  pipeline.py   fetch → parse → predict → store, per date
  storage.py    SQLite tables: race_cards, predictions, results
scripts/
  fetch_and_predict.py
  show_latest_predictions.py
tests/
  test_parser.py  offline smoke tests
```

## Predictor

The default `HeuristicPredictor` weights three signals: lane prior (lane 1
wins ~55% of races in JLC data), the racer's national win rate, and motor
win rate, then softmaxes over the 6 lanes. Once at least 80 labelled races
are stored, `LearnedPredictor` fits a multinomial logistic regression and
takes over automatically.

## Environment variables

| name                | required | default                | purpose                            |
| ------------------- | -------- | ---------------------- | ---------------------------------- |
| `BOATRACE_UA`       | yes      | —                      | User-Agent + contact for fetches   |
| `BOATRACE_DB`       | no       | `data/boatrace.sqlite` | SQLite database path               |
| `BOATRACE_CACHE`    | no       | `data/cache/`          | HTML cache directory               |
| `BOATRACE_INTERVAL` | no       | `1.5`                  | Min seconds between HTTP requests  |

## Notes

* Be polite to the source site: keep the request interval ≥ 1 second and
  re-use the cache when re-running the same date range.
* HTML markup at `boatrace.jp` is tolerant but may shift between page
  redesigns; the parser is defensive (skip on missing fields rather than
  raise) so a partial run still produces useful rows.
* This project is for personal research only. Predictions are not betting
  advice.
