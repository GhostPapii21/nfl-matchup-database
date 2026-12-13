"""Sportsbook Slip Generator (research/shadow, refs NFL-106).

SHADOW ONLY. Rules here are NOT adopted. projection_ready stays false. No NFL cash recommendation:
NFL-49 and NFL-56 have not passed. Reads free odds already in the repo (pregame/direct_lines, written by the
existing cron); never calls the paid Odds API, never adds books, never changes REQUIRED_BOOKS.
"""
BANNER = ("SHADOW / RESEARCH ONLY - generator rules NOT adopted; projection_ready=false; "
          "no NFL cash until NFL-49 and NFL-56 pass; not a bet recommendation")
