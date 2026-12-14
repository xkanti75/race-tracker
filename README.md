# Race Tracker

## Project overview

Race Tracker is a personal running race log and event advisor. It reads your past results and a list of upcoming races from CSV files, then shows your personal records (PRs), tracks your progress and suggests races that fit your goals.

It runs on your own computer and is designed for one runner. Suggestions and insights come from simple rules, so it works without any accounts. If you add an API key for Claude, OpenAI or Grok, two optional buttons give you AI analysis and advice as well. The repo includes made-up sample data, so every page has something to show on first run.

Built with Python 3.12, [Streamlit](https://streamlit.io/), pandas, NumPy and Plotly, and managed with [uv](https://docs.astral.sh/uv/).

## Features

**PR Board**
- Your best time at 5K, 10K, half marathon and marathon, with pace, PR age, improvement and gap to goal
- A highlight on your oldest PR
- Totals for races, miles and PRs this year, plus your next booked race
- A race history table you can filter by distance and year

**Progress**
- Pace over time for each distance, with PRs labeled
- Short written insights about your pace and slowest course type
- Average pace by course type, and pace compared with race-day temperature

**Upcoming Events**
- Up to three suggested races, each with the reasons it was picked and a predicted finish time (Riegel's formula)
- Filters for distance, months ahead, entry fee, open registration and preferred states
- A table of all matching events with colored status labels

**Profile**
- A form for your details, goals, race preferences and pace units (miles or kilometers)
- Your age group, BMI and heart rate zones, calculated for you

**AI (optional)**
- **Analyze my races**, on the Race Analysis page, looks for patterns in your results and race notes. The page is grayed out in the menu until you add an API key
- **Get AI advice**, on the Upcoming Events page, compares your best-matching events and explains the trade-offs
- The app does the calculations and filtering, and the AI can recommend only events from your list

**Data checks**
- Rows with problems are skipped, and the app names the file, the row and the problem
- Exact duplicate rows are dropped and counted

## Folder structure

```text
race-tracker/
├── app.py                   # Entry point: navigation and sidebar
├── views/                   # One file per page
│   ├── pr_board.py
│   ├── progress.py
│   ├── analysis.py
│   ├── upcoming.py
│   └── profile.py
├── race_tracker/            # App logic
│   ├── config.py            # Distances, allowed values and file paths
│   ├── data_loader.py       # CSV loading and validation
│   ├── profile.py           # Profile storage, validation and computed values
│   ├── metrics.py           # PRs, predictions and insights
│   ├── suggestions.py       # Event filters and scoring
│   ├── ai.py                # Optional AI analysis and advice
│   ├── ai_providers.py      # Claude, OpenAI and Grok connections
│   ├── charts.py            # Plotly charts
│   ├── formatting.py        # Time, pace and date formatting
│   └── ui.py                # Shared Streamlit helpers
├── data/                    # Sample data
│   ├── my_races.csv
│   ├── upcoming_events.csv
│   └── profile.json
├── tests/                   # Tests for the app logic
├── .env.example             # Template for your .env file
├── .streamlit/config.toml   # Theme and Streamlit settings
├── pyproject.toml           # Project settings and dependencies
└── uv.lock                  # Exact dependency versions
```

## CSV and profile formats

Both CSV files need every column shown in their header row. Put double quotes around any text that contains a comma.

These values are accepted in either file, in upper or lower case:

- **distance:** `5K`, `10K`, `Half Marathon`, `Marathon`
- **course_type:** `Flat`, `Rolling`, `Hilly`, `Net downhill`, `Trail`

### `data/my_races.csv`

Your past results.

```csv
date,race_name,distance,location,finish_time,overall_place,age_group_place,weather,temp_f,course_type,notes
2026-04-19,Tulip Town 5K,5K,Oakland CA,23:50,41,5,Cool,50,Flat,"Five years after my first race, almost five minutes faster."
2026-10-11,Autumn Gold Half Marathon,Half Marathon,Truckee CA,1:51:00,,,Cool,,Net downhill,Perfect weather and a fast course.
```

| Column | Format |
| --- | --- |
| `date` | `YYYY-MM-DD`, not in the future |
| `finish_time` | `h:mm:ss` or `mm:ss` |
| `overall_place`, `age_group_place` | Whole numbers, can be blank |
| `temp_f` | Degrees Fahrenheit, can be blank |
| `location`, `weather`, `notes` | Any text, can be blank |

Finish times faster than 4:00 or slower than 30:00 per mile are treated as typos and skipped.

### `data/upcoming_events.csv`

Races you might enter.

```csv
event_name,date,distance,city,state,registration_deadline,price,course_type,elevation_gain_ft,registration_status,registered,url,description
Delta Breeze 10K,2027-02-21,10K,Stockton,CA,2027-02-12,58,Flat,30,Open,No,https://example.com/events/delta-breeze-10k,Straight farm roads with almost no turns.
```

| Column | Format |
| --- | --- |
| `date`, `registration_deadline` | `YYYY-MM-DD` |
| `state` | Two-letter code or full name |
| `price` | US dollars, can be blank |
| `elevation_gain_ft` | Feet, can be blank |
| `registration_status` | `Open`, `Closing soon`, `Waitlist` or `Closed` |
| `registered` | `Yes` if you have signed up, otherwise `No` |
| `url` | Starts with `http://` or `https://` |

### `data/profile.json`

The easiest way to change this file is the Profile page. If it is missing, the app creates a blank one.

```json
{
  "name": "Alex Rivera",
  "date_of_birth": "1986-06-14",
  "sex": "Male",
  "height_ft": 5,
  "height_in": 10,
  "weight_lb": 168,
  "resting_hr": 56,
  "max_hr": null,
  "weekly_mileage": 20,
  "units": "miles",
  "preferred_distances": ["10K", "Half Marathon"],
  "preferred_states": ["CA", "OR"],
  "max_entry_fee": 150,
  "goal_times": {
    "5K": "0:23:00",
    "10K": "0:48:30",
    "Half Marathon": "1:48:00",
    "Marathon": "3:50:00"
  }
}
```

- `sex` is `Female`, `Male`, `Non-binary` or `Prefer not to say`. It is used only for age-group labels.
- `units` is `miles` or `kilometers`.
- `goal_times` use `h:mm:ss`. Use `null` for a distance with no goal.
- `max_hr` set to `null` means 220 minus your age.
- `max_entry_fee` set to `null` means no limit.

## Setup

1. [Install uv](https://docs.astral.sh/uv/getting-started/installation/). It also downloads Python 3.12 if you don't have it.
2. Get the code and install the dependencies:

   ```bash
   git clone https://github.com/xkanti75/race-tracker.git
   cd race-tracker
   uv sync
   ```

## Environment variables

All of these are optional. Without an API key, the Race Analysis page is grayed out in the menu and the AI advice button is turned off.

| Variable | Purpose | Default |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | Uses Claude for the AI buttons | None |
| `OPENAI_API_KEY` | Uses OpenAI for the AI buttons | None |
| `XAI_API_KEY` | Uses Grok for the AI buttons | None |
| `CLAUDE_MODEL`, `OPENAI_MODEL`, `GROK_MODEL` | Model for each service | See [Choose a model](#choose-a-model) |
| `RACE_TRACKER_DATA_DIR` | Folder holding the two CSV files and `profile.json` | `data/` in this project |

To set them, copy the template and edit the new `.env` file:

```bash
cp .env.example .env
```

Git ignores `.env`, so your keys stay out of the repo. Restart the app after changing `RACE_TRACKER_DATA_DIR`.

### Choose an AI service

Fill in one key in `.env`:

| Service | Line in `.env` | Create a key |
| --- | --- | --- |
| Claude | `ANTHROPIC_API_KEY=your-key` | [platform.claude.com](https://platform.claude.com/keys/api-keys) |
| OpenAI | `OPENAI_API_KEY=your-key` | [platform.openai.com](https://platform.openai.com/api-keys) |
| Grok | `XAI_API_KEY=your-key` | [console.x.ai](https://console.x.ai) |

API use is normally billed separately from a Claude, ChatGPT or Grok subscription.

If more than one key is filled in, the app uses the first one in the file. To switch, move the one you want to the top, or put `#` in front of the others, then reload the page. The text under each AI button shows which service and model it will use.

Keys set in your terminal are used only if `.env` has none. For every other variable, the terminal value is used first.

### Choose a model

Leave the model lines in `.env` blank to use the defaults, which are medium-cost models. To choose another, put its name on the line for your service, for example `CLAUDE_MODEL=claude-opus-5-5`.

| Service | Setting | Default | Other options |
| --- | --- | --- | --- |
| Claude | `CLAUDE_MODEL` | `claude-sonnet-5-5` | `claude-opus-5-5` (most capable), `claude-haiku-5-5` (cheapest) |
| OpenAI | `OPENAI_MODEL` | `gpt-6.1-terra` | `gpt-6.3-astra` (most capable), `gpt-6.2-sol` (everyday), `gpt-6-luna` (cheapest) |
| Grok | `GROK_MODEL` | `grok-4.7` | `grok-4.6` (previous version) |

Other model names from the same service may work too, if they support structured outputs. If your account cannot use a model, the app tells you.

### What the AI buttons send

Nothing is sent until you click a button. Each click is one request, and the answer is kept until you reload the browser page.

| Button | Sent to the AI service |
| --- | --- |
| Analyze my races | The races for the distances you choose, including your notes, plus your age, weekly mileage and goal times |
| Get AI advice | Up to eight matching events and your PRs at those distances, plus your age, weekly mileage, goal times, and preferred distances and states |

Your name, date of birth, sex, height, weight and heart rate are never sent.

## Run the app

```bash
uv run streamlit run app.py
```

The app opens at <http://localhost:8501>. If Streamlit asks for an email address the first time, press Enter to skip it. Press Ctrl+C in the terminal to stop the app.

After editing a CSV file, choose **Reload data** in the sidebar.

To run the tests, which never call a real AI service:

```bash
uv run pytest
```
