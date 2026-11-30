"""
FPL Weekly Brief v4 — full automation (team 1265481, league 1006079)
Paste this ENTIRE file into one Colab cell and run.
Pulls: all players (6-GW fixture lookahead), YOUR actual squad/bank/chips
from the API (no manual squad list), and every mini-league rival's picks,
captain and chips. Auto-downloads two CSVs — upload both to the chat.
"""

import csv
import datetime
import requests

BASE = "https://fantasy.premierleague.com/api/"
ENTRY_ID = 1265481        # Tottenham For Life
LEAGUE_ID = 1006079       # It's coming HOME... mostly
LOOKAHEAD = 6             # fixtures ahead to show

POSITIONS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}


def get(endpoint):
    r = requests.get(BASE + endpoint, timeout=30,
                     headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    return r.json()


def main():
    data = get("bootstrap-static/")
    fixtures = get("fixtures/?future=1")
    teams = {t["id"]: t["short_name"] for t in data["teams"]}
    el = {p["id"]: p for p in data["elements"]}

    gw_now = next((e["id"] for e in data["events"] if e["is_current"]), None)
    gw_next = next((e["id"] for e in data["events"] if e["is_next"]), None)
    deadline = next((e["deadline_time"] for e in data["events"]
                     if e["is_next"]), "?")
    today = datetime.date.today().isoformat()

    # ---- fixtures per team, next N ----
    upcoming = {tid: [] for tid in teams}
    for f in sorted(fixtures, key=lambda x: (x["event"] or 99)):
        h, a = f["team_h"], f["team_a"]
        if len(upcoming[h]) < LOOKAHEAD:
            upcoming[h].append(
                f"GW{f['event']}:{teams[a]}(H){f['team_h_difficulty']}")
        if len(upcoming[a]) < LOOKAHEAD:
            upcoming[a].append(
                f"GW{f['event']}:{teams[h]}(A){f['team_a_difficulty']}")
    fix_str = {tid: " | ".join(fx) or "none" for tid, fx in upcoming.items()}

    # ---- my squad straight from the API ----
    my_picks = get(f"entry/{ENTRY_ID}/event/{gw_now}/picks/")
    my_ids = {p["element"] for p in my_picks["picks"]}
    eh = my_picks.get("entry_history", {})
    my_hist = get(f"entry/{ENTRY_ID}/history/")
    my_chips = ", ".join(
        f"{c['name']}@GW{c['event']}" for c in my_hist.get("chips", []))

    # ---- league: every manager's picks, captain, chips ----
    standings = get(f"leagues-classic/{LEAGUE_ID}/standings/")
    league_rows = []
    for r in standings["standings"]["results"]:
        eid = r["entry"]
        try:
            pk = get(f"entry/{eid}/event/{gw_now}/picks/")
            hist = get(f"entry/{eid}/history/")
        except Exception as ex:
            print(f"skip {r['entry_name']}: {ex}")
            continue
        chips = ", ".join(
            f"{c['name']}@GW{c['event']}" for c in hist.get("chips", []))
        ehr = pk.get("entry_history", {})
        for p in pk["picks"]:
            pl = el[p["element"]]
            league_rows.append({
                "rank": r["rank"],
                "manager": r["player_name"],
                "team_name": r["entry_name"],
                "total": r["total"],
                "gw_pts": r["event_total"],
                "chips_used": chips,
                "bank": ehr.get("bank", 0) / 10,
                "squad_value": ehr.get("value", 0) / 10,
                "gw_transfers": ehr.get("event_transfers", 0),
                "gw_hit_cost": ehr.get("event_transfers_cost", 0),
                "active_chip": pk.get("active_chip") or "",
                "player": pl["web_name"],
                "pl_team": teams[pl["team"]],
                "pos": POSITIONS.get(pl["element_type"], "?"),
                "role": ("C" if p["is_captain"] else
                         "V" if p["is_vice_captain"] else ""),
                "benched": "BENCH" if p["position"] > 11 else "",
                "mult": p["multiplier"],
            })

    f1 = f"fpl_league_{today}.csv"
    with open(f1, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=league_rows[0].keys())
        w.writeheader()
        w.writerows(league_rows)

    # ---- all-player brief, ownership auto-derived ----
    rows = []
    for p in data["elements"]:
        price = p["now_cost"] / 10
        rows.append({
            "player": p["web_name"],
            "team": teams[p["team"]],
            "pos": POSITIONS.get(p["element_type"], "?"),
            "price": price,
            "owned": "YES" if p["id"] in my_ids else "",
            "status": p["status"],
            "chance_%": p["chance_of_playing_next_round"],
            "news": (p["news"] or "")[:60],
            "form": p["form"],
            "total_pts": p["total_points"],
            "ppm": round(p["total_points"] / price, 1) if price else 0,
            "minutes": p["minutes"],
            "starts": p["starts"],
            "xGI": p["expected_goal_involvements"],
            "own_%": p["selected_by_percent"],
            "tx_in_wk": p["transfers_in_event"],
            "tx_out_wk": p["transfers_out_event"],
            f"next_{LOOKAHEAD}_fixtures": fix_str[p["team"]],
        })
    rows.sort(key=lambda r: (r["owned"] != "YES",
                             -(float(r["form"] or 0) * r["ppm"])))

    f2 = f"fpl_brief_{today}.csv"
    with open(f2, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    print(f"GW{gw_now} current; GW{gw_next} deadline {deadline}")
    print(f"My bank £{eh.get('bank', 0) / 10}m | squad value "
          f"£{eh.get('value', 0) / 10}m | chips used: {my_chips}")
    print(f"Wrote {f1} ({len(league_rows)} rows) and {f2} ({len(rows)} rows)")

    try:
        from google.colab import files
        files.download(f1)
        files.download(f2)
    except ImportError:
        print("Not in Colab — files saved to the working folder.")


if __name__ == "__main__":
    main()
