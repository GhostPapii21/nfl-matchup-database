from phase15 import official_inactives as oi


# Minimal structural reproduction of the Eagles' official Dec. 19 article.
ARTICLE = """
<p>QB Cole Payton is inactive as the emergency third quarterback, with Tanner McKee
available as backup to Joe Milton.</p>
<h3>Here is the full list of the Eagles’ inactives:</h3>
<p>CB Riq Woolen | 2</p>
<p>CB Kelee Ringo | 7</p>
<p>QB Cole Payton (3rd QB) | 18</p>
<p>T Ajani Cornelius | 74</p>
<script>var advertisement = true;</script>
<p>WR Darius Cooper | 80</p>
<p>TE Dallas Goedert | 88</p>
<h3>Here is the full list of the Seahawks' inactives:</h3>
<p>S Ty Okada | 39</p>
"""
EXPECTED = ["Riq Woolen", "Kelee Ringo", "Cole Payton", "Ajani Cornelius", "Darius Cooper", "Dallas Goedert"]


def test_explicit_eagles_section_excludes_active_quarterbacks_and_other_team():
    direct = oi.parse_inactives(ARTICLE, "EAGLES")
    assert [p["name"] for p in direct] == EXPECTED
    assert direct[2]["note"] == "3rd QB"
    fallback, method = oi.parse_roster_checked(ARTICLE, "Philadelphia Eagles", EXPECTED + ["Joe Milton", "Tanner McKee"])
    assert fallback == direct
    assert method == "explicit club full inactives list"


def test_truncated_explicit_section_does_not_fall_back_to_qb_commentary():
    malformed = ARTICLE.replace("<p>CB Riq Woolen | 2</p>", "<p>unreadable</p>")
    assert oi.parse_inactives(malformed, "EAGLES") == []
    assert oi.parse_roster_checked(malformed, "Philadelphia Eagles", EXPECTED + ["Joe Milton", "Tanner McKee"]) == ([], "")
