"""
Fantasy Football Trade Analyzer
Fetches player stats from ESPN Fantasy API and evaluates trade fairness.
"""

import requests
import json
from dataclasses import dataclass, field
from typing import List, Dict, Optional


# ─────────────────────────────────────────────
# Data Models
# ─────────────────────────────────────────────

@dataclass
class Player:
    name: str
    position: str
    team: str
    avg_points: float
    projected_points: float
    injury_status: str = "ACTIVE"
    ownership_pct: float = 0.0
    
    @property
    def trade_value(self) -> float:
        """
        Composite trade value score (0–100 scale).
        Weights: 60% avg points, 30% projected points, 10% health bonus.
        """
        health_multiplier = {
            "ACTIVE": 1.0,
            "QUESTIONABLE": 0.85,
            "DOUBTFUL": 0.6,
            "OUT": 0.3,
        }.get(self.injury_status.upper(), 1.0)

        base = (self.avg_points * 0.6 + self.projected_points * 0.4)
        return round(base * health_multiplier, 2)


@dataclass
class TradePackage:
    team_name: str
    players: List[Player] = field(default_factory=list)

    @property
    def total_value(self) -> float:
        return round(sum(p.trade_value for p in self.players), 2)

    def summary(self) -> str:
        lines = [f"  📋 {self.team_name}"]
        for p in self.players:
            lines.append(
                f"    • {p.name} ({p.position}, {p.team}) — "
                f"Avg: {p.avg_points} pts | Proj: {p.projected_points} pts | "
                f"Value: {p.trade_value} | Status: {p.injury_status}"
            )
        lines.append(f"    Total Trade Value: {self.total_value}")
        return "\n".join(lines)


# ─────────────────────────────────────────────
# ESPN API Client
# ─────────────────────────────────────────────

