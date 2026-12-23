"""Observed receiving opportunities for the existing matchup report."""
from . import data, grid


def packet(season, week, qb_override=None):
    plays = data.pbp(season)
    plays = plays[plays.week < week]
    targets = plays.loc[plays.pass_attempt.eq(1) & plays.receiver_player_id.notna()
                        & plays.two_point_attempt.eq(0) & plays.sack.eq(0)].copy()
    roster = data.roster(season)[["week", "team", "gsis_id", "position"]].drop_duplicates()
    targets = targets.merge(roster, how="left", left_on=["week", "posteam", "receiver_player_id"],
                            right_on=["week", "team", "gsis_id"], validate="many_to_one")
    targets["yards"] = targets.receiving_yards.where(targets.complete_pass.eq(1), 0)
    targets["explosive"] = targets.yards.ge(20)
    targets["zone"] = grid.zone_index(targets.pass_location.values, targets.air_yards.values)
    defenses = {}
    for defense, group in targets.groupby("defteam"):
        games = plays.loc[plays.defteam.eq(defense)].sort_values("week").game_id.drop_duplicates()
        windows = {}
        for label, size in (("season", len(games)), ("last7", 7), ("last5", 5), ("last3", 3)):
            sample = group[group.game_id.isin(games.tail(size))]
            rows = []
            for position, members in sample.groupby(sample.position.fillna("unknown")):
                n = len(members)
                yards = None if members.yards.isna().any() else float(members.yards.sum())
                rows.append(dict(position=position, targets=n, receptions=int(members.complete_pass.sum()),
                                 yards=yards, yards_per_target=yards/n if yards is not None else None,
                                 explosive=None if yards is None else int(members.explosive.sum()),
                                 receiving_td=int(members.pass_touchdown.sum())))
            windows[label] = dict(game_ids=games.tail(size).tolist(), positions=rows)
        defenses[defense] = windows
    games = {}
    for game in data.schedule_week(season, week).itertuples():
        offenses = {}
        for team in (game.home_team, game.away_team):
            qb = (qb_override or {}).get(team) or grid.expected_qb(season, team, week)
            sample = targets[targets.posteam.eq(team) & targets.passer_player_id.eq(qb)]
            windows = {}
            for label, rows in (("season", sample), ("last7", sample[sample.week.isin(data.last_n_weeks(season, team, week, 7))])):
                counts = rows.groupby(["receiver_player_id","zone"]).size()
                windows[label] = [dict(receiver=receiver, zone=grid.ZONES[int(zone)] if zone < grid.NZ else "unknown",
                                       targets=int(n)) for (receiver, zone), n in counts.items()]
            opponent = game.away_team if team == game.home_team else game.home_team
            conceded = targets[targets.defteam.eq(opponent)].groupby(["position", "zone"]).agg(
                targets=("game_id", "size"), yards=("yards", lambda values: values.sum(min_count=len(values))))
            intersections = []
            recent = sample[sample.week.isin(data.last_n_weeks(season, team, week, 7))]
            for (player, position, zone), opportunities in recent.groupby(["receiver_player_id", "position", "zone"]):
                if zone >= grid.NZ or (position, zone) not in conceded.index:
                    continue
                cell = conceded.loc[(position, zone)]
                intersections.append(dict(receiver=player, position=position, zone=grid.ZONES[int(zone)],
                                          qb_targets=len(opportunities), defense_targets=int(cell.targets),
                                          defense_ypt=float(cell.yards / cell.targets) if cell.yards == cell.yards else None))
            offenses[team] = dict(expected_qb=qb, observed_qb_receiver_targets=windows,
                                  opponent=opponent, observed_intersections=intersections)
        games[game.game_id] = offenses
    return dict(season=season, before_week=week, defenses=defenses, games=games,
                numerical_weight=0, projection_ready=False,
                limitations=["Position from same-week roster. Target destination from play-by-play.",
                             "Raw allowances. Alignment, routes and assignments require charting."])
