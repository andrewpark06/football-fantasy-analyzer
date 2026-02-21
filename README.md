# 🏈 Fantasy Football Trade Analyzer

Analyze fantasy football trades using live player stats pulled directly from ESPN's Fantasy API. Get instant **fair/unfavorable/favorable** verdicts based on average points, projected points, and injury status.

---

## Features

- 📊 Pulls live player data from ESPN Fantasy Football API
- 🧮 Calculates composite **trade value scores** per player
- ⚖️ Compares two trade packages and delivers a clear verdict
- 🤕 Accounts for injury status (Questionable, Doubtful, Out)
- 🔒 Supports both **public** and **private** ESPN leagues (via cookie auth)
- 🖥️ Offline demo mode with sample player data

---

## Quickstart

### 1. Clone the repo
```bash
git clone https://github.com/YOUR_USERNAME/fantasy-trade-analyzer.git
cd fantasy-trade-analyzer
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the demo (no ESPN account needed)
```bash
python src/trade_analyzer.py
```

---

## Using with Your ESPN League

### Public Leagues
Just pass your league ID and year:
```python
run_with_espn(league_id=123456789, year=2024)
```

### Private Leagues
You'll need two cookies from your ESPN session: `espn_s2` and `SWID`.

**How to get them:**
1. Log into [ESPN Fantasy](https://fantasy.espn.com) in your browser
2. Open DevTools → Application tab → Cookies
3. Copy the values for `espn_s2` and `SWID`

```python
run_with_espn(
    league_id=123456789,
    year=2024,
    espn_s2="AEB...",
    swid="{A1B2-C3D4-...}"
)
```

> ⚠️ **Never commit your cookies to GitHub.** Use environment variables or a `.env` file (see below).

---

## Environment Variables (Recommended)

Create a `.env` file in the project root:
```
ESPN_LEAGUE_ID=123456789
ESPN_YEAR=2024
ESPN_S2=your_espn_s2_value
ESPN_SWID={your_swid_value}
```

Install `python-dotenv`:
```bash
pip install python-dotenv
```

Then load in your script:
```python
from dotenv import load_dotenv
import os
load_dotenv()
run_with_espn(
    league_id=int(os.getenv("ESPN_LEAGUE_ID")),
    espn_s2=os.getenv("ESPN_S2"),
    swid=os.getenv("ESPN_SWID"),
)
```

---

## Trade Value Formula

```
Trade Value = (avg_points × 0.6 + projected_points × 0.4) × health_multiplier
```

| Status      | Multiplier |
|-------------|-----------|
| Active      | 1.00      |
| Questionable| 0.85      |
| Doubtful    | 0.60      |
| Out / IR    | 0.30      |

---

## Project Structure

```
fantasy-trade-analyzer/
├── src/
│   └── trade_analyzer.py   # Core analyzer + ESPN client
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Contributing

Pull requests are welcome! Open an issue first to discuss major changes.

---

## License

MIT