class ESPNClient:
    """
    Thin wrapper around ESPN's public Fantasy Football API.
    Works for PUBLIC leagues. Private leagues require cookie auth (see README).
    """

    BASE_URL = "https://fantasy.espn.com/apis/v3/games/ffl/seasons/{year}/segments/0/leagues/{league_id}"

    def __init__(self, league_id: int, year: int = 2024,
                 espn_s2: Optional[str] = None, swid: Optional[str] = None):
        self.league_id = league_id
        self.year = year
        self.base = self.BASE_URL.format(year=year, league_id=league_id)
        self.cookies = {}
        if espn_s2 and swid:
            self.cookies = {"espn_s2": espn_s2, "SWID": swid}

    def _get(self, endpoint: str, params: dict = None) -> dict:
        url = f"{self.base}{endpoint}"
        resp = requests.get(url, params=params, cookies=self.cookies, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_players(self, scoring_period: int = 1) -> List[Player]:
        """Fetch top players with stats for a given scoring period."""
        params = {
            "view": "kona_player_info",
            "scoringPeriodId": scoring_period,
        }
        # ESPN uses a special filter header for player fetch
        filter_json = {
            "players": {
                "filterSlotIds": {"value": [0, 2, 4, 6, 17, 16]},
                "filterStatsForCurrentSeasonScoringPeriodId": {"value": [scoring_period]},
                "sortPercOwned": {"sortPriority": 1, "sortAsc": False},
                "limit": 50,
                "offset": 0,
                "filterRanksForScoringPeriodIds": {"value": [scoring_period]},
                "filterRanksForRankTypes": {"value": ["PPR"]},
            }
        }
        headers = {"x-fantasy-filter": json.dumps(filter_json)}
        url = f"{self.base}/players"
        resp = requests.get(url, params=params, headers=headers,
                            cookies=self.cookies, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return self._parse_players(data, scoring_period)

    def _parse_players(self, data: dict, scoring_period: int) -> List[Player]:
        players = []
        pos_map = {1: "QB", 2: "RB", 4: "WR", 8: "TE", 16: "D/ST", 17: "K"}
        status_map = {
            "ACTIVE": "ACTIVE", "QUESTIONABLE": "QUESTIONABLE",
            "DOUBTFUL": "DOUBTFUL", "OUT": "OUT", "IR": "OUT",
        }
        for entry in data.get("players", []):
            info = entry.get("onTeamId", 0)
            p = entry.get("playerPoolEntry", {})
            player_info = p.get("player", {})
            name = player_info.get("fullName", "Unknown")
            pos_id = player_info.get("defaultPositionId", 0)
            position = pos_map.get(pos_id, "FLEX")
            pro_team = player_info.get("proTeamId", 0)
            injury_raw = p.get("injuryStatus", "ACTIVE")
            injury = status_map.get(injury_raw, "ACTIVE")
            ownership = p.get("percentOwned", 0.0)

            # Pull avg and projected stats
            stats = p.get("player", {}).get("stats", [])
            avg_pts, proj_pts = 0.0, 0.0
            for s in stats:
                if s.get("scoringPeriodId") == scoring_period:
                    if s.get("statSourceId") == 0:
                        avg_pts = round(s.get("appliedTotal", 0.0), 2)
                    elif s.get("statSourceId") == 1:
                        proj_pts = round(s.get("appliedTotal", 0.0), 2)

            players.append(Player(
                name=name, position=position, team=str(pro_team),
                avg_points=avg_pts, projected_points=proj_pts,
                injury_status=injury, ownership_pct=ownership,
            ))
        return players


# ─────────────────────────────────────────────
# Trade Analyzer
# ─────────────────────────────────────────────

class TradeAnalyzer:
    def __init__(self, client: Optional[ESPNClient] = None):
        self.client = client

    def analyze(self, package_a: TradePackage, package_b: TradePackage) -> str:
        diff = package_a.total_value - package_b.total_value
        pct_diff = (abs(diff) / max(package_b.total_value, 0.01)) * 100

        lines = [
            "=" * 55,
            "        ⚡ FANTASY TRADE ANALYZER REPORT ⚡",
            "=" * 55,
            "\nSide A (Giving):",
            package_a.summary(),
            "\nSide B (Receiving):",
            package_b.summary(),
            "\n" + "─" * 55,
        ]

        if abs(diff) < 2:
            verdict = "✅ FAIR TRADE — Values are essentially equal."
        elif diff > 0:
            verdict = (
                f"⚠️  UNFAVORABLE for {package_a.team_name} — "
                f"You're giving {abs(diff):.1f} pts of value more ({pct_diff:.1f}% overpay)."
            )
        else:
            verdict = (
                f"✅ FAVORABLE for {package_a.team_name} — "
                f"You're gaining {abs(diff):.1f} pts of value ({pct_diff:.1f}% win)."
            )

        lines.append(f"\nVerdict: {verdict}")
        lines.append(
            f"\nValue Gap: {abs(diff):.2f} pts | "
            f"Side A: {package_a.total_value} | Side B: {package_b.total_value}"
        )
        lines.append("=" * 55)
        return "\n".join(lines)

    def find_player(self, name: str, players: List[Player]) -> Optional[Player]:
        name_lower = name.lower()
        for p in players:
            if name_lower in p.name.lower():
                return p
        return None


# ─────────────────────────────────────────────
# CLI Demo
# ─────────────────────────────────────────────

def demo_without_api():
    """Run a demo trade analysis using hardcoded sample data."""
    sample_players = [
        Player("Patrick Mahomes", "QB", "KC", avg_points=28.4, projected_points=27.1),
        Player("Justin Jefferson", "WR", "MIN", avg_points=22.1, projected_points=21.5),
        Player("Christian McCaffrey", "RB", "SF", avg_points=29.3, projected_points=28.0),
        Player("Davante Adams", "WR", "LV", avg_points=16.8, projected_points=15.2, injury_status="QUESTIONABLE"),
        Player("Travis Kelce", "TE", "KC", avg_points=17.5, projected_points=16.9),
        Player("Tyreek Hill", "WR", "MIA", avg_points=20.3, projected_points=19.8),
    ]

    analyzer = TradeAnalyzer()

    # Trade: Mahomes + Adams  ↔  CMC
    team_a = TradePackage("Team Alpha", [sample_players[0], sample_players[3]])
    team_b = TradePackage("Team Beta",  [sample_players[2]])

    print(analyzer.analyze(team_a, team_b))


def run_with_espn(league_id: int, year: int = 2024,
                  espn_s2: str = None, swid: str = None):
    """Fetch live ESPN data and analyze a trade interactively."""
    client = ESPNClient(league_id, year, espn_s2, swid)
    analyzer = TradeAnalyzer(client)

    print("Fetching players from ESPN...")
    players = client.get_players()
    print(f"Loaded {len(players)} players.\n")

    print("Available players:")
    for i, p in enumerate(players[:20]):
        print(f"  [{i}] {p.name} ({p.position}) — Value: {p.trade_value}")

    # Example trade using loaded players
    if len(players) >= 4:
        team_a = TradePackage("Your Team",  players[:2])
        team_b = TradePackage("Their Team", players[2:4])
        analyzer_result = analyzer.analyze(team_a, team_b)
        print(analyzer_result)


if __name__ == "__main__":
    # ── Option 1: Run offline demo ──
    demo_without_api()

    # ── Option 2: Connect to a real ESPN league ──
    # Uncomment and fill in your league details:
    # run_with_espn(
    #     league_id=YOUR_LEAGUE_ID,
    #     year=2024,
    #     espn_s2="your_espn_s2_cookie",   # Only needed for private leagues
    #     swid="{your_swid_cookie}",        # Only needed for private leagues
    # )
