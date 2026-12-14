# Race Tracker

A personal running race log and event advisor, built with Streamlit, pandas and Plotly.

## Run it

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run streamlit run app.py
```

## Use your own data

The app starts with sample data. Edit these files, then choose **Reload data** in the sidebar.

| File | Contents |
| --- | --- |
| `data/my_races.csv` | Your past results |
| `data/upcoming_events.csv` | Future races. Set `registered` to `Yes` for ones you have entered |
| `data/profile.json` | Your profile. Edit it on the Profile page |

- Dates use `YYYY-MM-DD`. Finish times use `h:mm:ss` or `mm:ss`.
- Put double quotes around any text that contains a comma.
- Rows with problems are skipped, and the app tells you which row and why.

To keep your data elsewhere, set the `RACE_TRACKER_DATA_DIR` environment variable to that folder.

## Code layout

| Path | Purpose |
| --- | --- |
| `app.py` | Navigation and sidebar |
| `views/` | One file per page |
| `race_tracker/data_loader.py` | CSV loading and validation |
| `race_tracker/profile.py` | Profile storage, validation and computed values |
| `race_tracker/metrics.py` | PRs, predictions and insights |
| `race_tracker/suggestions.py` | Event filters and scoring |
| `race_tracker/charts.py` | Plotly figures |

Run the tests with `uv run pytest`.
