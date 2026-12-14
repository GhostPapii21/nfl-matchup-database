# NFL 2026 Week 14: Sunday game highlights (Dec 13, 2026)

Research only. Not validated. Not betting advice.

> **For AI readers (and anyone who cannot play video):** an AI cannot watch a video from a link, so each video's content is written out in text.
> - **Video metadata:** video_id, title, channel, duration, publish date, watch URL, thumbnail URL and YouTube oEmbed data are in each game file under "Video details (for AI readers)", and in [highlights.json](highlights.json) under `games[].video`.
> - **Transcript:** the timestamped caption transcript is in each game file under "Transcript", and in `games[].video.transcript.segments` in highlights.json. Each transcript names its source and whether the captions are manual or automatic. All 13 game highlight videos have the NFL channel's manual English (CC1) captions, not automatic ones.
> - **What's in this video:** each game file has a "What's in this video" table (also `games[].whats_in_video`) that lines up the play-by-play scoring plays, explosive plays and turnovers with the caption moment that describes each one. It is marked "matched from pbp/transcript, not watched".
> - The Sunday afternoon recap compilation (Gq3NoZ6Wfd4) is described at the bottom of this README.

Official highlight video links plus key plays from play-by-play for all 13 Sunday Week 14 games (early, late and Sunday night). Links only; no video files are stored in the repo. Thursday MIN at NE and Monday PIT at JAX are not part of the Sunday slate.

## Index

| Kickoff (ET) | Matchup | Final | Highlight video (NFL YouTube) | Thumbnail (click to play) | NFL.com highlights | NFL.com game center | Written recap (ESPN/AP) | Key plays, video details, transcript |
|---|---|---|---|---|---|---|---|---|
| 1:00 PM ET | TB at BAL | TB 33, BAL 32 | [TB at BAL highlights (NFL YouTube)](https://www.youtube.com/watch?v=AMUhLubvI1o) (verified) | [![TB at BAL highlights](https://img.youtube.com/vi/AMUhLubvI1o/hqdefault.jpg)](https://www.youtube.com/watch?v=AMUhLubvI1o) | [TB at BAL highlights (NFL.com)](https://www.nfl.com/videos/buccaneers-vs-ravens-highlights-week-14) | [TB at BAL game center (NFL.com)](https://www.nfl.com/games/buccaneers-at-ravens-2026-reg-14) | [TB at BAL recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873116) | [TB_at_BAL.md](TB_at_BAL.md) |
| 1:00 PM ET | NO at CAR | NO 35, CAR 52 | [NO at CAR highlights (NFL YouTube)](https://www.youtube.com/watch?v=VaFE-c6bhEA) (verified) | [![NO at CAR highlights](https://img.youtube.com/vi/VaFE-c6bhEA/hqdefault.jpg)](https://www.youtube.com/watch?v=VaFE-c6bhEA) | [NO at CAR highlights (NFL.com)](https://www.nfl.com/videos/saints-vs-panthers-highlights-week-14) | [NO at CAR game center (NFL.com)](https://www.nfl.com/games/saints-at-panthers-2026-reg-14) | [NO at CAR recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873115) | [NO_at_CAR.md](NO_at_CAR.md) |
| 1:00 PM ET | KC at CIN | KC 20, CIN 30 | [KC at CIN highlights (NFL YouTube)](https://www.youtube.com/watch?v=iV5xpvlL5TA) (verified) | [![KC at CIN highlights](https://img.youtube.com/vi/iV5xpvlL5TA/hqdefault.jpg)](https://www.youtube.com/watch?v=iV5xpvlL5TA) | [KC at CIN highlights (NFL.com)](https://www.nfl.com/videos/chiefs-vs-bengals-highlights-week-14) | [KC at CIN game center (NFL.com)](https://www.nfl.com/games/chiefs-at-bengals-2026-reg-14) | [KC at CIN recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873119) | [KC_at_CIN.md](KC_at_CIN.md) |
| 1:00 PM ET | ATL at CLE | ATL 13, CLE 27 | [ATL at CLE highlights (NFL YouTube)](https://www.youtube.com/watch?v=cQYWD4QweFY) (verified) | [![ATL at CLE highlights](https://img.youtube.com/vi/cQYWD4QweFY/hqdefault.jpg)](https://www.youtube.com/watch?v=cQYWD4QweFY) | [ATL at CLE highlights (NFL.com)](https://www.nfl.com/videos/falcons-vs-browns-highlights-week-14) | [ATL at CLE game center (NFL.com)](https://www.nfl.com/games/falcons-at-browns-2026-reg-14) | [ATL at CLE recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873110) | [ATL_at_CLE.md](ATL_at_CLE.md) |
| 1:00 PM ET | TEN at DET | TEN 24, DET 31 | [TEN at DET highlights (NFL YouTube)](https://www.youtube.com/watch?v=RgB7X4e9k64) (verified) | [![TEN at DET highlights](https://img.youtube.com/vi/RgB7X4e9k64/hqdefault.jpg)](https://www.youtube.com/watch?v=RgB7X4e9k64) | [TEN at DET highlights (NFL.com)](https://www.nfl.com/videos/titans-vs-lions-highlights-week-14) | [TEN at DET game center (NFL.com)](https://www.nfl.com/games/titans-at-lions-2026-reg-14) | [TEN at DET recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873117) | [TEN_at_DET.md](TEN_at_DET.md) |
| 1:00 PM ET | CHI at MIA | CHI 29, MIA 23 | [CHI at MIA highlights (NFL YouTube)](https://www.youtube.com/watch?v=zYtbvkhUhps) (verified) | [![CHI at MIA highlights](https://img.youtube.com/vi/zYtbvkhUhps/hqdefault.jpg)](https://www.youtube.com/watch?v=zYtbvkhUhps) | [CHI at MIA highlights (NFL.com)](https://www.nfl.com/videos/bears-vs-dolphins-highlights-week-14) | [CHI at MIA game center (NFL.com)](https://www.nfl.com/games/bears-at-dolphins-2026-reg-14) | [CHI at MIA recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873111) | [CHI_at_MIA.md](CHI_at_MIA.md) |
| 1:00 PM ET | DEN at NYJ | DEN 24, NYJ 22 | [DEN at NYJ highlights (NFL YouTube)](https://www.youtube.com/watch?v=jQQeI2wZGxA) (verified) | [![DEN at NYJ highlights](https://img.youtube.com/vi/jQQeI2wZGxA/hqdefault.jpg)](https://www.youtube.com/watch?v=jQQeI2wZGxA) | [DEN at NYJ highlights (NFL.com)](https://www.nfl.com/videos/broncos-vs-jets-highlights-week-14) | [DEN at NYJ game center (NFL.com)](https://www.nfl.com/games/broncos-at-jets-2026-reg-14) | [DEN at NYJ recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873112) | [DEN_at_NYJ.md](DEN_at_NYJ.md) |
| 1:00 PM ET | IND at PHI | IND 27, PHI 0 | [IND at PHI highlights (NFL YouTube)](https://www.youtube.com/watch?v=G7zDEdu1aeo) (verified) | [![IND at PHI highlights](https://img.youtube.com/vi/G7zDEdu1aeo/hqdefault.jpg)](https://www.youtube.com/watch?v=G7zDEdu1aeo) | [IND at PHI highlights (NFL.com)](https://www.nfl.com/videos/colts-vs-eagles-highlights-week-14) | [IND at PHI game center (NFL.com)](https://www.nfl.com/games/colts-at-eagles-2026-reg-14) | [IND at PHI recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873114) | [IND_at_PHI.md](IND_at_PHI.md) |
| 1:00 PM ET | HOU at WAS | HOU 19, WAS 22 (OT) | [HOU at WAS highlights (NFL YouTube)](https://www.youtube.com/watch?v=VXcRodg7YOE) (verified) | [![HOU at WAS highlights](https://img.youtube.com/vi/VXcRodg7YOE/hqdefault.jpg)](https://www.youtube.com/watch?v=VXcRodg7YOE) | [HOU at WAS highlights (NFL.com)](https://www.nfl.com/videos/texans-vs-commanders-highlights-week-14) | [HOU at WAS game center (NFL.com)](https://www.nfl.com/games/texans-at-commanders-2026-reg-14) | [HOU at WAS recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873113) | [HOU_at_WAS.md](HOU_at_WAS.md) |
| 4:05 PM ET | LAC at LV | LAC 41, LV 18 | [LAC at LV highlights (NFL YouTube)](https://www.youtube.com/watch?v=nE0Zjrwqof4) (verified) | [![LAC at LV highlights](https://img.youtube.com/vi/nE0Zjrwqof4/hqdefault.jpg)](https://www.youtube.com/watch?v=nE0Zjrwqof4) | [LAC at LV highlights (NFL.com)](https://www.nfl.com/videos/chargers-vs-raiders-highlights-week-14) | [LAC at LV game center (NFL.com)](https://www.nfl.com/games/chargers-at-raiders-2026-reg-14) | [LAC at LV recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873118) | [LAC_at_LV.md](LAC_at_LV.md) |
| 4:25 PM ET | NYG at SEA | NYG 10, SEA 38 | [NYG at SEA highlights (NFL YouTube)](https://www.youtube.com/watch?v=KFD5SqnV2Aw) (verified) | [![NYG at SEA highlights](https://img.youtube.com/vi/KFD5SqnV2Aw/hqdefault.jpg)](https://www.youtube.com/watch?v=KFD5SqnV2Aw) | [NYG at SEA highlights (NFL.com)](https://www.nfl.com/videos/giants-vs-seahawks-highlights-week-14) | [NYG at SEA game center (NFL.com)](https://www.nfl.com/games/giants-at-seahawks-2026-reg-14) | [NYG at SEA recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873121) | [NYG_at_SEA.md](NYG_at_SEA.md) |
| 4:25 PM ET | LA at SF | LA 12, SF 27 | [LA at SF highlights (NFL YouTube)](https://www.youtube.com/watch?v=zxG1F_ojnfU) (verified) | [![LA at SF highlights](https://img.youtube.com/vi/zxG1F_ojnfU/hqdefault.jpg)](https://www.youtube.com/watch?v=zxG1F_ojnfU) | [LA at SF highlights (NFL.com)](https://www.nfl.com/videos/rams-vs-49ers-highlights-week-14) | [LA at SF game center (NFL.com)](https://www.nfl.com/games/rams-at-49ers-2026-reg-14) | [LA at SF recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873120) | [LA_at_SF.md](LA_at_SF.md) |
| 8:20 PM ET | BUF at GB | BUF 40, GB 37 | [BUF at GB highlights (NFL YouTube)](https://www.youtube.com/watch?v=sQO1lJJYIYc) (verified) | [![BUF at GB highlights](https://img.youtube.com/vi/sQO1lJJYIYc/hqdefault.jpg)](https://www.youtube.com/watch?v=sQO1lJJYIYc) | [BUF at GB highlights (NFL.com)](https://www.nfl.com/videos/bills-vs-packers-highlights-week-14) | [BUF at GB game center (NFL.com)](https://www.nfl.com/games/bills-at-packers-2026-reg-14) | [BUF at GB recap (ESPN/AP)](https://www.espn.com/nfl/recap?gameId=401873122) | [BUF_at_GB.md](BUF_at_GB.md) |

NFL YouTube also posted [Every Single Game Recap from Sunday Afternoon, Week 14 (NFL YouTube)](https://www.youtube.com/watch?v=Gq3NoZ6Wfd4), a compilation covering the 12 early and late games (not SNF). Machine-readable version: [highlights.json](highlights.json).

[![Every Single Game Recap from Sunday Afternoon, Week 14](https://img.youtube.com/vi/Gq3NoZ6Wfd4/hqdefault.jpg)](https://www.youtube.com/watch?v=Gq3NoZ6Wfd4)

## Sunday afternoon recap compilation: video details and transcript

[Every Single Game Recap from Sunday Afternoon | 2026 NFL Season Week 14](https://www.youtube.com/watch?v=Gq3NoZ6Wfd4) covers the 12 early and late games, not SNF. Clickable thumbnail above.

| Field | Value |
|---|---|
| video_id | `Gq3NoZ6Wfd4` |
| title | Every Single Game Recap from Sunday Afternoon \| 2026 NFL Season Week 14 |
| channel | NFL ([channel page](https://www.youtube.com/@NFL)) |
| duration | 2:56:20 (10580 s) |
| publish date | 2026-12-13 08:36 PM ET (2026-12-14T01:36:43Z) |
| watch URL | [Every Single Game Recap from Sunday Afternoon | 2026 NFL Season Week 14](https://www.youtube.com/watch?v=Gq3NoZ6Wfd4) |
| thumbnail URL | [thumbnail image](https://img.youtube.com/vi/Gq3NoZ6Wfd4/hqdefault.jpg) |
| oEmbed | [oEmbed JSON](https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=Gq3NoZ6Wfd4&format=json): title "Every Single Game Recap from Sunday Afternoon \| 2026 NFL Season Week 14", author_name "NFL", provider_name "YouTube", type "video", thumbnail 480x360 |
| transcript | available, 4049 timestamped segments; source: Firecrawl MCP Alexandria library, youtube-com videos/video_transcript (language en); captions: automatic (YouTube auto-generated English captions, kind asr) |

No per-play "What's in this video" list was built for the compilation; use each game file's list instead.

### Compilation transcript

Source: Firecrawl MCP Alexandria library, youtube-com videos/video_transcript (language en). Captions: automatic (YouTube auto-generated English captions, kind asr). Same caption track pulled with yt-dlp (captions only, no video or audio downloaded); timestamped lines identical to the Firecrawl transcript (md5 match).

```text
[00:00:00] Here in Cincinnati, it's the Bengals
[00:00:02] [music] and the Chiefs. A great one and
[00:00:04] a rivalry renewed.
[00:00:08] >> Look to throw to him out of the
[00:00:09] backfield. Chase on the outside. And we
[00:00:11] know what kind of player he is as he
[00:00:13] works his way up to the 39 to pick up
[00:00:15] four.
[00:00:17] Terrible.
[00:00:18] >> Third and eight. They bail out of the
[00:00:20] blitz. Burl going far side. And he's
[00:00:22] caught going up to high point. It is T.
[00:00:25] Higgins. And a welcome back for a
[00:00:26] conversion on third down.
[00:00:31] Center Blitz try to run. Brown gets to
[00:00:33] the edge. Chase Brown with a big run.
[00:00:35] And that's a good sign. This run game
[00:00:37] has been absolutely non-existent,
[00:00:39] especially for the last month.
[00:00:45] >> Blitz coming. Earl though has some time.
[00:00:47] Sees a running lane. Way to go. Spinning
[00:00:50] away from Bolton, but he's not going to
[00:00:51] get there. Balden got in his way and
[00:00:53] that did enough to trip him off. He
[00:00:55] picks up five.
[00:01:00] And this kick is up and drilled right on
[00:01:03] through.
[00:01:04] >> Games like this make your career. We
[00:01:06] have to match their intensity today.
[00:01:08] >> I love that. Here is Walker who's been
[00:01:10] great in Kansas City. And that's a nice
[00:01:12] start. Going to pick up nearly nine
[00:01:14] yardds.
[00:01:17] Third and five. The Holmes gets rid of
[00:01:19] it. There is Kelsey. He's got the catch
[00:01:21] and a first down. All the way down to
[00:01:23] the 25 goes Travis Kelce.
[00:01:27] >> [cheering]
[00:01:30] >> Third and eight. Mome going deep.
[00:01:33] Incomplete. Nobody there. Worthy ran a
[00:01:35] different route that time and it split
[00:01:37] two Bengals defenders from 41 yds away.
[00:01:42] >> Try and tie this game up. He slips and
[00:01:44] he still gets it there somehow. Wow.
[00:01:49] >> Here's Burl in the second series now
[00:01:51] with some time to throw it. Burl lets it
[00:01:54] fly. Jamar Chase is wide open that time
[00:01:57] >> to Higgins or Chase. It's It takes a lot
[00:01:59] of discipline to do that.
[00:02:01] >> Here's Burrow. Pressure coming. Stands
[00:02:03] in. Delivers Cassiki. Great catch and
[00:02:06] the move from Mike Casiki. Down to the
[00:02:08] 26.
[00:02:14] >> On second down, fourman rush screen this
[00:02:16] time. Got to set it up to Brown. Got
[00:02:18] some speed and he's got a first down.
[00:02:21] So if you can't run it, might as well
[00:02:23] just get him in the pseudo run game and
[00:02:25] get him the ball cuz he's got some
[00:02:26] moves.
[00:02:31] >> Burl looking. Burrow thinking about
[00:02:34] running TO THROW AND THROW. OH, GASIKI
[00:02:37] HAD IT for six and he couldn't bring it
[00:02:40] in.
[00:02:47] Burrow fires. It is incomplete. No
[00:02:52] flags. And the Chiefs make a stand. Null
[00:02:55] Williams knocked it away from T.
[00:02:57] Higgins.
[00:02:59] >> And K9's just taken all that to the to
[00:03:02] the limit. It's been awesome to watch.
[00:03:03] >> Third down. The Holmes floats one. Just
[00:03:05] missed. Downs [cheering] who broke free
[00:03:08] but just a little in front of Josh
[00:03:10] Downs.
[00:03:12] >> Second down. They come near side. Myers
[00:03:14] on a little jet sweep and that works to
[00:03:15] perfection up to the 40. So creative
[00:03:18] ways today with the screen pass and then
[00:03:20] the jet sweep to Dante Meyers.
[00:03:25] >> Brown right side. Chase Brown. Good cut
[00:03:28] and a good run as Brown has got nearly
[00:03:30] nine that time.
[00:03:34] >> They set four. Burrow
[00:03:38] can't find anyone. Now over THE MIDDLE
[00:03:40] HE GOES and it's caught for a first
[00:03:41] down. Took a little time, but he got it
[00:03:44] to Chase Brown that time. And that'll
[00:03:46] move the chain.
[00:03:47] >> Go.
[00:03:51] >> Quick hitter. Jamar Chase gets a block.
[00:03:54] Oh, Jamar Chase inside the 20 and down
[00:03:57] near the 15.
[00:04:02] >> Tight formation though. They just go
[00:04:04] quarterback sneak. Joe Burrow in for the
[00:04:07] touchdown.
[00:04:10] >> [cheering]
[00:04:12] >> And a good thought there KB just maybe
[00:04:14] try to sneak it right there between his
[00:04:18] >> right guard and center.
[00:04:22] >> Yeah, Ted Carris with the push and
[00:04:25] sometimes.
[00:04:26] >> Meanwhile, they got a personal foul on
[00:04:28] the play at the end of that play while
[00:04:29] Aaron was talking. That's [cheering]
[00:04:30] what moved the Chiefs back 15 yards if
[00:04:32] you're wondering.
[00:04:33] >> So EMTT Johnson gets a drive started.
[00:04:36] >> To be honest, the weather's nice for
[00:04:37] December. No,
[00:04:38] >> it's pretty nice. It feels like
[00:04:40] summer in Cincinnati. Holmes floats one
[00:04:42] down. Oh, it's intercepted. JORDAN
[00:04:44] BATTLE PLAYED IT WELL AND HE'S GOT IT
[00:04:47] FOR the Bengals.
[00:04:51] >> Here's Chase Brown. GOOD HOLE LEFT SIDE.
[00:04:54] CHASE BROWN INTO CHIEF territory and
[00:04:56] he's down to the 42.
[00:04:59] >> What a run game.
[00:05:05] >> Oh, LOST THE BALL AND THE TEAM'S
[00:05:07] RECOVERED IT. George Caroftus.
[00:05:11] You know, I don't know if the wetness
[00:05:12] had anything to do with it.
[00:05:14] >> Squirts out of your hand. It's a very
[00:05:16] costly mistake for him early in this
[00:05:18] game.
[00:05:18] >> Here's Mahomes. He's looking to throw
[00:05:19] it. Gets to Kelsey. Makes the catch
[00:05:21] down. Nice move from Travis Kelce who's
[00:05:23] got enough for a first down to pick up
[00:05:25] 10. [cheering]
[00:05:28] Third and 12. Pressure coming. Momes in
[00:05:31] trouble. Throws incomplete. Heavy
[00:05:34] pressure that time from Cedric Johnson.
[00:05:36] And now this play is dead. Turner picked
[00:05:38] it up, but that was a that was clearly a
[00:05:40] pass.
[00:05:41] >> No, ultimately the outcome was
[00:05:44] >> back to the run game with Brown gets
[00:05:46] through on the RIGHT SIDE AND CHASE
[00:05:48] Brown has a first down and more up to
[00:05:50] the 23. We go downstairs to Aaron.
[00:05:53] >> Love that.
[00:05:56] >> Also love when your best players are
[00:05:58] your leaders and the hardest practice
[00:05:59] players. Here's Brown again. He's having
[00:06:01] a big first half. Chase Brown is going
[00:06:04] to have nine more yards as the Bengals
[00:06:06] the most.
[00:06:10] Third and 10.
[00:06:13] >> Dumpson. Long way to go for Perun.
[00:06:15] Getting to the edge as Per is going to
[00:06:17] be short. But certainly now decision
[00:06:20] time for Zack Taylor.
[00:06:25] And McFerson hammers this one right down
[00:06:28] the middle. Man, has he been good.
[00:06:30] >> Wow.
[00:06:30] >> 20 of 21 on the year now and the Bengals
[00:06:33] go up by 10. And then Travis Kelce's got
[00:06:36] two catches, 27 yds.
[00:06:38] It's really it over the middle here. And
[00:06:40] yeah, might as well go back to Old
[00:06:42] Faithful, right? Kelsey did not elect to
[00:06:44] use her second timeout there. Now we're
[00:06:46] at 21 seconds. Far side. Walker is the
[00:06:49] first, stays inbound, breaks a tackle,
[00:06:51] tries to leap another, and then Kenneth
[00:06:53] Walker's out of bounds at the 14 left in
[00:06:56] this half.
[00:06:59] [cheering]
[00:07:02] Mahomes
[00:07:04] looking at endzone firing. It is
[00:07:06] incomplete.
[00:07:08] Thinking down there for he slipped on
[00:07:10] his first one and that one is no
[00:07:12] problem. Right up and through. So the
[00:07:14] Chiefs will take the three, bring it
[00:07:15] back to a seven-point game. And
[00:07:17] remember, they get it to start the third
[00:07:19] quarter.
[00:07:22] >> Yeah, Patrick,
[00:07:23] >> we need to get a stop but continue to
[00:07:24] dictate the tone on defense, guys.
[00:07:27] >> Here's Momes against that defense.
[00:07:30] pressured running away in trouble. MACE
[00:07:32] GOT HIM. GET HIM AGAIN. THE NFL sack
[00:07:35] leader chasing after Mahomes.
[00:07:38] [cheering]
[00:07:39] Third and 13. Pressure on Mahomes again.
[00:07:43] Running for HIS LIFE. THROWING ACROSS
[00:07:45] BODY. HE'S GOT KELSEY WHO'S GOT A FIRST
[00:07:47] DOWN AND he's into Bengals territory.
[00:07:49] >> Defensive line from knowing where he's
[00:07:51] going to be at on every pass play.
[00:07:53] >> Quick pass. Noah Gray's got it there.
[00:07:55] That was lightning fast and Gray nine
[00:07:57] yds just like that.
[00:08:01] Second down here. Pressure right up from
[00:08:03] Dexter Lawrence. THERE'S KELSEY. TRAVIS
[00:08:06] KELCE LOOKING AROUND. MAKES THE MOVE AND
[00:08:08] KELSEY'S IN. TOUCHDOWN KANSAS CITY.
[00:08:12] [cheering]
[00:08:16] >> SEE, and it ends
[00:08:18] a little shake route. Works the
[00:08:20] linebacker inside then outside. Puts on
[00:08:23] the brakes. His great change of
[00:08:25] direction. and he's always been a great
[00:08:27] Yak type receiver, man. This guy
[00:08:31] >> having kind of a career renaissance.
[00:08:36] >> They back off the blitz here. Pearl
[00:08:38] stands in one corn. A dime from Joe
[00:08:42] Burrow. Up to the 45 goes Cassiki and
[00:08:45] he's got a first down for Cincy.
[00:08:49] >> I got you.
[00:08:50] >> Fourman rush
[00:08:53] far. There's Chase. We get another flag
[00:08:55] on the opposite side of the field.
[00:08:57] >> Those games have been so meaningful
[00:08:59] since you know there's an edge that he
[00:09:01] plays with that I I love for my wide
[00:09:03] receiver one. Here's Brown running hard
[00:09:06] inside the 30 is Chase Brown
[00:09:09] >> along with Brown help with the blitz
[00:09:11] pickup. Burl and crusher anyway deep
[00:09:14] trouble slings one. HEN
[00:09:17] [cheering]
[00:09:18] TOUCHDOWN.
[00:09:20] >> OH, THEY'RE GOING TO put him at the one
[00:09:21] inch line.
[00:09:24] I'm ready.
[00:09:28] >> Brown straight give and Brown
[00:09:32] waiting for a signal. He's in. Touchdown
[00:09:35] Bengals.
[00:09:40] >> Both teams punching in from the oneyd
[00:09:42] line. Brown a little high gets contacted
[00:09:46] by Carlos,
[00:09:48] but then Brown just kind of
[00:09:52] >> [cheering]
[00:09:54] >> Mahomes. Third down. Kelsey again.
[00:09:56] Kelsey delivers again. Travis Kelce is
[00:09:59] having himself a monster day.
[00:10:03] [cheering]
[00:10:07] The Holmes FIRING FAR SIDE AND IT'S
[00:10:10] CAUGHT. ALLEN DELIVERING AND HE'S IN FOR
[00:10:13] THE TOUCHDOWN.
[00:10:16] >> Happens to be the rookie Allen on Hill.
[00:10:19] It's like a little stutter. Go. Hills
[00:10:21] play on his high shoulder, but Patrick
[00:10:24] absolutely rips a
[00:10:31] >> looking around. Nothing there. Oh, what
[00:10:33] a move from Burrow in the run and he
[00:10:35] slides up after picking up eight. Nifty
[00:10:37] move there to get around Peter Woods
[00:10:40] >> in every game this year.
[00:10:41] >> They're a full yard per carry as a team.
[00:10:43] Better than what they normally are
[00:10:45] rightly. Blitz on Burrow, steps away,
[00:10:47] just dumps it up there to Brown. Brown
[00:10:49] again making plays and up to the 45. He
[00:10:52] has had a really big day.
[00:10:53] >> They allow a very low completion
[00:10:55] percentage, very low pass ratings, but
[00:10:58] they're going up against the the best
[00:11:00] duo in the league. This is thought this
[00:11:02] would be an interesting match up coming
[00:11:03] in.
[00:11:03] >> Oh, nice pass to Chase there. Just
[00:11:05] turned it on and then quick touch back
[00:11:07] just like that. He's got another first
[00:11:09] down
[00:11:09] >> and that's what he's got to be really
[00:11:11] conscious of as he gets to be an older
[00:11:12] quarterback.
[00:11:13] >> Lake one. Get it off. Pressure up the
[00:11:17] middle. Burrow in trouble. Burrow is
[00:11:19] sacked that time. Ashton Gelotti came
[00:11:22] around the end to wrap him up. Now it's
[00:11:25] McFersonson with the Bengals back in
[00:11:27] front of 48 yds. Yeah, McFersonson is
[00:11:30] perfect, man. Three for three today.
[00:11:32] That was good by a mile. So the Bengals,
[00:11:35] the seessaw continues. [cheering]
[00:11:40] Oh, the slant. Downs makes a connection.
[00:11:45] He's in the slot.
[00:11:46] >> [cheering]
[00:11:48] >> Momes trouble thinking about running.
[00:11:51] THROWS A CHUNK BALL AND IT'S UP AND IT'S
[00:11:53] CAUGHT BY Rice for a first down.
[00:11:57] [cheering]
[00:12:00] Fourman rush. Mahomes fires over the
[00:12:03] middle and it is caught held on. GRAY
[00:12:05] STILL UP ON his feet. Noah Gray with a
[00:12:07] good catch in the heavy rain and a first
[00:12:09] down.
[00:12:12] [cheering]
[00:12:14] Momes. NOLAN'S THERE. MAHOMES is going
[00:12:17] to take it FOR A FIRST DOWN. Absolutely
[00:12:20] no Bengals on the left side and he saw
[00:12:22] it right away. And the drive continues.
[00:12:26] [cheering]
[00:12:28] >> Third and 10. It's Momes underneath
[00:12:31] looking for a little room to Downs. And
[00:12:32] he's close, but I don't think quite
[00:12:34] there. He's going to be a yard short.
[00:12:36] >> Yep.
[00:12:38] [cheering]
[00:12:41] >> On the fake. Mahomes with the bad hand
[00:12:42] swing at all. keeps it and has it.
[00:12:46] >> 13th play of this drive. Quick over the
[00:12:50] middle. KELSEY'S GOT IT AND HE'S DOWN
[00:12:52] NEAR THE ONE.
[00:12:54] Travis Kelce again. What a day.
[00:12:57] [cheering]
[00:12:59] >> The home pitches Walker in trouble.
[00:13:02] Walker is going to lose you. That was
[00:13:05] played exceptionally well by Knight and
[00:13:07] Turner. And now it makes it a little bit
[00:13:09] harder. That's him in motion.
[00:13:13] Momes
[00:13:15] pumps floats ON INTERCEPTED.
[00:13:18] COOK GETS THAT ONE AND THE EX- CHIEF
[00:13:21] brings it down.
[00:13:29] >> Burl's going to throw it. He's got
[00:13:31] Higgins. First down and more. And out
[00:13:33] across the 40 is T. Higgins as a crowd
[00:13:36] serenade.
[00:13:41] >> Chiefs send the blitz car. Loftus gets a
[00:13:43] sack. THERE'S A PENALTY THOUGH. HOLD ON.
[00:13:46] >> Could it be another on the Chiefs
[00:13:48] secondary? The Bengals are saying yes.
[00:13:52] >> Yeah.
[00:13:53] >> Oh my goodness.
[00:13:55] >> Wow. Oh my god.
[00:13:56] >> On a third and 11. Holding defense in
[00:14:00] the 22. The five yd penalty. Automatic
[00:14:03] first down.
[00:14:04] >> Bengals trying to finish it officially.
[00:14:06] Hand
[00:14:11] off and not going to get there. So it
[00:14:14] will be fourth down. 95 yds and 11
[00:14:17] seconds with no timeouts. [cheering]
[00:14:20] Momes
[00:14:22] sets up. Lost the ball. It is loose.
[00:14:25] Basel's going to pick it up AND SCORE.
[00:14:27] TOUCHDOWN CINCINNATI. Dexter Lawrence.
[00:14:31] Good night.
[00:14:38] ation.
[00:14:40] They try a little roll pass. Patrick
[00:14:44] loses that ball as you think he would
[00:14:46] with how much rain is on that ball. And
[00:14:49] Daw,
[00:14:51] [cheering]
[00:14:52] what a signing he's been for this team
[00:14:54] in the trade.
[00:14:59] [cheering]
[00:15:02] >> Wow. That does not feel like a 1:00
[00:15:05] Sunday game in December, does it?
[00:15:07] >> It's a heck of a win.
[00:15:08] >> Yeah, it's just
[00:15:09] >> That is a heck of a win. And had all the
[00:15:12] intensity of their other matchups.
[00:15:15] EMTT Johnson. Now with time expires
[00:15:19] and that will do it. The Cincinnati
[00:15:23] Bengals
[00:15:26] welcome their biggest rival in here into
[00:15:29] the jungle and they take them down
[00:15:31] >> for the second straight Sunday. Browns
[00:15:33] fans dealing with rain in the forecast,
[00:15:36] but nothing can dampen the mood around
[00:15:38] Cleveland right now. Shador Sanders is
[00:15:41] coming off one of his best games as a
[00:15:43] pro.
[00:15:44] >> Tells the quarterback it's man-to-man
[00:15:45] coverage.
[00:15:47] >> Sanders
[00:15:48] over the middle caught by Conpsone for a
[00:15:51] first down. MIKE [screaming]
[00:15:54] >> RAHEEM Sanders in at running back. Play
[00:15:56] action. Sanders on the move. Gets rid of
[00:15:59] it to Harold Fannon. He's got some space
[00:16:02] and a first down again for the Browns. A
[00:16:04] gain of 11. They had the early turnover
[00:16:07] a week ago which led to a touchdown.
[00:16:09] Sanders on the slant complete to Denzel
[00:16:11] Boston bouncing off tacklers and extra
[00:16:14] yards for the first down after Harold
[00:16:17] Perkins missed a tackle. First down and
[00:16:20] 10. Sanders underneath route. It's open
[00:16:23] for Samson and he's got another
[00:16:25] Cleveland FIRST DOWN.
[00:16:28] WHAT'S UP?
[00:16:30] >> There's Raheem Sanders. Cuts it up
[00:16:32] inside the 30 AND THERE HE GOES. SANDERS
[00:16:36] TOUCHDOWN.
[00:16:40] A 33 yd touchdown. And what an opening
[00:16:44] drive for the Browns
[00:16:47] in these situations.
[00:16:49] >> Dalton with a screen to Robinson. Dejan
[00:16:52] Robinson tries to turn it up field and
[00:16:54] he is chopped down by Ronnie Hickman.
[00:16:57] He's one of his number one fans, of
[00:16:58] course, guys.
[00:16:59] >> Yeah, AJ, thank you. As that pass is
[00:17:01] complete to Conpion, bounces off a
[00:17:03] couple of tackles and moves up close to
[00:17:05] the 30 yd line.
[00:17:11] >> Shidor to the air and a big hit leveled
[00:17:15] by
[00:17:16] Xavier Watts.
[00:17:18] >> But the Browns are doing a better job
[00:17:19] executing and blocking than the Lions
[00:17:22] did last week.
[00:17:23] >> Already 53 yds rushing in the first
[00:17:25] quarter. Sanders to Samson. Spins away.
[00:17:29] Stiff ball on Watts. Oh, baby. Dylan
[00:17:32] Samson.
[00:17:33] >> The beauty when you have a tight end is
[00:17:34] doing a great job of doing both.
[00:17:36] >> Third and two. Sanders. And he is stood
[00:17:40] up by Demarco Helms. This
[00:17:43] >> looks like it's going to be a push
[00:17:44] situation.
[00:17:46] >> And it looks like Sedor's count got the
[00:17:50] Falcons to jump.
[00:17:53] >> Very similar. Good, good analogy there.
[00:17:55] Third and two and Conpio brings it in
[00:17:59] for a first down. AJ Terrell on the
[00:18:02] tackle.
[00:18:04] >> Third down and seven. Shador, another
[00:18:07] completion that's caught by Jerry Judy,
[00:18:10] but he's short of a first down. That's a
[00:18:12] 32 yd field goal attempt for Andre
[00:18:14] Schmidt out of the hold of Cory
[00:18:16] Bhorquez.
[00:18:18] And the field goal is good.
[00:18:24] Dalton. And that one's complete to
[00:18:26] Zachariah Branch for an Atlanta first
[00:18:28] down.
[00:18:31] >> Jan Dodson missed the last two games due
[00:18:33] to injury. He went in motion. Dalton in
[00:18:35] trouble and he's sacked.
[00:18:37] And guess who? Eastston Moscanis Arnold
[00:18:41] with THE FIRST SACK OF HIS CAREER.
[00:18:44] >> He's taking his check downs, making the
[00:18:46] right reads.
[00:18:49] >> Another completion. This one to Fannon
[00:18:52] who has the first out and
[00:18:57] >> Shidor over the middle. He's got
[00:18:59] Conpsion again out to midfield and good
[00:19:02] for another Browns first down.
[00:19:04] >> He's walking to the locker room right
[00:19:05] there.
[00:19:05] >> He is. He's been battling a quad injury.
[00:19:08] Sanders gets rid of it. Samson's wide
[00:19:10] open. Can he get to the chains? Very
[00:19:13] close. We'll see where they spot it.
[00:19:20] Samson again, this time on the ground
[00:19:23] and he rips away from AJ Terrell for a
[00:19:26] nineyd run.
[00:19:31] >> Play action. Shidor was looking deep.
[00:19:33] Now comes back OVER THE MIDDLE. WIDE
[00:19:35] OPEN IS CARSON RYAN. His first NFL catch
[00:19:40] to the 12 yd line. A gain of 18.
[00:19:45] >> Third and one. They run IT AND IT'S
[00:19:48] ANOTHER TOUCHDOWN FOR RAHEEM SANDERS.
[00:19:55] >> SO, this shows you not only great
[00:19:56] players but high character as well.
[00:20:00] >> Dalton fires and that one is caught for
[00:20:02] a first down by Drake London.
[00:20:05] >> So, it's Cleveland football to begin the
[00:20:07] second half. Dalton to the air, wide
[00:20:09] open is London and he crosses midfield.
[00:20:12] Another Falcons first down. They have
[00:20:14] all three timeouts to work with.
[00:20:16] >> Pits in London need to be targeted
[00:20:18] heavily.
[00:20:19] >> London almost dropped it. Holds on for a
[00:20:22] first down. Still going inside the 30.
[00:20:26] A pitch to Bashan running left and Bon
[00:20:30] Robinson able to break free for seven
[00:20:33] yds. He's matched up with Tyson Campbell
[00:20:36] at the top of your screen. Dalton
[00:20:38] looking that way throwing for London and
[00:20:40] it is [cheering] CAUGHT. WAS HE IN? MAN,
[00:20:43] >> TOUCHDOWN. WHAT A PLAY.
[00:20:46] >> DRAKE LONDON with the touchdown in just
[00:20:48] 19 seconds remaining.
[00:20:51] >> And here's Jake Moody for the extra
[00:20:54] point.
[00:20:56] >> And it's blocked.
[00:20:58] Kick is blocked and picked up by
[00:21:00] Huntington.
[00:21:01] >> Run, BIG FELLA.
[00:21:02] >> HUNTINGTON TRYING TO GO DOWN THE
[00:21:04] SIDELINE. I DON'T KNOW IF HE STAYED IN
[00:21:06] BOUNDS. AND THEN HE'S TACKLED BY GRANT
[00:21:08] DELPIT, who's his teammate. That was the
[00:21:11] fifth Browns penalty of the game.
[00:21:14] Sanders now to the air. Pressure coming
[00:21:16] and he throws on target to Harold Fannon
[00:21:20] to the
[00:21:24] >> Here's Sanders up the middle and he runs
[00:21:27] for eight yardds.
[00:21:32] >> And here is Samson following the block
[00:21:35] of Carson Ryan and it gets to the 25 yd
[00:21:38] line. Nations.
[00:21:41] >> They push the door forward and he's got
[00:21:44] enough for the first down.
[00:21:51] >> Here's Sanders and Raheem. Sanders off
[00:21:54] to the races AGAIN INSIDE THE FIVE.
[00:21:58] First and goal for the Browns.
[00:22:03] >> First and goal.
[00:22:05] Sanders to THE END ZONE. TOUCHDOWN
[00:22:09] HAROLD FANNON
[00:22:11] WIDE OPEN
[00:22:13] AND DION SANDERS approves
[00:22:21] >> and Bjan Robinson's been held in check.
[00:22:23] Can he get it going here? Bjon with a
[00:22:26] first down run brought down by McNeel
[00:22:29] Warren. But that's
[00:22:35] Dalton throws. Pitts, makes the catch
[00:22:38] and he's a yard and a half shy.
[00:22:43] Dalton looking to throw to the right
[00:22:46] side and it is caught for a first down.
[00:22:48] That's Drake London.
[00:22:51] I wonder if the Falcons are thinking
[00:22:52] about this as four down territory. Quick
[00:22:54] pass out to Branch and he cannot get
[00:22:58] away from Tyson Campbell.
[00:23:02] Third and two. Shador over the middle
[00:23:06] and he's got his man. First down for the
[00:23:10] Browns and Jerry Judy moves the chains.
[00:23:13] Perkins was able to walk off under his
[00:23:16] own power. That's first down and 10 for
[00:23:18] the Browns. And Shador on the move
[00:23:20] throwing to Conpsion. His ninth catch
[00:23:23] today. A new careerhigh for the rookie.
[00:23:27] running, tackling, scoring touchdowns
[00:23:29] and blocking for this offense.
[00:23:31] >> Third down and four. Sanders throws and
[00:23:34] it is caught by Tylen Wallace for a
[00:23:36] first down.
[00:23:39] >> Third down and seven. Pressure coming.
[00:23:41] Sanders stands in there, fires, and he's
[00:23:43] GOT ANOTHER FIRST DOWN. THEN THE BALL
[00:23:46] COMES OUT AND IT'S SCOOPED UP BY HAROLD
[00:23:48] PERKINS. There is a flag down. PERKINS
[00:23:51] KEEPS GOING. PERKINS DOWN THE SIDELINE
[00:23:54] ALL THE WAY. AFTER REVIEW, it's been
[00:23:57] determined that the ball was fumbled and
[00:23:59] recovered by the defense. The defense
[00:24:01] was touched down by contact
[00:24:04] >> and they spotted at the Atlanta 48 yd
[00:24:07] line. Dalton play action looking down
[00:24:11] the field. He's got Drake London. Puts
[00:24:13] on the brakes, turns it up inside the 30
[00:24:16] and down at the 25 yd line.
[00:24:18] >> Success on Ward that he has in Harden in
[00:24:21] the slot.
[00:24:21] >> Longest play of the day for Atlanta.
[00:24:23] Looking for more here. Dalton to the
[00:24:25] tight end Charlie Warner and another
[00:24:28] Falcons first down.
[00:24:30] >> First a linebacker get him the ball.
[00:24:32] Four drops today for the Falcons. Dalton
[00:24:34] three-step drop looking both ways.
[00:24:36] Nobody there now throwing deep to the
[00:24:39] end zone to Pitts and it's incomplete.
[00:24:41] He failed to meet the landing zone on a
[00:24:44] kickoff now from 33 yds away and this
[00:24:48] one is NO GOOD.
[00:24:51] And the Browns are playing meaningful
[00:24:53] December football games. That's what
[00:24:55] it's all about as Samson takes the toss
[00:24:58] and he has another first down.
[00:25:04] >> Sanders fires and it's caught by Fannon.
[00:25:07] Dangerous pass and Fannon stretches
[00:25:10] forward for a first down.
[00:25:13] >> Third and one.
[00:25:16] >> Sanders first down and it's going to be
[00:25:18] very close to 100 yardds.
[00:25:22] >> [cheering]
[00:25:24] >> Third down and five. They'll run it
[00:25:25] again. Sanders nice moves but can't get
[00:25:28] there.
[00:25:29] >> It's fourth and short. Cory Bhorquez to
[00:25:32] hold
[00:25:36] and Schmidt.
[00:25:38] OH, A DOINK AND [screaming] IN
[00:25:42] A CHRISTMAS SPECIAL FOR ANDRE SCHMIDT. G
[00:25:45] as Andre Schmidt kicks it off. And this
[00:25:49] is Branch on the return.
[00:25:53] Zachariah Branch turns it up field and
[00:25:56] still going across the 40 and finally
[00:25:58] taken down at the 42. So the thing I'm
[00:26:00] talking about each day, the task at hand
[00:26:03] daily. Dalton and that pass is caught by
[00:26:07] Drake London into Cleveland territory
[00:26:09] and down to the
[00:26:14] pressure's coming. Dalton steps up,
[00:26:15] throws, and incomplete.
[00:26:19] And a flag comes out.
[00:26:22] >> He's been quiet today. He's just too
[00:26:23] early right there.
[00:26:26] Pretty obvious to see
[00:26:29] Drake London's on the move. Dalton
[00:26:32] throws. There's Drake London. First down
[00:26:34] inside the five and all the way down to
[00:26:37] the two yd line.
[00:26:40] [cheering]
[00:26:40] Andy Dalton in the shotgun
[00:26:44] gets rid of it and Bjan Robinson walks
[00:26:47] in for a touchdown.
[00:26:52] >> Why not?
[00:26:53] >> I don't know.
[00:26:54] >> Slow roller though. Slow roller. They
[00:26:56] might have got touched.
[00:26:59] >> I don't know. Oh, they do HAVE IT.
[00:27:02] >> SECOND TIME THIS YEAR THE Falcons
[00:27:04] recover an onside kick.
[00:27:07] >> It makes you decide. This is going
[00:27:09] really slow. Do I touch it or do I not?
[00:27:11] Somebody dives on it.
[00:27:13] >> Wallace there and
[00:27:15] >> Drake running in the slot. It's been no
[00:27:17] secret.
[00:27:19] >> Dalton looking deep now in trouble and
[00:27:22] he is wrapped up. Flag is down. Verse
[00:27:25] and Maguire met in
[00:27:28] >> personal foul. Face mask defense number
[00:27:31] 57.
[00:27:33] >> C57 Magguire here right in the middle of
[00:27:35] our screen. Reaches for Andy Dalton.
[00:27:39] something to help him.
[00:27:40] >> Third down and 10.
[00:27:44] >> Dalton hit as he throws and it is
[00:27:46] incomplete.
[00:27:48] Well,
[00:27:48] >> he didn't call the timeout. Still still
[00:27:50] have all three but might not matter here
[00:27:52] on 14th and 15. Dalton from the shotgun.
[00:27:56] Dton steps up, airs it out to the end
[00:27:58] zone looking for the home run ball and
[00:28:01] it is incomplete.
[00:28:04] And you look at their final four games,
[00:28:06] three of their last four games are on
[00:28:09] the road as Sanders is looking to throw.
[00:28:11] Now he'll just go down and Stfansky
[00:28:14] calls his final timeout. So the Browns
[00:28:16] will punt it away
[00:28:22] or a pass in the flat to Herbert. And
[00:28:25] Herbert still going and still going and
[00:28:28] finally tripped up. It was McNeel Warren
[00:28:32] who made the play that may have
[00:28:34] >> It's week 14 of the NFL on CBS and today
[00:28:37] from East Rutherford, New Jersey, the
[00:28:39] [music] Broncos and Jets. West versus
[00:28:41] East. All the action next given his
[00:28:45] struggles against pressure.
[00:28:47] >> Second and 10 here for Denver.
[00:28:50] >> Last week, the most points they've
[00:28:52] scored this season, largest win of the
[00:28:54] season. Knicks makes the connection to
[00:28:55] the 35.
[00:28:57] [cheering] Cut up field by RJ Harvey.
[00:28:59] The ball comes free but right into the
[00:29:02] hands of his teammate Pat Bryant.
[00:29:06] >> So the ball is spotted at the 41 of
[00:29:09] Denver instead of the extra yards on the
[00:29:11] fumble. It's a handoff. Coleman slashing
[00:29:14] out across the 45 and he takes it just
[00:29:17] short of the 48. It's a sevenyd pickup.
[00:29:19] Extra offensive lineman Palesi.
[00:29:23] They give it to COLEMAN AGAIN AND HE
[00:29:24] GOES NOWHERE.
[00:29:27] THE JETS COME UP WITH A STOP AND DARYL
[00:29:30] JACKSON JR.
[00:29:31] >> Third down and nine here for New York.
[00:29:34] Shotgun for Smith. They handle the rush.
[00:29:37] Smith steps up. Smith avoids it and then
[00:29:40] Smith will go down. Denver gets to the
[00:29:43] QB. Zack Allen there help with blitz
[00:29:47] pickup. Five defensive backs now for New
[00:29:51] York. Third and seven for Denver. Nicks
[00:29:53] on the move. Nick's looking to run. He's
[00:29:55] got some room, but he doesn't have quite
[00:29:57] enough to get the first down. David
[00:29:59] Bailey giving Chase. Good speed from
[00:30:01] Bailey to help cut off that angle.
[00:30:04] Four-yd pickup. Everybody knows the
[00:30:06] play. Bree Hall by himself in the back
[00:30:08] field. It is a running play. Hall
[00:30:11] accelerates. They push the pile across
[00:30:13] the 30 yd line. First down.
[00:30:17] Eight yd run for Smith to throw it. Rush
[00:30:21] is coming. That ball is popped in the
[00:30:23] air. Incomplete. Alex Singleton, the
[00:30:26] linebacker who's having his best season
[00:30:28] as a pass rusher. Hennessy to snap it.
[00:30:31] McNamera the hold. The 46 y
[00:30:35] is good.
[00:30:38] Denver takes over at its own 35 yd line.
[00:30:41] They have produced 26 yds of offense so
[00:30:44] far. Sidearm cost to Jaylen Wadd. Wadd
[00:30:47] with a stutterep move and he takes it
[00:30:48] across midfield. So the run pass option
[00:30:52] is a pass for Denver. And now Nick
[00:30:53] Knicks looking to go back to back and
[00:30:55] does makes the connection to Wadd.
[00:31:00] >> Really good balance with the run game.
[00:31:02] They believe that their best is in front
[00:31:04] of them.
[00:31:06] Knicks out of the pocket. Knicks turns
[00:31:10] HIS BODY THROWS CAUGHT FOR THE
[00:31:12] TOUCHDOWN.
[00:31:14] PAT HAVE BRYANT
[00:31:16] BACK OF THE END ZONE.
[00:31:17] >> I THINK THIS MIGHT BE THE best thing Bo
[00:31:19] Nicks does when he is outside the
[00:31:21] pocket. when he buys time, he's more
[00:31:24] accurate.
[00:31:26] >> And just how loud those Broncos fans are
[00:31:29] in Denver. Nobody wants to play that.
[00:31:31] Take the hand off Gino Smith to throw
[00:31:33] it. Fires it to the sideline and it's
[00:31:35] handled there by Wilson.
[00:31:38] Wilson actually went backwards initially
[00:31:41] to try to create some space. The Pro
[00:31:43] Bowler in 2022 when he was with the
[00:31:45] 49ers. Smith loads it up. IT'S COMPLETE.
[00:31:49] MASON Taylor
[00:31:51] extra yards after the catch. That was a
[00:31:54] bullet from Gino Smith. Facing a third
[00:31:57] and four.
[00:32:01] Smith.
[00:32:03] He's going to step up, toss it BACK IN
[00:32:06] THE END ZONE.
[00:32:08] INCOMPLETE. Sir Tan getting in front of
[00:32:11] Garrett Wilson.
[00:32:15] Smith. [cheering]
[00:32:17] >> He's going to step up, toss it back of
[00:32:19] the end zone.
[00:32:22] Incomplete. Sir Tan getting in front of
[00:32:25] Garrett Wilson.
[00:32:27] The Maxwell Smart. Sanders
[00:32:31] on the 36-yd field goal
[00:32:34] and knocks it through. The Jets cut into
[00:32:35] the Denver lead. 76. Third and five for
[00:32:39] the Broncos.
[00:32:41] Nicks from the gut. Steps up. tripped up
[00:32:44] and dumped.
[00:32:47] Inbari
[00:32:48] gets home for New York.
[00:32:53] Enigbari the jet gets a huge sack.
[00:32:57] Crossaw with no rush. That one came off
[00:33:00] the side of his foot. It does take a
[00:33:01] DENVER ROLL AND THEN IT'S mishandled
[00:33:05] >> but the Jets come away with it off the
[00:33:08] muff. Stiggers is there.
[00:33:12] So, Williams mishandles it there and
[00:33:14] then takes a shot. Stiggers was in the
[00:33:17] right area for the recovery for New
[00:33:19] York.
[00:33:21] >> How Payton relates to every single
[00:33:23] player in the locker room.
[00:33:25] >> Second and 10. Smith steps up. Smith
[00:33:28] looks downfield. Is he going to check it
[00:33:29] down to Brilen Allen? Allen trucks him
[00:33:32] in.
[00:33:34] >> First down New York.
[00:33:37] 11 yds. It's been Allen on this drive at
[00:33:41] the running back spot.
[00:33:44] Smith.
[00:33:45] It's complete. Good enough for a first
[00:33:47] down. It's Garrett Wilson right up there
[00:33:49] over the left guard.
[00:33:52] Smith going for the deep shot.
[00:33:55] [cheering]
[00:33:55] Incomplete.
[00:33:57] Adenai. Mitchell. Sanders. This was
[00:34:00] would be his long for the season.
[00:34:02] Previous long 54. Can he drill it?
[00:34:05] SANDERS
[00:34:08] >> DEAD SOLID. PERFECT.
[00:34:11] >> Second and 10 for Denver. Harvey in the
[00:34:13] back field. [cheering] Fake the handoff.
[00:34:15] That's a deep drop for Nicks. And he
[00:34:17] floats it over to Evan Ingram for a big
[00:34:19] gain into Jets territory.
[00:34:23] And the Broncos operating on the Jets
[00:34:25] end of the field from the 47. Knicks on
[00:34:29] the move underneath Dart to Harvey. And
[00:34:32] then Harvey creates after the catch for
[00:34:35] another Broncos first down. They started
[00:34:38] in the pistol
[00:34:40] and now running backs and wide receiver
[00:34:42] to either side. It's a dump off to
[00:34:44] Harvey. He splits defenders and spun
[00:34:47] down. [cheering]
[00:34:50] Nicks hooks a pass. Enzo
[00:34:54] incomplete. Courtland Sutton took a
[00:34:57] shot. 36-yd attempt for Will Lutz
[00:35:01] [cheering]
[00:35:03] and he nails it.
[00:35:05] Modest numbers so far for Gino Smith.
[00:35:09] Smith in the pocket. Rainbow collision
[00:35:13] broken up. Omar Cooper Jr. with two
[00:35:15] defenders back there on either side.
[00:35:18] [cheering]
[00:35:19] Nicks to throw it on first down. Steps
[00:35:21] up, avoids, tried to tuck and run. The
[00:35:24] rush is coming. waves of rushers and
[00:35:27] Nicks cannot make the connection to Adam
[00:35:30] Prrentice, his fullback. So, a very
[00:35:33] fewest point scored. [cheering]
[00:35:37] Smith trying to change that
[00:35:41] with the deep shot to Garrett Wilson.
[00:35:44] It's complete along the sideline for
[00:35:47] from the gun. Smith
[00:35:50] underneath pass. Bree Hall makes the
[00:35:52] move and gets extra yards after the
[00:35:54] catch. It's brought down just short of
[00:35:57] the 41 by McMillan. Sevenyd pickup.
[00:36:00] Timeout taken. 14 seconds on the clock.
[00:36:04] [cheering]
[00:36:05] It is a running play. It's to Brillan
[00:36:07] Allen. We're down to 9 seconds left.
[00:36:10] Time ticking away. 5 seconds. They're
[00:36:14] trying to line up. 3 seconds and the
[00:36:16] spike with two. He is three of three
[00:36:19] today. [cheering]
[00:36:21] Trying to give the Jets the halftime
[00:36:23] lead. Sanders kick is no good.
[00:36:28] >> Shawn Peyton, a Super Bowl champion with
[00:36:30] the New Orleans Saints now in year four,
[00:36:32] running the Broncos. Smith on first
[00:36:34] down. Catches made by Taylor. They
[00:36:36] started throwing against each other.
[00:36:38] >> Completion rate of 68%. Second and 10.
[00:36:41] Smith in the pocket. It's hauled in by
[00:36:44] Cooper. And then white jerseys just
[00:36:47] converge on the rookie for And now
[00:36:49] Brilen Allen is in there. Motion man is
[00:36:52] Sadiq. It's a toss to Allen
[00:36:56] and Allen gets toppled over. McMillan
[00:36:59] goes low and it pays off. A loss of two.
[00:37:03] Third and 12.
[00:37:06] [cheering]
[00:37:07] Smith
[00:37:09] puts some air under it. Incomplete.
[00:37:11] [cheering]
[00:37:12] Once again, Adonai Mitchell in a matchup
[00:37:15] with McMillan. He's very thoughtful.
[00:37:19] >> He's very intentional.
[00:37:21] >> Fake the handoff. Nicks will step and
[00:37:24] throw. Finds the outlet. Adam Troutman.
[00:37:30] >> He's leading the Jets in that category.
[00:37:33] First down for Denver. Knicks stepping
[00:37:36] throw. IT'S INTERCEPTED.
[00:37:39] PICKED OFF BY THOMAS AND THE JETS TAKE
[00:37:42] OVER.
[00:37:45] Bo Nicks tries to thread the needle
[00:37:49] and it goes the other way.
[00:37:51] It's a team that did not have an
[00:37:53] interception last season. SMITH GOING
[00:37:56] FOR IT ALL. SEPARATION. KNOCKED AWAY.
[00:38:00] BREE Hall releasing and Hunga gets back
[00:38:03] there for Denver. You got to protect the
[00:38:06] ball here if you're Gino. [cheering]
[00:38:08] Shotgun. Smith dials it up underneath
[00:38:11] pass. Crease Hall. It's going to come up
[00:38:13] short.
[00:38:16] Justin Sternad back in there. Sanders
[00:38:19] missed one at the end of the first half
[00:38:21] from 48 yds away. This is a 34 yd
[00:38:23] attempt
[00:38:27] and he's got it.
[00:38:34] >> It's RJ Harvey on the cut back and
[00:38:36] Harvey with a head of steam has got a
[00:38:38] first down lunging his body into Belton
[00:38:41] [music] and Thomas for 12.
[00:38:46] Bailey is working inside.
[00:38:49] Nicks forced out of the pocket and he
[00:38:51] just got to chuck it away.
[00:38:54] Pressure coming. Enagari.
[00:38:57] We'll keep you posted on that big one.
[00:38:58] Cincinnati and Kansas City right now.
[00:39:00] The Jets with the lead. RIPPING THROUGH
[00:39:02] IS BRILLIN ALLEN.
[00:39:05] Strong run across the 35.
[00:39:08] >> He's like, "Uhoh, I got to go." And then
[00:39:09] he ran right into the back of motion man
[00:39:12] is Cooper. It's a give to Allen. He's
[00:39:14] got a hold. And then Allen lost his
[00:39:17] footing at the end as he rolled over.
[00:39:20] Two seconds. One second. They snap it.
[00:39:23] Smith
[00:39:26] trying to stay alive. Smith avoids it.
[00:39:29] HE WILL THROW. INCOMPLETE.
[00:39:33] Allen was the jet in the end zone as for
[00:39:37] Jason Sanders. [cheering]
[00:39:42] Jason Sanders 15. RJ Harvey there to the
[00:39:47] side of Knicks on a second and seven and
[00:39:50] they feed it to Harvey.
[00:39:52] Not quite enough. Tried that spin at the
[00:39:55] last moment as Stevens was holding on.
[00:39:59] >> Just over a minute to go in the third.
[00:40:02] >> Nick step deliver downfield
[00:40:05] AND PAT BRYANT BRINGS IT IN.
[00:40:11] >> [cheering]
[00:40:14] >> On third and long, Nicks tosses it to
[00:40:17] the side, handled by Atkins. And the
[00:40:20] Jets get over there quickly. This is the
[00:40:23] Will Lux 38 y-d attempt, trying to cut
[00:40:26] into the lead. And he does.
[00:40:31] [cheering]
[00:40:32] >> Gino Smith.
[00:40:34] The throw is handled, but it looks a
[00:40:37] little bit short to Sadique.
[00:40:40] Moves to the other side of Nicks. Second
[00:40:42] and 10.
[00:40:45] Nicks
[00:40:47] tosses it to Harvey and once again it's
[00:40:50] been effective. He picks up chunks of
[00:40:52] yards after the catch. Pancaking
[00:40:55] defensive backs downfield. 67 total
[00:40:57] yards for Harvey. First down. Nicks goes
[00:41:00] down at the 31.
[00:41:05] It was either fourth and eight or third
[00:41:07] and 30. The Jets elect for third and 30.
[00:41:10] And Nicks with a flag down again. He
[00:41:12] throws it.
[00:41:14] Jets get over there on Troutman.
[00:41:17] Another penalty marker.
[00:41:20] [cheering]
[00:41:23] >> Reese Hall the running back. Smith the
[00:41:25] quick hitter out to Garrett Wilson.
[00:41:29] [cheering]
[00:41:32] They need a yard. They didn't get it.
[00:41:34] [cheering]
[00:41:35] Broncos fans react as the Denver defense
[00:41:39] has done its job.
[00:41:42] Six and a half to play.
[00:41:45] Nicks out of the gun. Moving pocket.
[00:41:47] Nicks will throw to a spot. It's
[00:41:49] complete to Sutton.
[00:41:51] [cheering]
[00:41:53] Clean pocket. Nick starts one.
[00:41:56] Incomplete.
[00:42:00] trying to hit Bryant. There is some
[00:42:02] blood on the left side of Williams face
[00:42:05] as he took that shot on the return.
[00:42:08] ALLEN TOSSES A MAN DOWN BUT THEN gets
[00:42:12] walloped. Who Funga took the brunt of
[00:42:15] it.
[00:42:17] Shotgun here for Smith.
[00:42:21] Stepping up downfield.
[00:42:25] Broncos believe it's incomplete.
[00:42:28] Mitchell
[00:42:30] the intended target and it is
[00:42:33] incomplete.
[00:42:36] >> What a job by Riley Moss. I mean that's
[00:42:38] a long time cover
[00:42:42] 350 to play with.
[00:42:44] Knicks rush coming. Nicks throws. OOH,
[00:42:48] HAULED IN. TAKING A BIG SHOT. JAYLEN
[00:42:51] WADD ON THE play and a flag down as
[00:42:54] Nicks got hammered.
[00:43:01] Nicks trying to navigate another rally
[00:43:03] out of the pocket. Throws to the
[00:43:05] sideline and it's snatched by Bryant.
[00:43:08] Penalty marker down at the 36 yd line.
[00:43:12] Denver has moved the ball quickly
[00:43:15] into Jets territory now at the 32.
[00:43:18] Nicks put a little mustard on it to
[00:43:21] Harvey. And RJ Harvey after the catch
[00:43:26] continues to do damage.
[00:43:28] [cheering]
[00:43:30] Second and eight for Denver. They snap
[00:43:32] it to Nicks. He will throw. It's
[00:43:35] handled. Bryant trying to break away.
[00:43:37] Tackled inside the five.
[00:43:42] Dane Belton. Coleman in the back field.
[00:43:46] >> On first and goal for the Broncos.
[00:43:49] Handoff. Coleman driving in for the
[00:43:52] touchdown.
[00:43:54] We have seen this movie before.
[00:44:00] Broncos
[00:44:02] go back in front.
[00:44:04] I don't think the Jets let him score,
[00:44:06] but man, that was soft. And by the way,
[00:44:09] that is a potential strategy.
[00:44:12] >> Coleman lines up to the side of Nicks.
[00:44:16] >> NICKS WILL THROW WIDE OPEN. SUTTON. HE'S
[00:44:20] GOT IT.
[00:44:23] Two points on the board. Denver 21, the
[00:44:25] Jets 15.
[00:44:29] [cheering]
[00:44:31] Five field goals today for the Jets.
[00:44:33] That's been all of their scoring. They
[00:44:34] trail 21 to 15. Smith is running. STILL
[00:44:38] GOING.
[00:44:39] AND DUCKS out of bounds in Denver
[00:44:41] territory with a minute 37 to play.
[00:44:45] >> Operating from the Denver 43.
[00:44:48] >> [cheering]
[00:44:48] >> The veteran Gino Smith. He will throw it
[00:44:53] on a line to Cooper.
[00:44:57] >> Shotgun for Smith. He looks. HE THROWS.
[00:45:01] LOOKING FOR IT ALL. INCOMPLETE. FLAG
[00:45:04] DOWN.
[00:45:07] ADAI. MITCHELL.
[00:45:09] The intended receiver.
[00:45:13] Riley Moss there defensively. That's
[00:45:16] interference defense number 21. The foul
[00:45:19] occurred in the end zone. By little the
[00:45:21] ball was in place at the first at the
[00:45:22] one yd line with the first
[00:45:27] >> shotgun for Smith. He wants to THROW IT.
[00:45:30] HE WILL. [cheering]
[00:45:32] TOUCHDOWN
[00:45:34] MITCHELL.
[00:45:40] I mean, MITCHELL HASN'T DONE MUCH all
[00:45:43] game. And then you'll see him just a
[00:45:46] shallow cross there. He hesitates like
[00:45:48] he's going to set a pick for somebody
[00:45:51] from the gun. Nicks
[00:45:54] step and throw going upstairs is Sutton
[00:45:58] for the grab
[00:46:04] from the gun. Rush is coming. Nicks lets
[00:46:06] it rip up IN THE AIR AND CAUGHT LIKE A
[00:46:09] PUNT BY FRANKLIN.
[00:46:15] Crossaw the holder. WILL LUTZ SWEEPS THE
[00:46:19] LEG
[00:46:20] AND CONNECTS.
[00:46:23] BRONCOS GET IT DONE.
[00:46:25] A COME FROM BEHIND 2422
[00:46:28] VICTORY.
[00:46:30] their ability to come through in these
[00:46:32] situations. It must be so fun to be a
[00:46:36] Broncos fan and know when it's a close
[00:46:39] rare visit to the city of brotherly love
[00:46:42] for Jonathan Taylor and the Indianapolis
[00:46:45] Colts as they take on the Philadelphia
[00:46:48] Eagles
[00:46:48] >> like he did on that first play. That's
[00:46:50] where he's the most dangerous Chris.
[00:46:52] >> Yeah, not that distance but in the air.
[00:46:54] We'll look for it as Barkley carries
[00:46:57] >> and Squad Barkley will pick up a few.
[00:47:01] It'll bring up a third down and a couple
[00:47:03] here. And
[00:47:07] >> Milton looking
[00:47:09] and throws incomplete on the run. The
[00:47:12] coverage pretty good over there.
[00:47:18] >> And he's throwing on first down and
[00:47:20] completed. Anthony Gold gets near a
[00:47:23] first down before he is thrown behind
[00:47:25] the eight aole. Those are the things
[00:47:27] that can't happen. Yeah, want to correct
[00:47:29] obviously third and long and Richardson
[00:47:32] going long and incomplete at the 20 yd
[00:47:36] line for PZ Watkins
[00:47:38] but guys who play the game the right
[00:47:40] way.
[00:47:42] >> Back
[00:47:43] to Milton throwing caught and trying to
[00:47:47] work up field Johnny Muntz
[00:47:50] >> after a 49 yd punt and a 15 yd return
[00:47:53] from the 42. Richardson will float one
[00:47:56] and that's Tyler Warren and Warren will
[00:47:59] get across midfield and fall for a first
[00:48:01] down
[00:48:08] into a crowd but he works his way for
[00:48:11] the first down.
[00:48:17] >> He's going to run here after faking and
[00:48:21] short of the first down.
[00:48:27] Richardson has it and throws on target
[00:48:31] at the 10. That's Treadwell for the
[00:48:34] first down catch. Richardson does have a
[00:48:36] rushing touchdown this year and
[00:48:41] HE'S IN TROUBLE. OH, THEY GOT HIM back
[00:48:43] at the 18. Shaylen Carter wouldn't let
[00:48:46] him go.
[00:48:49] >> And good defense from Philadelphia once
[00:48:51] they got the first down. 36-yd try.
[00:48:54] Spencer Schrader. Whoa, that's close. He
[00:48:57] kind of slipped it around that left
[00:48:59] upright.
[00:49:02] >> From the 35. Here he goes. And there he
[00:49:05] is on target down to the 42. Highlemon.
[00:49:09] >> You've got to give yourself an
[00:49:11] opportunity to throw the ball to.
[00:49:14] >> A quick turn, but Barkley ends up with
[00:49:16] it. And Squan stuck there trying to fall
[00:49:19] forward at that 35. upheld by the Colts
[00:49:21] to bring him to a stop and not
[00:49:29] >> Milton is throwing here and the pass is
[00:49:32] deflected and it's fourth down.
[00:49:37] In a hole is Richardson at second and 22
[00:49:42] and hesitates and then completes. It's
[00:49:44] Treadwell again. They got something
[00:49:46] going there
[00:49:48] >> on third and nine.
[00:49:50] handles the low snap. Richardson is
[00:49:53] going to take off and run. Can he make
[00:49:54] it for the first down? He can. Dancing
[00:49:57] around to the 48. Cooper Deene making
[00:50:00] the tackle. And that's good news for the
[00:50:02] Eagles in the bigger picture. Hesitation
[00:50:06] completion. Ball comes out. Was he down?
[00:50:08] Dion Burks. Was it a catch? Let's see
[00:50:11] what they rule.
[00:50:13] That's the Colts 22nd giveaway this
[00:50:17] year. And Barkley will run and get
[00:50:21] across the 41 yd line.
[00:50:24] >> And Tank Bixby is active and available
[00:50:26] for today. Shipley in now. The pass high
[00:50:29] and incomplete at midfield for Devonte
[00:50:32] Smith. His first target, but there is a
[00:50:34] flag down.
[00:50:39] Richardson has a big hole to run and he
[00:50:42] will. First down sliding around the 32.
[00:50:47] Wow. You appreciate that about both
[00:50:50] these guys.
[00:50:50] >> But you get a few years in the league
[00:50:52] and you got to do it or you get labeled
[00:50:53] and there's a pass that is on target to
[00:50:56] Warren who dives and they're going to
[00:50:58] mark him and give him that dive for the
[00:51:00] first down.
[00:51:04] Third and seven. Pressure. Richardson
[00:51:08] reaching for it but incomplete was
[00:51:10] Warren. And good coverage over there.
[00:51:13] Fight. Maybe a couple of theories we'll
[00:51:14] get to throughout this game and the way
[00:51:16] he's handling the situation as the pitch
[00:51:18] goes to Saquon Barkley. Oh, and he's got
[00:51:20] a little bit of running room. And
[00:51:21] Barkley is going to spin for a first
[00:51:24] down up near the 30 yd line.
[00:51:26] >> Now get him out there in space and let
[00:51:28] him make a play.
[00:51:29] >> A 21 yd run.
[00:51:32] This is Elijah Moore and the ball pops
[00:51:35] out at midfield. The Colts have it and S
[00:51:38] Gardner who has no interceptions has a
[00:51:41] fumble recovered.
[00:51:47] Richardson throwing OPEN. GOT HIM.
[00:51:51] TOUCHDOWN INDIANAPOLIS Colts Watkins.
[00:51:56] The other thing running the football
[00:51:57] will do for you. You start running. You
[00:51:59] get this fake out here. We're the
[00:52:01] running back. And now all of a sudden I
[00:52:03] can get across on the post oneonone with
[00:52:06] the best corner. That's Mitchell over
[00:52:09] the top right there.
[00:52:12] a couple there and a big touchdown.
[00:52:16] >> Barkley carries and they were moving the
[00:52:18] ball last time next year in the draft.
[00:52:21] Eagles will have two.
[00:52:24] Milton
[00:52:27] trying to get out of trouble and run
[00:52:29] down at about the 36 by the rookie
[00:52:31] linebacker CJ Allen to rally and win
[00:52:34] last Sunday in Arizona. Couple of
[00:52:36] interceptions and
[00:52:38] a tough defeat.
[00:52:40] has that at the 15 and Anthony Cole
[00:52:44] working his way now up the sideline
[00:52:46] pointing out blockers and flipped into
[00:52:48] the air but what a return man who kicked
[00:52:52] it tackled him.
[00:52:56] Richardson keeps on third and two and
[00:53:01] has the first down. He'll probably let
[00:53:04] this clock run to the two-minute
[00:53:05] warning. in control of this as are
[00:53:09] >> these Eagles. Cowboys on a buy. Colts
[00:53:12] trying to add to their lead and
[00:53:13] Richardson
[00:53:15] is going to keep
[00:53:18] and short of the first down.
[00:53:24] >> Inside handoff to Ashton Dulan, the
[00:53:27] receiver. First down inside the 10 and
[00:53:31] near the 5 yd line before being shoved
[00:53:33] back. A creative call and the Eagles
[00:53:35] will have to use another timeout, but
[00:53:38] it's going to be a first and goal.
[00:53:42] Richardson
[00:53:44] in a crowd throws open. Touchdown Colts.
[00:53:48] Anthony Gold was alone
[00:53:51] >> until this game where he's been
[00:53:53] inconsistent at best.
[00:53:56] >> Gets rid of it and intercepted at the
[00:53:58] 35. The Colts with AJ Hy the takeaway.
[00:54:10] shaking off and that's caught. The
[00:54:13] Eagles miss a chance for a pick.
[00:54:15] Treadwell has it. Flips to Tyler Warren,
[00:54:18] but it looked like it was going to be
[00:54:20] intercepted. Appreciate about this lead.
[00:54:24] >> Taylor will get to the 43 yd line.
[00:54:30] And the timeout
[00:54:34] from 61 yds away.
[00:54:38] And it's off the mark after all that.
[00:54:55] Richardson with room to run forward.
[00:54:57] Gets the first down and inside the 20 to
[00:55:01] about the 17 yd line. It'll be a first
[00:55:03] down. DJ Giddens is in his running back.
[00:55:08] Extra pressure coming. His throw is on
[00:55:10] target for a first down. That slot
[00:55:12] receiver Anthony Gold.
[00:55:14] 10 touchdowns this season. Looks like
[00:55:16] they are going to direct snap it to
[00:55:19] Tyler Warren who gives to Richardson
[00:55:21] who's going TO PITCH TO TAYLOR AND
[00:55:23] THAT'S A COLT TOUCHDOWN.
[00:55:25] Jonathan Taylor
[00:55:27] on the back end after it seemed like
[00:55:29] everybody touched it on the Colt
[00:55:30] offense.
[00:55:31] >> Great design, fun design
[00:55:34] and now you've got all these athletes
[00:55:36] out there including the quarterback. I
[00:55:38] mean, you tell me who you're You got to
[00:55:40] go out there in tough situations like
[00:55:43] this and go show what you're made of
[00:55:45] from a competitive standpoint and fight
[00:55:47] to the finishes. That pass is complete
[00:55:49] for a first down to Mai Lemon on those
[00:55:52] two plays.
[00:55:56] >> Needs something big and the pass is
[00:55:58] caught. Cooper short of the first down
[00:56:01] and need to get to that 21 yd line on
[00:56:03] fourth down.
[00:56:05] six of 20 overall.
[00:56:09] >> Pass throwing and he was falling back
[00:56:12] with the pressure through off his back
[00:56:14] foot. Enjoying his first career three
[00:56:18] touchdown game in the NFL. Taylor has
[00:56:21] that pitch and has a nice first half
[00:56:24] with a nifty move to the 45. His best
[00:56:27] touchdown day as a pro.
[00:56:31] Throws and completes another one. That's
[00:56:34] a first down catch to Ashton Doulan
[00:56:36] continuing to tack on the time of
[00:56:40] possession advantage.
[00:56:42] And look at Richardson casually get out
[00:56:44] OF IT AND COMPLETE THE PASS. HE doesn't
[00:56:47] mind traffic in the pocket.
[00:56:52] Richardson
[00:56:54] endzone
[00:56:56] and almost intercepted by Coopert. He
[00:56:59] probably should have had two shots
[00:57:00] today, but they did the first part of
[00:57:03] what they wanted. Two up the clock. And
[00:57:06] there's the second half of that field
[00:57:08] goal by Spencer Schrader is good.
[00:57:12] He's been non-existent in this game.
[00:57:14] >> And he's going to be sacked. Milton
[00:57:17] could not escape.
[00:57:22] Only 133 yds for the Eagles and more
[00:57:24] than double in time of possession as
[00:57:26] Milton is in trouble again. And he's
[00:57:28] going to be thrown down again. This time
[00:57:31] it's Lu.
[00:57:33] >> Football player. He's leading his
[00:57:34] football team right now.
[00:57:37] >> Over 90 yds rushing
[00:57:40] today as that is thrown behind Tyler
[00:57:43] Warren. But he snatched that thing away
[00:57:46] from Cooper Dean
[00:57:48] based on the seasons that these teams
[00:57:50] have had or at least the one loss
[00:57:52] record. Richardson and that was altered,
[00:57:57] deflected as he tried to get it
[00:57:59] downfield. It'll be fourth and seven.
[00:58:02] You can see what he's done so far.
[00:58:04] Missed that 61 y which was right before
[00:58:07] the half. He had the distance then he
[00:58:09] has it now but off the mark. So it makes
[00:58:11] you wonder his health in the long range
[00:58:14] picture
[00:58:15] as McGee will complete short. It's like
[00:58:19] right at the first down marker. Didn't
[00:58:22] really run the ball much. He probably
[00:58:23] needed to do more of that. He only ran
[00:58:25] it twice himself and that's good enough
[00:58:27] to Zach for a first down.
[00:58:30] That tells you something. One timeout
[00:58:33] remaining. Philly.
[00:58:37] >> Tanner McGee waiting patiently. Throws a
[00:58:40] little bit behind, but the catch is
[00:58:43] made. That's CVY two. Got to snap it.
[00:58:46] McGee they do in time. He's looking and
[00:58:49] the Pulse defense closes the door
[00:58:54] with a sack and a shut out and a cascade
[00:58:57] of booze as you would expect from the
[00:58:59] crowd in Philadelphia.
[00:59:01] Understandable in this circumstance as
[00:59:04] the Eagles are blanked, but what a game
[00:59:06] for Anthony Richardson.
[00:59:08] >> Yeah, it was a great game for Anthony
[00:59:10] Richardson. so much fun for him and he
[00:59:12] just continues to say, "Hey guys, you
[00:59:14] need to consider me Indianapolis as your
[00:59:17] new starting quarterback."
[00:59:20] >> Jonathan Taylor comes back to
[00:59:23] December in Baltimore. A perfect
[00:59:26] afternoon as the Ravens try to write the
[00:59:28] ship against Tampa Bay quarterback Baker
[00:59:30] Mayfield and the Buccaneers who are
[00:59:33] trying to find a way down the playoff
[00:59:35] path in the NFC South. Nobody can
[00:59:37] believe he's a rookie. over the middle
[00:59:40] and save flowers on the run and into
[00:59:42] Buccaneer territory with a first down.
[00:59:47] >> Second and 10. Gett feathers this one
[00:59:51] juggled but caught by Matt Hner inside
[00:59:54] the 10 and it's first and goal Ravens
[00:59:56] inside the five.
[01:00:00] >> PLAY ACTION. BR WIDE OPEN IN THE END
[01:00:03] ZONE. JOSH QUAVVIS WITH A RAVENS
[01:00:06] TOUCHDOWN.
[01:00:11] Los Angeles Rams and Shawn McVey, right?
[01:00:13] You're going to wiggle it here. You're
[01:00:14] going to go up and you're going to block
[01:00:15] the linebacker. You're the lead back,
[01:00:17] but this time you're going to fake the
[01:00:19] block and then break to the flat. So,
[01:00:21] just a great job. We're talking about
[01:00:22] Josiah Troder. There's an example right
[01:00:24] there where you're you're you're a
[01:00:26] downhill aggressive linebacker and a
[01:00:28] great play call play design by Declan
[01:00:31] Doyle to take a take Riley Patterson
[01:00:35] >> for the extra point.
[01:00:37] And a kick by Patterson is no good. He
[01:00:41] missed it wide to the right. His second
[01:00:43] miss. [cheering]
[01:00:47] >> Third and four. Pressure comes to the
[01:00:49] sideline. Batted away by Hamilton. Bower
[01:00:53] sharp. The intended target, but Kyle
[01:00:55] Hamilton.
[01:00:59] >> Third and five. Fourman pressure.
[01:01:01] Brousette with nobody open. Checks it to
[01:01:03] Hill. Justice Hill on the sideline and
[01:01:06] he is banged out of bounds short of the
[01:01:09] first down. Pitched by that Tampa Bay
[01:01:11] defense Ryan Eckley to put it away. Wow.
[01:01:15] Line drive punt taking off all the way
[01:01:18] back to the sixyd line as Johnson. Pez
[01:01:21] Johnson lost THE FOOTBALL. IT ENDS UP
[01:01:23] WITH BALTIMORE.
[01:01:30] [cheering]
[01:01:34] Third and goal. Brassette
[01:01:37] >> floating back of the END ZONE. THE CATCH
[01:01:39] BY JACOBE LANE, BUT OUT of bounds.
[01:01:44] And give him some some dabs there
[01:01:46] because that that's a great job by that
[01:01:48] group going out there and holding them
[01:01:50] to three points.
[01:01:50] >> And a nine nothing lead for the Ravens
[01:01:54] just
[01:01:59] >> and the fourth carry for Irving on this
[01:02:01] drive. and an opening just tripped up
[01:02:03] after he gets the first down in Ravens
[01:02:05] territory at the
[01:02:08] Mayfield to throw. Short toss. Irving
[01:02:11] with another touch and Irving down
[01:02:13] inside the 40.
[01:02:17] Hotton in motion. [cheering]
[01:02:19] Play action. Baker over the middle. Wide
[01:02:23] open is Sharp. First down and more. And
[01:02:25] Sharp down at the 17 yd line of
[01:02:27] Baltimore. Marlon Humphrey on the tackle
[01:02:29] after the
[01:02:31] First and 10. Mayfield short toss with
[01:02:35] the catch and down to the nine. Bucky
[01:02:38] Irving back out there. Allison Williams.
[01:02:41] [cheering]
[01:02:44] Mayfield pressured. Rocoan Smith.
[01:02:46] Mayfield able to throw and he gets it to
[01:02:49] THE END ZONE. IT'S A TOTAP TOUCHDOWN FOR
[01:02:52] TED HURST THE THIRD
[01:02:55] of this offense. But here's the one
[01:02:57] thing that you can't draw on a board.
[01:02:59] You can't do that with a lot of
[01:03:01] quarterbacks. That that's just Baker
[01:03:03] Mayfield being Baker Mayfield. I mean,
[01:03:05] he is
[01:03:10] >> to the sideline and a big hit by Alexand
[01:03:19] Pocket collapsing. Slings it FOR Z
[01:03:21] FLOWERS. FLOWERS OUTSIDE the 25 and the
[01:03:24] BALL POPS OUT. THE BALL IS OUT AND IT'S
[01:03:26] RECOVERED BY TAMPA BAY. TAIKI SMITH
[01:03:29] RIPPED IT OUT AND JOSIAH TRODER GRABBED
[01:03:32] IT.
[01:03:36] [cheering]
[01:03:37] Mayfield over the middle. It's a Bua and
[01:03:40] a first down to the Baltimore 45.
[01:03:43] [cheering]
[01:03:45] Third and eight at the 43. MAYFIELD
[01:03:48] UNDER PRESSURE DOWN HE GOES.
[01:03:54] Walker in motion.
[01:03:57] Play action. Brassette to Walker. Turns
[01:04:00] up field and a first down. Out of bounds
[01:04:02] at the 31 yd line.
[01:04:06] >> 180 was not.
[01:04:07] >> Second and five of the 36. It's Justice
[01:04:09] Hill. And Hill with a burst. And there's
[01:04:12] THE SPEED. JUSTICE HILL ON THE RUN
[01:04:16] INSIDE THE 10. AND FINALLY DOWN AT THE
[01:04:18] FIVE.
[01:04:20] Second and goal for the Ravens from the
[01:04:23] four yd line. And it's Derk Henry with
[01:04:26] the carry, plowing forward into the end
[01:04:28] zone. His 12th rushing touchdown of the
[01:04:31] year and the Ravens tack six more onto
[01:04:35] the lead from the 35 yd line. First down
[01:04:38] and 10 for Baker Mayfield. And Tampa Bay
[01:04:41] trying to double up here as they won the
[01:04:43] toss and Hurst breaks free. Kept his
[01:04:45] feet in bounds and Hurst all the way
[01:04:47] down inside the Ravens 35. A pickup of
[01:04:51] 32. And that's quite the start to a
[01:04:53] two-minute drill. What can they do with
[01:04:55] these final 30 seconds of counting?
[01:04:58] Mayfield short toss, juggling catch made
[01:05:02] by Hurst. That's a first down to the 20
[01:05:04] and the timeout is used with 25 seconds
[01:05:07] remaining.
[01:05:09] One timeout left for Tampa Bay.
[01:05:12] Mayfield
[01:05:14] under pressure LOOKING BACK. ALL ALONE
[01:05:17] in the end zone. It's Jaylen McMillan.
[01:05:21] WHAT A TIME FOR HIS first catch of the
[01:05:24] year. It's a touchdown for Tampa Bay.
[01:05:27] >> Just that coverage, right? I mean,
[01:05:28] there's there's got to be
[01:05:32] not sure exactly who it's going to be
[01:05:34] that needed to stay in the middle of the
[01:05:36] field. So maybe that one needed to hit
[01:05:38] the ground and not risk having that muff
[01:05:40] punt.
[01:05:41] >> Played hand off to Justice Hill and Hill
[01:05:44] ON THE RUN. HILL UP THE SIDELINE into
[01:05:47] Buccaneers territory at the 45 yd line.
[01:05:50] Was it?
[01:05:52] >> And now third and 10. They bring
[01:05:53] pressure. Quick toss and it's off the
[01:05:55] hands of Flowers. Incomplete.
[01:05:58] >> The pressure heated that play up a
[01:06:00] little bit.
[01:06:04] >> Mayfield clean. Zips that one. What a
[01:06:07] pass. And Ted Hurst the third with his
[01:06:09] fourth catch of the afternoon. He's got
[01:06:10] a first down.
[01:06:15] >> They bring pressure. It's picked up.
[01:06:17] Mayfield throws it short. Hotton there.
[01:06:19] The safety valve for Mayfield all the
[01:06:22] way to midfield before Ethan Burke can
[01:06:24] bring him down.
[01:06:27] [cheering]
[01:06:28] Fourth and three. Mayfield. PRESSURE
[01:06:31] COMES AND HE'S DOWN. TRENTON Simpson
[01:06:35] with the drive ending sack.
[01:06:39] >> On that last one, Bucky Irving, you
[01:06:40] can't go down and chop. You got to stand
[01:06:42] up, keep your feet square up, and block
[01:06:44] that linebacker coming.
[01:06:45] >> Andrews twisting away. He's got a first
[01:06:48] down at the Buccaneer 38 yd line.
[01:06:51] >> It's stopped because of drops and pre-
[01:06:53] snap penalties.
[01:06:54] >> Third and 19.
[01:06:56] Brlette to the sideline. It is caught.
[01:07:00] What a catch by Jacobe Lane. Traffic
[01:07:03] everywhere now. He's short of the first
[01:07:05] down at the 31. Third down and 10 from
[01:07:08] the 41.
[01:07:11] Ret
[01:07:13] sideline. It's Andrews who fumbles the
[01:07:15] football. Scooped up by MCCOLLUM DOWN
[01:07:17] THE SIDELINE. ZION MCCOLLUM ON THE RUN.
[01:07:20] HE'LL TAKE IT ALL THE WAY FOR A TAMPA
[01:07:22] BAY TOUCHDOWN.
[01:07:28] It It's out and I think there's plenty
[01:07:30] of time for it to be considered a catch.
[01:07:34] Catch. One, two, steps. The ball bounces
[01:07:36] right on the sideline. Somehow stays in
[01:07:39] bounds. But the fatu Melofanu is the one
[01:07:43] who makes the hit and jars the ball
[01:07:45] loose.
[01:07:46] >> Gosh, what a tough season for Mark
[01:07:47] Andrews and some critical moments with
[01:07:49] plays.
[01:07:50] >> And what a tough bounce if you're a
[01:07:52] Ravens fan that
[01:07:53] >> trash talk while I'm playing. So anytime
[01:07:55] he's conditioning conditioning, he's the
[01:07:57] happy.
[01:07:58] >> Second and 10. Screen set up well to
[01:08:00] Justice Hill. Hill with a first down and
[01:08:01] ducks out of bounds near midfield.
[01:08:04] Third down and seven.
[01:08:07] Pressure coming. Brette dancing away,
[01:08:10] throws to the sideline. Flowers with the
[01:08:12] catch, BREAKS THE TACKLE. ZAY FLOWERS ON
[01:08:15] THE RUN. FLOWERS HOPPING THROUGH ANOTHER
[01:08:18] TACKLE FOR A RAVENS TOUCHDOWN.
[01:08:23] And a ROUGH DAY FOR ZAY. Just got a
[01:08:25] little bit better as the Ravens regain
[01:08:27] the lead.
[01:08:30] He's coming out of the inside of the
[01:08:31] slot, but look at the pressure that
[01:08:33] Tampa Bay gets and how Jacobe has to
[01:08:36] navigate that pocket. And then as he
[01:08:38] steps up, he finally finds Zay Flowers.
[01:08:40] And a great run after the catch. And
[01:08:42] that was one of the the big things here
[01:08:43] today, that run after the catch by Zay
[01:08:46] Flowers and going up against this
[01:08:47] defense.
[01:08:50] And once again, Zay Flowers, his fifth
[01:08:52] game with 100 yardds or more and at
[01:08:55] least one touchdown.
[01:08:57] Third and 24. [cheering] Fourman
[01:09:00] pressure. Mayfield will check it short
[01:09:02] to Williams. And Williams breaks the
[01:09:05] tackle. Breaks a second. Good run after
[01:09:07] catch by Josh Williams. Still short.
[01:09:11] Eric Henry is the back play action.
[01:09:14] Brousette backside pressure hit as he
[01:09:16] throws. Floating it for Lane and A
[01:09:17] FINGERTIP GRAB. JACOBE LANE PULLS IT IN.
[01:09:22] MELONDU in coverage all the way down to
[01:09:25] the Tampa BAY 32. A 45 yd gain. 10 to
[01:09:29] Analone on the sideline.
[01:09:32] Cette sets up the screen. It's the tight
[01:09:35] end Hner and Hner twists his way for a
[01:09:39] first down to the six-yd line. Went
[01:09:42] through Mohamd and Smith to pick up
[01:09:44] eight quartet
[01:09:47] on the roll to THE END ZONE. OPEN FOR
[01:09:51] THE CATCH. IT'S A TOUCHDOWN.
[01:09:54] THE SECOND TODAY FOR JOSH QUIS.
[01:09:59] You've got everybody in and you don't
[01:10:01] have Alex Analone in there, right?
[01:10:04] Afatu Malfano is the guy that's in kind
[01:10:06] of playing that position. Not that big
[01:10:07] nickel anymore. Somebody
[01:10:11] >> and Tucker the carry. Plenty for the
[01:10:13] first down for Tampa Bay to the 48 yd
[01:10:16] line.
[01:10:19] Tucker off the fake. Mayfield floats it
[01:10:22] to Williams DOWN THE SIDELINES. JOSH
[01:10:25] WILLIAMS INSIDE THE 15 AND OUT OF
[01:10:28] BOUNDS.
[01:10:31] Mayfield
[01:10:33] for the END ZONE. IT'S HURST AND TED
[01:10:36] HURST the third with his SECOND
[01:10:39] TOUCHDOWN TODAY. And the Buccaneers are
[01:10:42] very much alive in Baltimore.
[01:10:44] >> Change of direction. We talked about him
[01:10:45] kind of that that true ex-wide receiver,
[01:10:47] the big tall guy that will work on the
[01:10:48] outside. But watch this change of
[01:10:50] direction by Ted Hurst.
[01:10:52] >> That is really nice. Great separation
[01:10:54] away from Tay Tampa Jr. And they're
[01:10:56] really going after TJ Tampa coming in
[01:10:58] for Nate Wiggins.
[01:11:01] Mclofflin
[01:11:03] for the extra point. AND IT'S BLOCKED
[01:11:06] RIGHT UP THE GUT. ETHAN BURKE with the
[01:11:08] block. SCOOPED UP ON the play. U
[01:11:14] looking for some space DOWN THE
[01:11:16] SIDELINE. HANDS IT OFF TO BURKE. AND
[01:11:19] BURKE BACKS HIS WAY INTO THE END ZONE.
[01:11:27] >> [cheering]
[01:11:33] >> Right in the middle of the field, Ethan
[01:11:35] Burke elevates over the A gap.
[01:11:41] The thing I like the most is it's Ethan
[01:11:43] Burke that's down there at the end. So,
[01:11:44] the guy that blocks it, the big man who
[01:11:47] blocks it is in that convoy coming down
[01:11:49] the sideline and it pays off.
[01:11:55] I tell you, there's something back here,
[01:11:57] right? So, you look at you really kind
[01:11:59] of fine-tune everything that you've
[01:12:01] learned over the last month, and you can
[01:12:02] see the execution is a lot crisper here
[01:12:04] this afternoon. Third and 14, just a
[01:12:06] four-man rush. Gett throws for the
[01:12:09] sideline, defender fell down. Lane
[01:12:11] paying
[01:12:13] off with the spin and the catch in front
[01:12:15] of Jacob Parish, who slipped a pick up
[01:12:18] from 20 and a Ravens first down.
[01:12:24] Play action. Versett's in trouble.
[01:12:26] Deflected and it's intercepted.
[01:12:29] Aluadin Muhammad
[01:12:31] with the tip pick.
[01:12:34] [cheering] Fourth and three. OVER THE
[01:12:36] MIDDLE. JUNGLING catch is made by Jaylen
[01:12:40] McMillan. And the Buccaneers hopes
[01:12:42] continue.
[01:12:48] Mayfield. Here's Ibuka on the move.
[01:12:51] Yanked down at the 32 yd line. Second
[01:12:56] down and four shy of the 25. Mayfield
[01:13:00] sideline caught and Bua out of bounds.
[01:13:04] First down at the 20.
[01:13:07] [cheering]
[01:13:09] First and 10. They bring late pressure.
[01:13:11] It's picked up by Irving.
[01:13:13] >> Hton breaks a tackle. Hotton inside the
[01:13:16] 10. Clock will run. And he's down at the
[01:13:18] nine. Fourth down and goal. [cheering]
[01:13:22] Mayfield with pressure coming. Eludes
[01:13:25] the rush. Mayfield to the end zone.
[01:13:29] DIVING CATCH IS MADE. TOUCHDOWN.
[01:13:32] KADETON.
[01:13:33] AND THE TAMPA BAY BUCCANEERS WITH A
[01:13:36] WALK-OFF WINNER IN BALTIMORE.
[01:13:40] >> What a heartbreaker for the Ravens and a
[01:13:43] thriller for the Bucks. Off to Los
[01:13:45] Angeles now.
[01:13:47] After reviewing the play, the receiver
[01:13:49] maintained control of the ball in the
[01:13:51] end zone. Touchdown. We don't have
[01:13:53] control.
[01:13:56] >> And Baker Mayfield
[01:13:59] pulls this one out on the final play of
[01:14:04] the game, sending the Ravens
[01:14:08] to their eighth straight loss.
[01:14:12] >> Welcome to Detroit. Jared Goff and the
[01:14:14] Lions [music] getting start to take on
[01:14:17] Cam Ward and the Titans.
[01:14:22] >> Third down and five. There's St. Brown
[01:14:26] and Alvin Ross. St. Brown has a Lions
[01:14:28] first down. Picks up six.
[01:14:31] >> Had some success. Trey McBride, Jacobe
[01:14:33] Brassette and now he's here wrecking
[01:14:35] shop with this Lions offense. There's
[01:14:37] Vaky.
[01:14:40] Sion Vaky out to the 49 yd line. Gain of
[01:14:43] 13. Vaky in his third season out of
[01:14:46] Utah. Normally backs up Jane near Gibbs.
[01:14:49] Faith to Vaky. GOFF GOING DEEP.
[01:14:54] IT IS CAUGHT.
[01:14:56] TOUCHDOWN. JAMESON WILLIAMS. THIS TIME
[01:15:00] HE MAKES THE CATCH.
[01:15:03] >> Of course, Jir Gibbs a touchdown
[01:15:05] machine. It's G ON THE SNEAK. HE'S IN.
[01:15:09] TOUCHDOWN, Darren G.
[01:15:17] >> As I said, really enjoy seeing that.
[01:15:20] Pick draws it right back up, dials it up
[01:15:22] for Jameson Williams. He gets down
[01:15:24] there. Jared Goff tops it off with the
[01:15:27] touchdown. But again,
[01:15:29] >> third down and 10 for Ward and the
[01:15:31] Titans. Penalty flag is thrown as Ward
[01:15:36] is taken down.
[01:15:38] There was a flag. Derek Moore has been a
[01:15:42] sack machine. Such a important part of
[01:15:45] the Kansas City Chiefs when they won the
[01:15:47] Super Bowl and now he can be a big
[01:15:48] contributor for the Lions.
[01:15:51] Out of the back field here is Pacheco.
[01:15:55] >> We're used to seeing this from him with
[01:15:57] Kansas City.
[01:15:59] >> 5 yd line for a first down.
[01:16:04] Do throws near sideline. St. Brown,
[01:16:09] he made the catch.
[01:16:11] >> It's a first down catch by St. Brown.
[01:16:14] And now Goth to THE END ZONE FOR ST.
[01:16:17] BROWN. IT IS PULLED THE TOUCHDOWN.
[01:16:25] >> The ball on the field stands. It is a
[01:16:26] touchdown for Amar St. Brown.
[01:16:32] rule, but he did get both feet in bounds
[01:16:35] with possession.
[01:16:39] >> They're down and seven for Solids
[01:16:41] Titans. Pass is complete to Matter and
[01:16:45] he picks up a Tennessee first down.
[01:16:51] >> Second down and 12. It's Pard. Pard
[01:16:54] across midfield
[01:16:56] and Pard stopped just short.
[01:17:00] and Kirby Joseph. They're now back into
[01:17:02] the game. They're playing great football
[01:17:04] for him.
[01:17:06] >> Settle down at 15 as Ward swings it.
[01:17:08] >> What a throw. And it's caught by the
[01:17:10] tight end Helm.
[01:17:13] >> Brian Branch. I said, most valuable
[01:17:15] player on their defense. You're able to
[01:17:17] now blitz more. You get bl more blitzes,
[01:17:19] you can get the sacks. On the 10th play
[01:17:21] of the drive, a diving catch made by
[01:17:24] Man, that is unacceptable. So, it's a
[01:17:27] first down for the Titans from the Lions
[01:17:29] 12.
[01:17:31] Catches made by Gunnar Helm. Taken down
[01:17:35] inside the five.
[01:17:37] >> Don't be surprised if you see Cam Ward
[01:17:40] run the football. He has five rushing
[01:17:42] touchdowns on the season.
[01:17:45] >> Ward throws and is caught by Cardell
[01:17:49] Tate for a Titans touchdown.
[01:17:53] Becomes a pick route. So you have the
[01:17:55] two defenders. You take one step up and
[01:17:57] then knife inside Carnell Tate. There's
[01:17:59] no way for Roger Mccur to stop that.
[01:18:06] >> Jameson Williams. Williams has blockers.
[01:18:09] >> Nice hustle,
[01:18:10] >> but he is tackled.
[01:18:12] Couple yards shy of a first down by
[01:18:14] Faulk. KJ Osborne out of your Albamada.
[01:18:18] The U. He's back deep. Let's fake THE
[01:18:22] THROW BY FOX TO THE NEAR SIDELINE IS
[01:18:25] CAUGHT.
[01:18:31] >> Lefty backfield for Detroit as Goff
[01:18:35] fires. It is complete to St. Brown
[01:18:38] and he picks up the Lions first down as
[01:18:41] the clock rides towards the two-man war.
[01:18:44] >> They got the rush going the secondary.
[01:18:46] They cover their guys and it forces a
[01:18:48] third and long for the Lions.
[01:18:50] Third down and 10. Pressure on G.
[01:18:54] >> It's Jacob Martin.
[01:18:56] >> And then almost had a sack there.
[01:18:58] Forcing this very long field goal for
[01:19:00] the Lions.
[01:19:01] >> 58 yd attempt.
[01:19:04] Bates career long is 59
[01:19:07] from 58. It is straight through. He made
[01:19:10] that one with ease, didn't he?
[01:19:14] >> From the 34. Ward complete on first
[01:19:17] down. And then Tate able to break free
[01:19:20] into Lions territory.
[01:19:23] They are out of timeouts
[01:19:25] from the Lions 42.
[01:19:28] Ward takes off.
[01:19:31] So they're in field goal range. He's
[01:19:33] chased out of bounds by Devin White.
[01:19:37] >> They understand the situation as well.
[01:19:39] Don't allow a quick throw to the end
[01:19:41] zone.
[01:19:43] >> Pass is caught. Potter picks up a first
[01:19:46] down. field goal will make it a one-sore
[01:19:48] game. You get the ball first in the
[01:19:50] second half. They leave the offense on
[01:19:52] the field. It's held once again.
[01:19:56] And now the field goal unit comes out.
[01:19:59] So they get a little closer.
[01:20:00] >> Yeah.
[01:20:05] >> Sly connects from 31.
[01:20:08] >> So Tennessee within seven.
[01:20:13] Nine and three Lions
[01:20:16] going for win number 10 on the season.
[01:20:20] Here's Chestnut from the one
[01:20:25] out across THE 30. STILL GOING. Julius
[01:20:27] Chestnut finally taken down after
[01:20:30] crossing the 45. Titans unable to
[01:20:33] capitalize. They have scored on their
[01:20:34] last two possessions. Now the fake to
[01:20:37] Vaky and then it's Vaky out of the back
[01:20:40] field with the reception
[01:20:43] and a gate of nine on first down for
[01:20:45] Sior Vaky the other running back active
[01:20:49] today.
[01:20:52] >> Fake to Pacheco
[01:20:54] and then Do throws it is complete to La
[01:20:57] Porter
[01:20:58] picks up the first down and some more.
[01:21:02] This offense is is too tough to just try
[01:21:05] and focus on one player to stop.
[01:21:07] >> There's Pacheco up the middle
[01:21:10] with the push. Close to another Lions
[01:21:13] first down. Time for a game break to Los
[01:21:15] Angeles. Mike,
[01:21:17] >> I don't know if he still has that in
[01:21:18] him, but he definitely has that violent
[01:21:20] run nature in him still.
[01:21:22] >> Third down and three. Touchdown.
[01:21:24] >> Off to THE END ZONE. TOUCHDOWN, JAMESON
[01:21:27] WILLIAMS.
[01:21:32] >> [cheering]
[01:21:38] >> There's Jameson Williams running it
[01:21:40] right to the end zone. [cheering]
[01:21:44] Titans start from the 26.
[01:21:46] Ward
[01:21:49] pass and it's complete to matter for a
[01:21:52] Titans first down.
[01:21:58] >> Third down and 10.
[01:22:00] Ward
[01:22:02] >> working for his tight end Bellinger.
[01:22:04] Incomplete.
[01:22:05] >> February 13th.
[01:22:08] >> Two months from today.
[01:22:10] Here's Goff on first down complete. Jame
[01:22:13] Williams across midfield
[01:22:16] into Titans territory.
[01:22:19] >> Dedicated to ending the public health
[01:22:21] crisis of youth suicide. He told me this
[01:22:23] morning it is all about making sure no
[01:22:25] one feels alone.
[01:22:27] >> All right. Thanks, Megan. Great stuff
[01:22:29] from
[01:22:30] >> pass interference defense number 25
[01:22:35] automatic first down.
[01:22:36] >> That's on Joshua Williams. You
[01:22:38] >> kind of get inside his head. You
[01:22:39] understand what a great human he is. And
[01:22:41] it makes total sense why he's such a
[01:22:43] phenomenal linebacker.
[01:22:45] >> Third down and three. Shane Brown.
[01:22:48] >> What a catch.
[01:22:49] >> Able to make the catch and hang on for a
[01:22:52] Lions first down. Great work by Alro.
[01:22:55] Love that.
[01:22:57] Second and goal. HERE'S JAMESON WILLIAMS
[01:23:00] INTO THE END ZONE. HIS SECOND TOUCHDOWN
[01:23:03] TODAY.
[01:23:08] >> Just too easy. You're going to watch a
[01:23:10] fly sweep, jet sweep, whichever one you
[01:23:13] want to call it.
[01:23:15] Jameson Williams breezes into the end
[01:23:19] zone. Uses that speed to get outside.
[01:23:22] Third down and one for the Titans.
[01:23:25] Fake to Pard.
[01:23:27] Ward complete. Gunner Helm picks up a
[01:23:31] Tennessee first down.
[01:23:33] >> Today it's been really tough for this
[01:23:34] Titans offense. Sticky coverage all
[01:23:37] around by the Lions.
[01:23:39] >> Third down and nine.
[01:23:42] Ward taken down back at the 35 yd line
[01:23:45] by DJ Wanom. 21-point lead for the
[01:23:49] Lions. Second down and eight.
[01:23:53] Pass is complete. St. Brown. First down.
[01:23:56] Still going. Finally tackled by Hill.
[01:24:02] >> Golf on third and seven.
[01:24:05] >> Pass broken up. Attentioned for St.
[01:24:07] Brown. Joshua Williams.
[01:24:14] >> There's Pard up the middle.
[01:24:16] Good second effort by Pard
[01:24:22] and Ward's pass is caught. Tate
[01:24:26] down to the 25
[01:24:28] for a first down.
[01:24:31] And now Ward to the near side matter. Of
[01:24:35] course, out of bounds by Mcru. He knows
[01:24:37] exactly what he's looking for and the
[01:24:39] character of the players that he brings
[01:24:41] in. Players love him. Ward inside the
[01:24:44] 10, the five.
[01:24:46] and then steps out of bounds
[01:24:49] at the Lions three yd line. Ben Johnson,
[01:24:52] it's a head coach. Kelvin Shepard on his
[01:24:55] way to being a head coach.
[01:24:57] >> Second down and one. It's Pardon.
[01:25:01] >> And this offense, the way that they're
[01:25:02] running, just watch the blocking up
[01:25:04] front as they get a hat on a hat. That's
[01:25:06] what we always say. Get a hat on a hat.
[01:25:08] Offensive lineman picking up the
[01:25:09] linebackers. He's going to get the
[01:25:11] completion. The offense has been it's
[01:25:14] like they haven't missed Jir Gibbs,
[01:25:15] right? It's been outstanding for him.
[01:25:18] >> Fires on first down. It's complete to
[01:25:20] St. Brown.
[01:25:21] >> Kyle Shanahan gets hired in 2017 and he
[01:25:25] said, "We went through two years of
[01:25:26] growing pains,
[01:25:27] >> right? Started 0 and9."
[01:25:28] >> Yep.
[01:25:30] >> One of them I can't see him Lions,
[01:25:32] Vikings, Bears. Oh my. But anyway, I
[01:25:34] can't see any one of them just kind of
[01:25:36] ripping off three wins in a row in the
[01:25:38] division. There's Jameson Williams
[01:25:41] finally cut down
[01:25:43] at the 23 yd line of the Titans. A catch
[01:25:47] and run of the wide receiver group and
[01:25:50] love to see him continue to rise and
[01:25:51] perform well. Eight different lion who
[01:25:53] has caught a pass from Goff today.
[01:25:56] There's St. Brown.
[01:26:00] >> They get the step away. Goff throws and
[01:26:03] it's incomplete. Intended for St. Brown
[01:26:06] with Cordell Flaunt defending.
[01:26:08] >> Now is not the time for it. They need
[01:26:10] chunk plays
[01:26:13] on first down. It's Pard.
[01:26:17] [cheering]
[01:26:20] There's Ward on third down. WIDE OPEN.
[01:26:23] IT'S TATE.
[01:26:24] >> TATE DOWN THE SIDELINE. ONE MAN TO MEET
[01:26:26] JOSEPH.
[01:26:28] >> And he holds him down.
[01:26:30] >> And they're going to get 20.
[01:26:34] >> [cheering]
[01:26:37] >> There's Ward on third down. WIDE OPEN.
[01:26:40] IT'S TATE. TATE DOWN THE SIDELINE. ONE
[01:26:43] MAN TO MEET JOSEPH.
[01:26:45] >> And he holds him down.
[01:26:46] >> And they're going to get the 20
[01:26:49] >> play. I talked about
[01:26:50] >> personal foul. Force counter tackle.
[01:26:53] Defense number 31. Half the distance
[01:26:55] penalty. Automatic first down.
[01:27:00] >> Titans looking to pull it in. One score.
[01:27:04] Ward throws. Pard touchdown.
[01:27:09] >> Pard second trip to the end zone here in
[01:27:12] the fourth quarter.
[01:27:14] Someone should have man on Tony Par. It
[01:27:17] looks like Derek Barnes gets picked.
[01:27:19] Tony Parlor just waltzes into the end
[01:27:21] zone. And I mentioned earlier Cam Ward,
[01:27:24] he has run and rushed for five
[01:27:26] touchdowns this season, but someone has
[01:27:28] to guard Tony Per. They just let that
[01:27:30] touchdown go. Wait.
[01:27:36] >> Oh, and this one is covered up by the
[01:27:38] Lions.
[01:27:43] >> Second down and one. It's Goff on the
[01:27:46] stick.
[01:27:48] Picks up the first. They won their first
[01:27:50] NFL championship under head coach Py
[01:27:53] Clark back in 1935.
[01:27:56] Lions defeat the Titans
[01:28:00] 3124. Tennessee with a couple of
[01:28:02] touchdowns
[01:28:04] in the fourth quarter to make it a close
[01:28:06] game, [music] but the Lions hang on.
[01:28:10] Well, they've been friends since the
[01:28:11] fifth grade, but they've never competed
[01:28:14] against one another on [music] the
[01:28:15] football field. CJ Stra, Jaden Daniels,
[01:28:18] Texans, Commanders coming up on CBS.
[01:28:24] come to an end basically going on IR.
[01:28:26] Second and five and Strad is protected.
[01:28:30] He's going deep down the field. MY
[01:28:32] GOODNESS, WHAT A CATCH BY COLLINS. He
[01:28:35] knows how to do that too in traffic. And
[01:28:37] just right away on the second play of
[01:28:39] the game, they're going to pop somebody
[01:28:40] out.
[01:28:45] Stra again, they protect him and the
[01:28:46] pass pulled down with one hand by
[01:28:49] Schulz. Great catch by the tight end and
[01:28:52] Houston has a first down near the 23 yd
[01:28:54] line.
[01:28:55] >> Incredible catch.
[01:28:57] Call it second and eight. Stra get rid
[01:28:59] of it quickly. It's Collins and another
[01:29:02] first down.
[01:29:06] The run game just has not been able to
[01:29:08] get going whatsoever.
[01:29:11] Got a first down and got a run here with
[01:29:14] Marks backed up. What a stick that was.
[01:29:19] Now he says, "We've got to open our
[01:29:20] eyes. They need it here." Third and
[01:29:22] four. [cheering]
[01:29:24] Straoud drops back to the 15 near the
[01:29:26] goal line. HUTCHINSON'S IN FOR THE
[01:29:29] TOUCHDOWN. And Straoud has thrown a
[01:29:31] touchdown pass now in 11 consecutive
[01:29:34] games.
[01:29:34] >> We talked about the vision. Watch Styles
[01:29:36] communicating before the play starts and
[01:29:39] then it comes across his face and by the
[01:29:41] time he sees it, it's too late. MRIs
[01:29:43] came back. He was fine. He was back
[01:29:45] practicing. He says he's close to 100%.
[01:29:48] Here he is taking off running and he
[01:29:51] gets a bound three. It's going to be
[01:29:52] interesting to see him scrambling today.
[01:29:58] >> Straight up ahead. They go right into
[01:30:00] the heart of it. Got it. And they got it
[01:30:02] with
[01:30:03] >> Froky Merritt on the first drive. Going
[01:30:05] for it on more fourth downs than they
[01:30:07] have. So after the conversion, they go
[01:30:09] back up the middle and it's a nice run
[01:30:11] on first down for about six. trying to
[01:30:14] make his first return to the field in
[01:30:16] two years, but he's not dressed. Here's
[01:30:19] a second and five coming out of the back
[01:30:21] field and that's near the first again.
[01:30:26] >> Immeable force versus unstoppable object
[01:30:28] in certain ways here
[01:30:30] >> or the opposite. First and 10. Eckler.
[01:30:32] Austin Eckler comes in and brings a
[01:30:35] little burst with him.
[01:30:40] >> White in the back field.
[01:30:43] Daniels looking for options. Going to
[01:30:46] take off. HE'S GOT THE FIRST. HE'S
[01:30:47] INSIDE THE 10 and down near the five yd
[01:30:51] line. He's the leading scrambling
[01:30:53] quarterback in the league.
[01:30:56] >> More often as a lead blocker. Second and
[01:30:58] goal. He's going to look up top and he's
[01:31:01] got a man open, BUT IT'S BATTED DOWN AT
[01:31:03] THE LAST MOMENT. OH, he was wide open,
[01:31:06] but Naquin Jones saved the touchdown
[01:31:10] right there inside the one. Now you back
[01:31:12] him up to the 16.
[01:31:13] >> Denil Hunter coming over the top and he
[01:31:15] brings his legs up high and they get him
[01:31:18] for a trip as he kind of got railroaded
[01:31:22] a little bit.
[01:31:24] >> Just shy of 16 yds away. Oh, that snap
[01:31:27] got away and Daniels able to fall on it
[01:31:30] after a loss of five.
[01:31:34] >> Houston dropping back.
[01:31:37] 20 yardds to defend.
[01:31:39] Daniels again going to take what he can
[01:31:42] get and he takes it down to about the 10
[01:31:44] yd line. Rookie Drew Stevens
[01:31:48] and that kick. Oh, that is a crazy
[01:31:50] action on that one. Second championship
[01:31:53] in franchise history. Sandy B a Texan
[01:31:56] from Temple, Texas. He had a touchdown
[01:32:00] pass and an interception in that game.
[01:32:02] Here's the kick down to about the four
[01:32:04] yd line for Romeo who is slippery. And
[01:32:07] here he goes.
[01:32:09] Stevens, the kicker, grabs him around
[01:32:12] the neck and Ramio
[01:32:15] gives Houston a nice little bowl. Tico
[01:32:18] Collins just playing top tier
[01:32:20] quarterback where he's got a touchdown
[01:32:21] already in this game and he threads that
[01:32:23] one to about the 39 going back to
[01:32:26] Collins. This might be far for a sneak.
[01:32:29] Yeah, it's a yard and a half. Fourth
[01:32:31] down play action. Flips it over. They
[01:32:33] got the first. Do they? Where are they
[01:32:35] going to spot it? Yeah, I thought he
[01:32:37] reached for it, too. Hutchinson, who
[01:32:38] caught the touchdown in the first
[01:32:39] quarter, picks up the first down on that
[01:32:41] fourth down throw. Saturday night, third
[01:32:43] and 10.
[01:32:47] Rush pass incomplete. Had unloaded.
[01:32:51] Threw it back in the direction of
[01:32:52] Hutchinson. And it was Nick Cross. Ka
[01:32:56] Fairbear from 55.
[01:33:00] And that kick holds its line.
[01:33:04] And it's enough. It's good.
[01:33:10] No issue today. Third and seven. Brought
[01:33:12] a lot of heat. Zips it down the middle.
[01:33:15] Beautiful pass.
[01:33:18] That was Dixed. I'm not sure anyone
[01:33:20] touched him. That was a pretty smart
[01:33:22] move to pick up the ball. And that's
[01:33:24] where they're finding a little more
[01:33:25] success on second and 10. Trying to get
[01:33:28] that very thing going. And they're about
[01:33:31] a yard short. Nice piece of running
[01:33:32] there BY WHITE.
[01:33:34] WHAT'S UP?
[01:33:36] >> Ask him to do it again and he does as he
[01:33:38] squirts through down to about the 17
[01:33:45] and 1/2 yds away
[01:33:50] >> from the gun. Daniels now has to move
[01:33:53] away and survey and look and dive to cut
[01:33:57] his losses.
[01:33:59] >> Try and put three more on the board
[01:34:00] >> from 24. kick is good. Before that sack
[01:34:03] on third down, the Commanders had run it
[01:34:07] nine straight times.
[01:34:10] They move Schulz to the slot on the left
[01:34:12] side and they go right side instead.
[01:34:14] Collins gets stuck after the catch.
[01:34:18] That hit delivered by Quan Martin as you
[01:34:20] see the Bengals in that AFC North. It's
[01:34:22] stacked. Cleveland up early on Atlanta.
[01:34:28] NOWHERE TO GO.
[01:34:31] NICK CROSS.
[01:34:34] >> Look at all the communication and
[01:34:35] movement for Washington.
[01:34:39] >> The blitz coming. They get the pass
[01:34:40] away. Collins fighting. What a move.
[01:34:42] Nico Collins. They had position to stop
[01:34:46] him about two or three yds short at the
[01:34:48] Commander 34.
[01:34:53] Out of the back field and Marks has the
[01:34:55] first down.
[01:34:59] Marks the running back. Second and one.
[01:35:02] >> His seventh carry is good for a first
[01:35:04] down.
[01:35:07] >> And takes a pile with him to close to
[01:35:09] the 10 yd line. A gain of four.
[01:35:16] >> And there they go on the ground again.
[01:35:17] Oh, Jordan
[01:35:20] hits the double whammy. Luvoo and
[01:35:23] Joseph's.
[01:35:26] SP
[01:35:29] throws it down to the five. He's got his
[01:35:31] target. It's Harrison
[01:35:34] down at the three.
[01:35:39] Stra one touchdown already. Won't have a
[01:35:42] chance to get a second here as he is
[01:35:43] sacked.
[01:35:46] That's Newton. Johnny Newton.
[01:35:53] And that kick is drilled.
[01:35:56] And Houston goes to the locker room up
[01:35:59] seven. Washington
[01:36:02] >> on the edges.
[01:36:04] >> Here's a second and 10 throw. Diggs
[01:36:08] about a yard short of a first today,
[01:36:11] >> especially going to cross Merritt,
[01:36:14] which they do again. AND THERE HE BREAKS
[01:36:16] IT. HE'S BREAKING IT. HE'S IN STRIDE
[01:36:18] WITH ONE MAN TO BEAT. AND he is grabbed
[01:36:22] by the ankles by Bullock. Third time
[01:36:25] today inside the five the give. Eckler
[01:36:29] runs him over
[01:36:32] and it's a touchdown.
[01:36:34] Touchdown Commanders.
[01:36:37] He took on the challenge of Stingley and
[01:36:39] he won it through Stingley. Watch Eckler
[01:36:43] right through this gap. One-on-one and
[01:36:46] he runs him right over for the
[01:36:48] touchdown. Dan Quinn wanted an identity.
[01:36:51] His offense is starting to show him a
[01:36:53] little identity.
[01:36:55] I believe any opening is considered part
[01:36:57] of the face mask. We'd have to ask Jean,
[01:36:59] but big third down here.
[01:37:02] >> You are correct. Here's a third and
[01:37:03] seven. Pass down the field on the mark.
[01:37:06] It's Tank Dell. That's one of those
[01:37:08] passes you showed us in the first half
[01:37:10] that Stra
[01:37:11] >> Yes, he actually does move a little
[01:37:13] faster than Payton, but he's going to
[01:37:15] scramble.
[01:37:16] [applause]
[01:37:17] Third and three. And again, had pressure
[01:37:19] on him. Lofts it in the direction of
[01:37:22] Hutchinson.
[01:37:24] That was as normal of a center movement
[01:37:26] as I've seen for a on the road hard.
[01:37:28] >> Got a fake here on fourth AND EIGHT.
[01:37:30] CAUGHT AND FIGHTING FOR IT. THAT WAS
[01:37:34] SMITH WITH THE CATCH. OH, THEY get
[01:37:38] brokenhearted by the penalty, but then
[01:37:40] they come right back and flip the
[01:37:43] script. Everybody in that division lost
[01:37:45] last week, but they could have had they
[01:37:46] beaten Tennessee been just one back.
[01:37:48] Here's a third and two.
[01:37:50] Straoud the last minute gives it up for
[01:37:54] the first over to Jordan.
[01:37:59] Marks is the running back.
[01:38:02] He's the ball carrier. Here he goes.
[01:38:04] Winnie Marks down to the one.
[01:38:11] >> Marks five going outside. That's clogged
[01:38:14] up. Nowhere to go. Sunny Styles, their
[01:38:18] decorated rookie out of Ohio State.
[01:38:23] Not when you have Stra.
[01:38:26] Oh, his pass though was right behind the
[01:38:29] intended receiver, Marks, who was open
[01:38:32] for the chip shot from 21 yds
[01:38:36] to regain the lead.
[01:38:38] >> And that kick is good.
[01:38:41] Can't go wrong there.
[01:38:44] >> Here's Daniels.
[01:38:47] is going to be taken down.
[01:38:51] >> Hunter at the bottom of that pile,
[01:38:54] >> in my understanding is legal is that
[01:38:56] there's words coming with the head bob
[01:38:59] because otherwise it's a standard
[01:39:00] movement.
[01:39:01] >> Pass to the sideline to Harrison.
[01:39:06] [cheering]
[01:39:09] Blitz picked up. Pass caught. Schultz.
[01:39:13] >> Pretty reliable target, isn't he?
[01:39:15] He made that catch in the first quarter
[01:39:17] on the first drive by pulling it down
[01:39:19] one hand.
[01:39:25] Dumps it off to Jordan. Styles waiting
[01:39:28] for him.
[01:39:30] Known each other for years. They're
[01:39:32] close and now they got a quarter to
[01:39:34] decide who's going to take this one.
[01:39:36] From the goal line on third and four,
[01:39:39] Burks,
[01:39:40] he was out of bounds and didn't hold on
[01:39:43] to it anyway. And for the Texans at the
[01:39:46] 22 yd line,
[01:39:51] quick sling to Harrison and he takes on
[01:39:54] three defenders for a gain of about
[01:39:56] eight
[01:39:59] trying to open up this lead from the
[01:40:01] pocket. He throws endzone bound
[01:40:03] incomplete and no flag.
[01:40:07] Here he is. The short kick is good from
[01:40:09] 27.
[01:40:11] >> And now the lead is six as Washington
[01:40:14] holds him to the field goal. Third and
[01:40:16] two.
[01:40:19] Daniels in trouble and he is taken down.
[01:40:25] How about Naquan Jones?
[01:40:28] [cheering]
[01:40:30] Commanders drop back as Straoud looks
[01:40:34] for the sticks. He's got the first down.
[01:40:37] all these rankings and prognosticators
[01:40:39] who had them as a big threat for a Super
[01:40:41] Bowl. Here's the throw. Knocked down.
[01:40:44] Knocked down by Styles
[01:40:48] at the end of games most of the time.
[01:40:50] SECOND AND 13. INTERCEPTED. OH MY
[01:40:53] GOODNESS. IT'S STYLES. WE SAID HE'S BEEN
[01:40:55] DOMINANT AND THEN HE'S TACKLED DOWN BY
[01:40:58] STRAD. ONLY THE SIXTH TIME STRAOUD'S
[01:41:02] BEEN PICKED all year. And it's a crucial
[01:41:05] one at that
[01:41:07] >> that it was on two and tried to snap it
[01:41:09] on one and stop it and now looking for
[01:41:11] six. There's the pass. HE'S THERE.
[01:41:14] TOUCHDOWN WASHINGTON.
[01:41:17] John Bates.
[01:41:24] I'm not 100% sure, but I think the play
[01:41:26] fake got Reed Blankenship good. And he
[01:41:29] comes up into the line and
[01:41:31] >> Stevens. He has missed three-point
[01:41:33] appers this year.
[01:41:35] And there's his fourth. It looks like it
[01:41:39] was blocked.
[01:41:41] This Commander Crown wants it. Here we
[01:41:43] go. Third and 12. Stra with ALL KINDS OF
[01:41:46] TIME AND IT'S CAUGHT OFF THE DEFLECTION.
[01:41:49] CAUGHT BY HUTCHINSON.
[01:41:54] >> Need to get to the 35 for a first.
[01:41:58] >> Styles was rushing IN AND THE BALL GOT
[01:42:00] KNOCKED DOWN.
[01:42:02] That ball was blocked by Tim Settle.
[01:42:06] >> Had the Hail Mary of the 24th season.
[01:42:10] Season went all the way to the NFC
[01:42:12] Championship game and now he completes
[01:42:14] it to Digs out to about the 13.
[01:42:18] There's not a lot of faith in your own
[01:42:19] offense there. Houston came close to
[01:42:22] jumping. Here's Daniels dumping it off.
[01:42:24] Nowhere to go. This is what we're
[01:42:26] talking about. Here's the stop. Eckler
[01:42:28] stopped three yds short. And now timeout
[01:42:30] call by Houston.
[01:42:36] >> Straoud.
[01:42:37] >> Plenty of time. Heaves it down the
[01:42:40] field. Oh, that was close.
[01:42:41] >> You had a heck of a call on that one,
[01:42:43] Jim B. It was a lot of fun.
[01:42:47] See it happen. And Houston just says,
[01:42:49] "You know what? Let's let's take our
[01:42:50] chances in overtime." Well, a lot of
[01:42:53] times at the end of the game, it's just
[01:42:55] botched it on each side and said, "Why
[01:42:57] don't we just set the clock at two
[01:42:59] minutes, begin the game there?" Well,
[01:43:01] >> we're going to overtime.
[01:43:03] >> Essential elimination on the line. You
[01:43:05] can't beat it.
[01:43:06] >> Straoud open man. It's Harrison. First
[01:43:10] down at the 44.
[01:43:12] Cins to the near side.
[01:43:15] Straoud in the pocket. Straoud's going
[01:43:17] to slide. Going to look up field and
[01:43:19] throw. And it's incomplete. Schultz
[01:43:22] wants a flag. There isn't one.
[01:43:29] >> Hand off.
[01:43:31] Merritt spinning around and he's got a
[01:43:34] pick up of 16.
[01:43:38] >> Here we go.
[01:43:40] >> Daniels on second and 11.
[01:43:43] >> Connects to Digs. Reverses course.
[01:43:47] >> They got hit near the head area.
[01:43:51] What's up?
[01:43:55] >> Cutting outside. JCM
[01:43:58] lowers the shoulder and he's got another
[01:44:00] 11.
[01:44:02] >> When's it going to happen? Here's the
[01:44:04] heat by Daniels. DANIELS SIDEEPS A
[01:44:07] DEFENDER. HE'S INTO THE SECONDARY AND HE
[01:44:10] SLIDES DOWN AT THE 18.
[01:44:16] 35 yds for the win. Stevens kick. IT IS
[01:44:20] DEAD CENTERED AND GOOD. AND THE
[01:44:23] COMMANDERS TAKE IT IN OVERTIME.
[01:44:31] Century ago held by the old San Diego
[01:44:34] Chargers of losing seven games when you
[01:44:37] were either in the lead or tied with two
[01:44:40] minutes to go in regulation. Good
[01:44:42] afternoon from Miami where it's 82
[01:44:45] degrees with wind and a chance of rain
[01:44:49] for the division leading Chicago Bears
[01:44:52] and the Miami Dolphins.
[01:44:56] Play action on first and 10. They go
[01:44:58] outside. This is a doomsday who's got a
[01:45:01] first down. Hit by a couple including
[01:45:03] Uch right off the bat.
[01:45:06] Manungai the bat. Third down and four to
[01:45:08] the year
[01:45:10] and he's got the first down. A doomsday
[01:45:12] again twirling to the 29. Here's a third
[01:45:15] and four. Empty back field and they go
[01:45:18] outside and it's incomplete and they're
[01:45:20] looking for the tight end Carlson as the
[01:45:23] Dolphins continue to allow on first
[01:45:25] possessions by their opponents scores.
[01:45:28] This is perfect from 41 and the Bears
[01:45:31] are on the board on their first
[01:45:33] possession. So, as far as getting up to
[01:45:35] speed on the offense and and now getting
[01:45:37] an opportunity here in his fifth start,
[01:45:39] >> Jaylen Wright the back and McCord play
[01:45:41] action. First and 10. Little bit high.
[01:45:43] Lassoed by Douglas and banged out of
[01:45:45] bounds by Mohamd the rookie knocks him
[01:45:47] out about the 29 yd line. Third and
[01:45:50] three and they're going to bring
[01:45:51] pressure. Six on the run. Here's the
[01:45:53] pass bobbled and reeled in by Bell. HE'S
[01:45:56] GOT A FIRST DOWN BY midfield
[01:46:00] with the third down and 11. It's a fleet
[01:46:02] flicker. Right. gives it back to McCord.
[01:46:04] McCord going deep and caught.
[01:46:10] Bobbled. Did Tolbert get it? THEY SAY
[01:46:13] IT'S A CATCH. 39 YD PICKUP.
[01:46:15] >> WELL, what great concentration on the
[01:46:17] end of this, but what an incredibly
[01:46:19] aggressive call. It's third and long.
[01:46:22] McCorn third and seven. The time, the
[01:46:25] throw high incomplete looking for
[01:46:28] Tolbert zone. Here's Daniel Carlson to
[01:46:31] jack on three and tie from 26 yds away.
[01:46:36] Got it. Tied at three. Middle stages
[01:46:39] first quarter. And again, DeAndre Swift
[01:46:42] is out. Knee injury. He had started
[01:46:43] every game this season until today. It's
[01:46:46] second down, 14 deep down the middle.
[01:46:48] Rous rumbling his way after upended by
[01:46:52] Trader. First and 10 and again into
[01:46:54] Dolphin territory.
[01:46:56] Faked to Manungi. Blocked by Roush.
[01:47:00] Williams on the move. UJ bearing down
[01:47:03] and caught
[01:47:06] Romanun. When you got as many guys on IR
[01:47:09] as they do, it makes it that much more
[01:47:11] difficult.
[01:47:11] >> Absolutely. First and 10. Blocked by
[01:47:14] Manungai. Williams on the run. Go in
[01:47:17] deep. HE'S GOT HIM. TOUCHDOWN.
[01:47:20] KHALIF RAYMOND. GOT IT.
[01:47:30] It's first and 10.
[01:47:32] McCord the time is there. There he goes
[01:47:35] with the run. Blocked by Proctor and
[01:47:37] then from behind. Brought down on the
[01:47:39] play by Noah Su the linebacker out of
[01:47:42] Oregon.
[01:47:44] Fullback is TJ Herman.
[01:47:47] They bring four. Crumbling pocket.
[01:47:50] Herman tried the catch. It's incomplete.
[01:47:53] The Miami offense, they take over. First
[01:47:56] and 10. Right the block at the right
[01:47:58] tackle. Here goes Williams on the move.
[01:48:00] Chased on the play. Lewis will knock him
[01:48:02] out. Usher him out of play. And remember
[01:48:05] early on he missed three games. That
[01:48:06] hamstring
[01:48:08] strain. Third and three. Ammed with the
[01:48:11] block in there by the wide receiver
[01:48:13] Burton. He shimies his way to the 31.
[01:48:15] He's got a first down, a gain of four on
[01:48:17] third and three. Many the back. Second
[01:48:20] down five. Bennett at the block. Leaping
[01:48:23] throw manungai
[01:48:25] and he's down to about the 17 and
[01:48:27] brought down by the rookie Jacob
[01:48:28] Rodriguez on a
[01:48:32] >> and they bring five and this is where he
[01:48:35] struggled in the past and he was brought
[01:48:36] down there Robinson with the sack number
[01:48:39] seven.
[01:48:42] >> Illegal contact defense number 32.
[01:48:45] >> It's going to be Simpson on Burton right
[01:48:47] in the slot. He's got hands on him.
[01:48:53] Ishmile in motion. Manui the call.
[01:48:56] Touchdown Chicago.
[01:49:00] >> Three possessions, three scores for the
[01:49:03] Bears.
[01:49:05] Here's the Santos extra point away and
[01:49:09] no good. No good.
[01:49:12] >> The coach Ben Johnson. Second down six.
[01:49:15] They come up the middle with Gmore and
[01:49:18] he'll throw it away wisely.
[01:49:21] >> Intentional grounding offense number 10.
[01:49:25] >> Herman is set in motion. Third and 25
[01:49:27] for McCord. They bring four. Look out.
[01:49:30] There was a block that saved it. And
[01:49:32] there's the throw broken up on the play.
[01:49:34] Mohamed. It's It's an automatic
[01:49:36] >> unfortunately conduct taunting number
[01:49:38] 24.
[01:49:40] >> Well, watch after this play. He knocks
[01:49:41] it away and then he stands up on their
[01:49:44] sideline, gives a double thumbs down.
[01:49:47] Gave him a fresh set of downs, but he
[01:49:49] responded on first down with a big
[01:49:51] tackle for loss. They need the 42. UP
[01:49:53] THE MIDDLE THEY COME. SIMMONS.
[01:49:56] WOW.
[01:49:58] >> HOLDING defense number six.
[01:50:02] >> Here's the hold.
[01:50:06] Has his hand up in the jersey. Play to
[01:50:08] the standard that you want for yourself.
[01:50:10] Gordon is in now on the blitz. They get
[01:50:12] the pass. Doulson's a tight end. He's
[01:50:14] got the first down
[01:50:14] >> because you're building that foundation.
[01:50:16] It just means that they know they're a
[01:50:18] work in progress.
[01:50:19] >> First and 10. Looked like Simmons was
[01:50:20] held. Bobbled and reeled in. Caught
[01:50:22] right there. He was spectacular in that
[01:50:25] month. Second down 10.
[01:50:28] And Allen. He goes bulldozing his way
[01:50:31] right into Cam Lewis the safety. Keeping
[01:50:34] this drive alive at the 35. First and
[01:50:37] 10. Allen. Nice corks move and a block
[01:50:41] up there and a run into the secondary.
[01:50:43] Kayton Wallace with the block and third
[01:50:45] down and two. Kingston there standing
[01:50:47] back at the line. The lead block and
[01:50:49] McCord chased swept to down to the five.
[01:50:55] Spring right in the back field and the
[01:50:57] call. Jets sweep with a block by PAUL
[01:50:59] AND A RUN FOR A TOUCHDOWN. RIGHT. OH, HE
[01:51:03] WAS SLIPPERY. RIGHT THROUGH THE GRASP of
[01:51:05] TJ Edwards. Touchdown Dolphins.
[01:51:09] >> Touchdown's in their three drives.
[01:51:11] Dolphins trying to get the ball back.
[01:51:13] >> Third down and five. Pressure on
[01:51:15] Williams. Look at HIM ESCAPE. LOOK AT
[01:51:18] HIM THROW DOWNFIELD. INCOMPLETE. BOY, he
[01:51:21] is a boy.
[01:51:21] >> Oh, you're going to get Uch contact to
[01:51:24] the helmet. Watch him come into play
[01:51:25] here.
[01:51:27] One step,
[01:51:29] but that shoulder gets up high. You got
[01:51:32] to be smarter about that. Giving him a
[01:51:34] first down into the nickel. HERE GOES
[01:51:36] MANONGI GALLOPING INTO THE back field
[01:51:39] and he goes down to the 32.
[01:51:43] >> But sticking with the run game off the
[01:51:44] play fake. Rous the block. Time for
[01:51:47] Williams. Dancing again. Chased down the
[01:51:49] play by Grant. An incomplete downfield
[01:51:52] for Raymond.
[01:51:54] It's a 43 yd field goal try and it
[01:51:58] extends the Chicago lead to nine.
[01:52:04] Off the edge they come with Gordon. They
[01:52:06] get it out to right. Blockers ahead and
[01:52:08] he got one right there from Brewer and
[01:52:10] he's into the secondary.
[01:52:12] A 52 yd try right here.
[01:52:17] Perfect.
[01:52:19] Right down the middle. 52 yd field goal.
[01:52:23] Third and 13. Carlos Washington is the
[01:52:25] running back. They just elevated him off
[01:52:27] the practice squad. Accord to the air.
[01:52:29] Fourman rush. Pressure is there. Dulich
[01:52:32] the tight end to the 23.
[01:52:35] >> Third down 11. They need the 47. HERE
[01:52:37] THEY COME. THEY GOT HIM, BUT he'll
[01:52:40] somehow whip it away and up for grabs.
[01:52:43] And it's caught. THERE GOES. I CAN'T
[01:52:47] BELIEVE IT. HE'S GONE. TOUCHDOWN
[01:52:50] CHICAGO.
[01:52:52] Are you kidding me?
[01:52:57] Wrapped up for a sack. He's bringing him
[01:53:00] down. And as he's going to the ground,
[01:53:03] Williams just throws one up in the air
[01:53:06] and it's a jump ball. And look where
[01:53:08] this thing ends up.
[01:53:11] Simpson had it. PURDEN RIPPED IT AWAY
[01:53:13] AND RACES. 58 yd touchdown.
[01:53:18] That was amazing.
[01:53:22] And the boot here and Washington will
[01:53:25] take it. He's out of southeastern
[01:53:27] Louisiana and finding room. And then he
[01:53:30] was getting as they empty the back
[01:53:32] field. Here goes McCord. 13 of 21.
[01:53:36] Little sidearm throw. First down. Tackle
[01:53:39] made by Jackson. Catch made by Allen.
[01:53:42] Says it's about development. We're
[01:53:43] seeing it before our eyes. They have the
[01:53:45] youngest roster in the league. Second
[01:53:48] down nine. The escapability of McCord.
[01:53:50] And he's chased here by Simmons. And
[01:53:52] he's got the first down.
[01:53:56] And McCord to the air. And what a catch
[01:54:00] snared there by Tolbert but knocked down
[01:54:02] by the rookieman. Vandenberg has come in
[01:54:05] on the defensive line. Sanborg is out.
[01:54:08] Fourth and two.
[01:54:10] He'll go to the end zone. He's got a
[01:54:13] receiver and it was dropped
[01:54:16] >> as
[01:54:17] it Douglas GOT IT was intended for
[01:54:20] Tolbert AND A TOUCHDOWN PASS AND DOUGLAS
[01:54:23] CAUGHT IT. It
[01:54:24] >> was laying in the end zone.
[01:54:30] and Douglas. Second down and 10
[01:54:34] with Manungi the bat embedded at the
[01:54:37] block and a throw here at the 40 yd line
[01:54:39] off it was Rodriguez gets it JUMPS BACK
[01:54:42] UP DRIVES DOWNFIELD brought down on the
[01:54:45] play pick but watch this one again
[01:54:49] had it and Rodriguez just ripped it away
[01:54:52] and that he did before they hit the
[01:54:54] ground you could see him
[01:54:57] >> running back is right third down seven
[01:54:59] the snap you see bad retrieve It's
[01:55:01] loose. It's rolling. McCord may have
[01:55:04] jumped on it. Back at the 45 and it
[01:55:07] looks like he did for Miami. Second down
[01:55:09] and four. Afford Manungai ran for six.
[01:55:14] He runs again. Has the first. UJ brings
[01:55:16] him down out.
[01:55:19] First and 10. The guy Benedict. The
[01:55:22] block going deep and he's got a Dunce
[01:55:24] downfield. Brought down by Brooks.
[01:55:27] >> Dolphins can't get set.
[01:55:30] >> Amed. who was injured all last season
[01:55:32] with the Colts is in the back field.
[01:55:35] Broken up and tender for Burton. Chicago
[01:55:37] the best third down defense in pro
[01:55:39] football. Third down eight for Miami.
[01:55:42] And underneath they go caught and maybe
[01:55:44] squirming for the first. There was
[01:55:45] Carlos Washington. Has been very good.
[01:55:48] >> First and 10. It's a reverse and they go
[01:55:51] right here to Coleman. Finds a gap.
[01:55:53] Makes a miss. Jackson couldn't make the
[01:55:55] tackle. Miami has not converted their
[01:55:58] last five third downs. Here they go. The
[01:56:00] pitch out right, chased, cut, drive. Oh,
[01:56:04] he got whacked on the play. Nice bump by
[01:56:06] Booker. Handing those 85 Bears their
[01:56:09] only loss of the season. First and 10.
[01:56:12] Down goes Williams. Pops back up. Chased
[01:56:14] on the play. Uch. And to the sideline
[01:56:17] and out of bounds. Third down and seven.
[01:56:22] Good time. NOW THEY GET HIM. AND DOWN HE
[01:56:25] GOES.
[01:56:27] Chop Robinson.
[01:56:30] maybe see a double move out there if you
[01:56:32] get a chance.
[01:56:33] >> Here's a run and into the secondary with
[01:56:37] McCord in the first and 10 after the
[01:56:39] quarterback keeper and play action here.
[01:56:41] Herman with a block going deep. HE'S GOT
[01:56:44] HIM. IT'S CAUGHT BY TOLBERT. It's third
[01:56:47] down and nine for Kyle McCord. Fourman
[01:56:50] rush almost picked off. It's incomplete.
[01:56:54] >> With seven minutes to go, down by six.
[01:56:58] THE BLITZ IS ON. THE PASS INCOMPLETE.
[01:57:01] Phenomenan came through and blew that
[01:57:04] play up. The rookie came in like a
[01:57:07] rocket.
[01:57:10] Second down 11 with Manungai back there.
[01:57:13] Here's a pass and across. There goes
[01:57:14] Raymond. He's got the first down.
[01:57:16] Slashing down the middle.
[01:57:20] Manungai Tuni a block and that twirling
[01:57:24] run takes him for a first down to the 27
[01:57:27] of Miami. Third and two for Caleb
[01:57:29] Williams.
[01:57:32] OH, HE WAS STOPPED BEHIND THE LINE. U
[01:57:35] gets him. 40 yd field goal right here.
[01:57:38] Bit of a breeze and some rain and he's
[01:57:40] perfect.
[01:57:41] It's 29 to 20 Chicago.
[01:57:45] >> Each team with three timeouts. First and
[01:57:47] 10. And Paul the block at the left
[01:57:49] tackle outside they go. It's caught
[01:57:51] there by the elusive Coleman
[01:57:53] and right is the back and first and 10
[01:57:56] for Miami.
[01:57:58] THEY COME OFF THE EDGE AND CAUGHT HIM.
[01:58:01] OH, IS HE rugged and he MAY HAVE CHARRED
[01:58:04] THE BALL FREE.
[01:58:07] Running back is Carlos Washington.
[01:58:10] They go outside. Dolich a block catch
[01:58:13] there by Reager. It's fourth and nine.
[01:58:15] They need the 45.
[01:58:18] Fourman rush down the middle they go and
[01:58:21] incomplete looking for Coleman with the
[01:58:24] coverage by Edwards. Week 14 schedule.
[01:58:27] Hottest team in the NFL.
[01:58:29] Third down nine. Williams right through
[01:58:32] the hands of Raymond. Incomplete
[01:58:34] coverage by Marshall.
[01:58:36] >> Just from math standpoint with a
[01:58:38] two-possession game, it it would for all
[01:58:40] intents and purposes be done.
[01:58:42] >> Fourth down and nine. Williams and he
[01:58:45] goes to Raymond but short of the first
[01:58:47] down with one timeout and down by nine
[01:58:50] and a first down and 10 and McCord to
[01:58:52] the air.
[01:58:54] He'll go deep. OH, HE'S GOT COLEMAN.
[01:58:56] COLEMAN'S GOT THE BALL. GORDON TRYING TO
[01:58:59] MAKE THE STOP AND HE DOES. KYLER GORDON
[01:59:01] WITH THE TACKLE. A touchdown saving
[01:59:04] tackle for the Bears who are all the way
[01:59:07] down to the 30.
[01:59:12] Good time. Good cup in the throw. It's
[01:59:13] caught at the 20. Gets Coleman who
[01:59:15] dances by Mohhamd has the first down.
[01:59:18] Takes it to the 17. It's a 16 yd pickup
[01:59:22] >> with Jaylen Wright, the running back.
[01:59:23] Third and 10 for McCord.
[01:59:26] Dulich, the tight end of the 10, twirls
[01:59:28] to the eight, shy of the first.
[01:59:32] And it is perfect
[01:59:38] >> on the bounce and recovered on the play
[01:59:41] by Burton.
[01:59:42] And the victory formation, Williams to
[01:59:44] an E. They put up a fight with Kyle
[01:59:46] McCord today in South Florida for Trent
[01:59:49] Green, Melanie Collins in Jean's
[01:59:51] territory. Kevin Harland saying happy
[01:59:54] holidays and good afternoon from Miami.
[01:59:57] Now, time for bonus coverage. We take
[01:59:59] you to the Meadowlands.
[02:00:03] It's the final month [music] of the NFL
[02:00:05] regular season. And here at Bank of
[02:00:07] America Stadium in Charlotte, the first
[02:00:09] place Panthers take on the New Orleans
[02:00:12] Saints where Travis Had and the Saints
[02:00:14] are trying to keep a glimmer of playoff
[02:00:17] hope alive as they get set to take on
[02:00:20] Bryce Young and the Carolina Panthers.
[02:00:23] >> He's got so much more command now this
[02:00:25] offense in this Dave Canales system. See
[02:00:28] the autonomy at the line of scrimmage
[02:00:30] there. Albert breaks a tackle with a
[02:00:31] light stiff arm and he's got a first
[02:00:33] down
[02:00:33] >> to slow down this run game
[02:00:34] >> off the play fake. Young will roll the
[02:00:36] pocket to his left. Throws on the run.
[02:00:38] Pass is complete. He's got Coker and
[02:00:40] Coker's out of bounds after a gain of
[02:00:42] 16.
[02:00:45] >> First down for midfield. Again, the play
[02:00:47] fake. A lot of play action for the
[02:00:49] Panthers. They set up the tight end
[02:00:50] screen. It's Tremble. And Tremble gets
[02:00:53] positive yards. Almost nine on that
[02:00:57] first down play. And Pete Warner made
[02:00:59] the tackle for the Saints.
[02:01:01] >> On second down, not hovered. It'll be
[02:01:04] Young again to throw. Young looking to
[02:01:05] his left. Pass is complete. He's got
[02:01:07] T-Mac. There is a flag down, however, at
[02:01:10] the 22 yd line.
[02:01:13] >> They bring Mitchell Evans, the tight
[02:01:14] end, in motion. Young to throw again.
[02:01:16] LOFTS IT TOWARD THE PYLON AND IT'S
[02:01:18] CAUGHT.
[02:01:21] >> TOUCHDOWN PANTHERS. Tommy Tremble.
[02:01:28] his fourth touchdown of the year.
[02:01:30] >> Well, this was just a dime.
[02:01:32] >> Time in the pocket. You talked about the
[02:01:33] offensive line and this is just a
[02:01:35] perfectly placed football right there.
[02:01:38] Ellis in coverage. Just nothing he can
[02:01:41] do. I mean, he put that thing right in
[02:01:42] the bread basket.
[02:01:43] >> And a great job by Treble to get both.
[02:01:45] Second down and nine. Estimate still in.
[02:01:48] Here comes the blitz from the Panthers.
[02:01:49] They're going to do that a little bit
[02:01:50] more. Ball is deflected AND IT'S
[02:01:52] INTERCEPTED.
[02:01:53] TYSON COULD NOT HANG ON. IT bubbled into
[02:01:56] THE AIR AND SMITH WADE will get down
[02:01:58] inside the 20 yd line.
[02:02:01] One of the goals for the Panthers was to
[02:02:04] force more turnovers.
[02:02:07] That wasn't hit by a Panther. It was
[02:02:09] just missed by Tyson. And on the other
[02:02:12] side for the Panthers, it's their
[02:02:13] seventh straight game with an
[02:02:14] interception. And now Hubard is spun
[02:02:17] down by Kool-Aid McKinstream,
[02:02:20] but still is inside the 10 yd line.
[02:02:24] Jumbo package. They give it to Hunter.
[02:02:26] This time to the right. And this time he
[02:02:28] is in.
[02:02:31] >> The Saints can't believe it, but it's a
[02:02:33] touchdown. Carolina.
[02:02:34] >> You guys need to take a second look at
[02:02:36] this one again. There's Hubard right
[02:02:39] side. Gets behind that offensive line.
[02:02:40] He reached that football out.
[02:02:42] >> Yep. Right there. I mean, they did a
[02:02:44] good job of stopping New Orleans 43% on
[02:02:47] third down this year. The pass is
[02:02:49] caught. Jawan Johnson, the tight end.
[02:02:51] What a grab and out of bounds inside
[02:02:54] Carolina territory.
[02:02:56] >> He'll sneak up on you. He can have some
[02:02:58] really big games and has had those for
[02:03:00] the Saints in his past.
[02:03:01] >> First down pass play. Pass is complete
[02:03:03] to Johnson again and Johnson will be
[02:03:05] shoved out of bounds inside the 25.
[02:03:07] >> He gets so focused on Tyson Olive Achan
[02:03:11] and Johnson he can have those big games.
[02:03:13] >> Rattler throws again and Ble is able to
[02:03:16] grab that one high in the air for a
[02:03:18] first down. Devin Lloyd makes the
[02:03:20] tackle. really want to settle for three
[02:03:22] here in this situation if you get to a
[02:03:25] fourth down.
[02:03:26] >> Second and goal. Rattler will keep it
[02:03:27] himself. He runs to his left TOWARD THE
[02:03:29] END ZONE. HE'S IN. TOUCHDOWN SAINTS.
[02:03:33] Wheatley had him wrapped up, but
[02:03:35] Rattler, who is quick, is able to get
[02:03:38] into the end zone.
[02:03:39] >> Well, one of those skill sets for
[02:03:41] Rattler is his ability to run the
[02:03:43] football as a quarterback. So
[02:03:45] >> he told us that he wanted to be a
[02:03:46] disruptor against McMillan that he
[02:03:49] wanted to challenge him physically.
[02:03:51] Young finds McMillan
[02:03:54] and he got some space against
[02:03:55] McKinstream. He's got a first down up to
[02:03:57] the 42 yd line.
[02:03:58] >> Here we go.
[02:03:59] >> On first down. They go Goody and that
[02:04:01] means going to Hubard. And Hubard gets
[02:04:03] around the outside. Lowers his shoulder
[02:04:05] and is knocked out of bounds inside
[02:04:07] Saints territory. Ellis missed him.
[02:04:10] Howen made the tackle.
[02:04:13] Brooks is back in. Young lofting it
[02:04:15] toward his WAY AND HE CAUGHT IT.
[02:04:19] Kaden Ellis was in in the coverage.
[02:04:21] Jonathan Brooks just heard a lot of
[02:04:23] booze on the holding penalty and they go
[02:04:25] right to him. John Mchi is in the game
[02:04:27] for the first time at the bottom of your
[02:04:29] screen. Young's college teammate. Hands
[02:04:31] it off to Hubard. And Hubard breaks
[02:04:33] loose to his left, has the first down,
[02:04:35] gets to the 15. Warner makes the tackle.
[02:04:40] Hey, sometimes it's better to be lucky
[02:04:41] than good.
[02:04:42] >> Yep.
[02:04:43] >> The cadence may have gotten the Saints
[02:04:45] off sides. Here comes Hover to his left.
[02:04:46] It's a free PLAY INSIDE THE FIVE TOWARD
[02:04:48] THE PYLON. THEY'RE GOING TO SAY HE'S OUT
[02:04:50] OF BOUNDS at the halfd line.
[02:04:55] >> First and goal inside the one.
[02:04:58] >> They give it to Hover again. Hover
[02:04:59] dances in the backfield. Hovers to the
[02:05:01] goal line and he's in for a second time.
[02:05:07] Second touchdown of the day.
[02:05:10] and he just shows up each and every week
[02:05:12] for this Panthers team. Another play to
[02:05:14] the left side. Jump cut. Stays square to
[02:05:17] the line of scrimmage.
[02:05:20] >> Taking over for the injured Tyler Shuck.
[02:05:21] It's first down from the 40 off the play
[02:05:24] fake to Had
[02:05:26] is open underneath. They do get it to
[02:05:28] him. Devin Lloyd tries to drag him down
[02:05:30] and cannot. He's got a first down
[02:05:35] on second down off the play fake to
[02:05:36] Estimate. Rattler looking for Olive.
[02:05:39] HE'S GOT HIM OPEN. HE'S GOT IT AS HE
[02:05:41] FALLS TO THE GROUND. There is a flag
[02:05:43] down inside the 5 yd line. Will Lee was
[02:05:46] in on the coverage. I think that's going
[02:05:48] to go against the Panthers. Well, it is
[02:05:50] first down for the five. First and goal
[02:05:52] from the five.
[02:05:54] Rattler hands the ball off to HN. H. Oh,
[02:05:56] no. Rattler keeps it himself. RATTLER
[02:05:58] GOES TO THE END ZONE. HIGH IN THE AIR.
[02:06:00] HE'S IN second touchdown. A little RPO
[02:06:03] action.
[02:06:06] >> And this is just a look that the
[02:06:08] Panthers, you can tell,
[02:06:11] not really prepared for in this ball
[02:06:13] game with Spencer Rattler's running
[02:06:15] ability.
[02:06:16] >> Maybe.
[02:06:17] >> Second down and eight. And Brooks again.
[02:06:20] Brooks across the 30. Up to the 32.
[02:06:24] Stman makes the tackle.
[02:06:26] >> He's been great all year.
[02:06:27] >> On third down. Here comes the blitz.
[02:06:28] Young in the pocket, steps up, zips it
[02:06:30] to his left, and it's broken up. Great
[02:06:32] read by Quincy Riley. It'll be fourth
[02:06:36] down.
[02:06:37] Wants to get Devin Boyd involved in that
[02:06:39] pressure a little bit more from the
[02:06:40] linebacking position. That was a sack.
[02:06:43] Rattler's going to get set FOR A SECOND
[02:06:45] TIME. WRAPPED UP BY DEREK BROWN AND
[02:06:48] RIPPED OUT OF THE GROUND.
[02:06:49] >> We're good. We're good. Here we go.
[02:06:52] >> They've been good on third down today.
[02:06:54] Young wobbles when it's caught. HE'S GOT
[02:06:57] TREBLE INTO THE OPEN FIELD. HE BREAKS
[02:07:00] INSIDE THE 20 TOWARD THE PYLON. HE
[02:07:02] DIVES. TOUCHDOWN CAROLINA.
[02:07:06] HIS second score of the day. This one 58
[02:07:09] yds.
[02:07:10] >> Better to be lucky than good. Th This
[02:07:13] looks like it's going to be a clear
[02:07:14] interception right there.
[02:07:17] Just out of the reach of Anthony
[02:07:19] Jennings,
[02:07:21] able to get that ball to tremble and and
[02:07:23] he does the rest. And the yak yardage.
[02:07:28] >> Jan Johnson. Couple big catches early in
[02:07:30] motion. He's there as a blocker.
[02:07:32] Rattler's hit as he throws. Bley has it.
[02:07:34] He's a yard shy of the first down. First
[02:07:37] down for the 42.
[02:07:39] Rattler takes the low snap, sets up in
[02:07:41] the pocket, rolls to his right, has a
[02:07:43] new pocket. Pumped once. Now he'll run.
[02:07:46] And he's wrapped up at the 48 yd line.
[02:07:49] Brown rushed up to make that tackle.
[02:07:52] It'll be second down. Their ground was
[02:07:54] flying to the football there on the
[02:07:56] retrace.
[02:07:56] >> Second down and four. Underneath Had.
[02:08:00] He's inside Panthers territory. Makes a
[02:08:02] man miss. That was a beauty of a move.
[02:08:04] >> The Saints. Two timeouts. He got all the
[02:08:06] field to use here in this situation.
[02:08:08] >> Off the play fake to HAD. He throws to
[02:08:10] the left hash and he's got Olive inside
[02:08:12] the 20 and he quickly calls a timeout.
[02:08:16] Bill Galliano, the special teams coach,
[02:08:18] he's in charge of that. On third down,
[02:08:19] Rattler from the gun, throws to the
[02:08:21] middle. IT'S CAUGHT. TOUCHDOWN SAINTS.
[02:08:25] Beautifully thrown ball from Spencer
[02:08:27] Rattler for a 13 yd touchdown.
[02:08:31] >> Just running all seams.
[02:08:32] >> He was wide open.
[02:08:34] >> And it's tough on the safeties.
[02:08:37] >> Just shy of the 55
[02:08:39] in the first half uh earlier this
[02:08:42] season. Here's Hubard again. And Hubard
[02:08:44] breaks free across the first down marker
[02:08:46] and up to the 35 yd line. It's more than
[02:08:48] 100 yards now for Hubard after that long
[02:08:50] run of 18 yards. Off the play fake,
[02:08:53] Young. He'll throw dances, lost it. Has
[02:08:56] Harvard again. And it's all Hubard on
[02:08:57] this drive. And Hubard has the first
[02:08:59] down. Stman rips him out of bounds, but
[02:09:01] he's inside the 40 yd line of the
[02:09:04] Saints.
[02:09:05] >> Try to slow down this run game.
[02:09:06] >> Yeah, they combined. They have 19 and a
[02:09:07] half sacks between the two. Hubard again
[02:09:09] burst into the secondary and he gets
[02:09:12] down inside the 20 yd line. And Brooks
[02:09:14] is in, but you can hear the crowd
[02:09:16] chanting for Chuga Hover. They're
[02:09:17] chanting his name. He goes to the end
[02:09:18] zone for T-Mac who has it BACK IN THE
[02:09:21] END ZONE. DID HE HANG ON? HE DID.
[02:09:24] TOUCHDOWN PANTHERS.
[02:09:26] >> He beat Quincy Riley for 13 yds.
[02:09:31] >> He's got Tmaine open across here first,
[02:09:36] but then Ted McMillan
[02:09:39] comes across over the top. Look, look at
[02:09:41] 87. He's open there first. Tmaine
[02:09:44] >> Esté
[02:09:46] breaks out of the back field. He's in
[02:09:47] the wing position to the right. Rattler
[02:09:50] out of the gun. Pressure's coming.
[02:09:51] Throws to the middle. It's caught by
[02:09:52] Johnson, but he's shy of the first down.
[02:09:56] >> McMillan goes in motion on second down
[02:09:59] and less than a yard. They get Treble
[02:10:01] out with a little dump off to the tight
[02:10:04] end. He's got the first down.
[02:10:07] And Hen makes the tackle. Second down
[02:10:10] and nine.
[02:10:12] Brooks in. They throw toward the
[02:10:14] sideline and it's Coker wide open. Who's
[02:10:17] inside the 20 before he's shoved out of
[02:10:19] bounds inside the 15.
[02:10:21] >> Quincy Riley bits on this move from
[02:10:25] Coker.
[02:10:26] >> Brooks back in the game.
[02:10:28] >> Brooks in the back field. Mi's in the
[02:10:29] game. He's off to the right. Young goes
[02:10:32] to Brooks. Brooks along the sidelines
[02:10:34] THROUGH THE PYLON AND HE IS IN.
[02:10:37] TOUCHDOWN PANTHERS. WOW. A CAREERHIGH
[02:10:40] four touchdown passes for Bryce Young.
[02:10:43] And the Panthers extend their lead.
[02:10:45] >> Touchdown. Big game like this division
[02:10:47] rival.
[02:10:51] >> That is his first career touchdown.
[02:10:54] >> That's amazing to think about that.
[02:10:56] Olive comes in motion.
[02:10:59] >> Rattler looking to his right. Has Olave
[02:11:01] and Olive has a seam across midfield.
[02:11:04] He's inside Panthers territory. stiff
[02:11:06] arms his way to the 40 yd line before
[02:11:08] he's out of bounds.
[02:11:11] And now Johnson in motion. Play clock to
[02:11:13] three on third down. Johnson fell down.
[02:11:15] That's where Rattler wanted to go.
[02:11:16] Rattler now looking toward the end ZONE
[02:11:18] FOR A LAV. HE'S GOT IT. TOUCHDOWN
[02:11:20] SAINTS. A BROKEN PLAY and the Saints
[02:11:23] cash in 33 yds to Chris Olive.
[02:11:29] >> Break inside. He slips
[02:11:32] and and Olive what he does is it does a
[02:11:34] great job understanding Spencer Ratlas
[02:11:37] going to his right.
[02:11:40] >> Third down at 17. Young dropping back.
[02:11:42] Pressure's coming. CHASE YOUNG KNOCKS
[02:11:44] HIM DOWN.
[02:11:47] ACTUALLY, it's Tyrie Wilson who knocked
[02:11:49] him down. Came right through the middle.
[02:11:52] >> They've still been running the football
[02:11:54] on early downs and and keeping the
[02:11:56] defense honest in terms of their ground
[02:11:58] game. Tyson goes in motion off the play
[02:12:00] fake. Rattler looking to throw. Rattler
[02:12:01] zips it to his left. He has Olive into
[02:12:03] the open field and Olave down to the 40
[02:12:06] yd line. Mer makes the tackle.
[02:12:10] >> We haven't seen those pressures get
[02:12:11] dialed up as often as we thought we
[02:12:14] would.
[02:12:14] >> Well, here they come now. Rattler sets
[02:12:16] up in the pocket, throws to his right,
[02:12:17] has a lobbying again. He curls and he's
[02:12:19] into the open field inside the 20. We're
[02:12:21] inside the 25 to the 20 yd line.
[02:12:25] That's a gain of 21. Rattler has 299 yds
[02:12:29] passing, a careerhigh. He'll throw
[02:12:31] again. Looks to the middle of the field.
[02:12:32] Pass is complete to the middle of the
[02:12:34] field. It's Oscar Del, the rookie. Just
[02:12:36] his sixth reception of the year. Look at
[02:12:38] this formation for the Saints. They
[02:12:41] direct snap to Had. He fakes the
[02:12:44] handoff, rolls to his right, HEADING
[02:12:45] TOWARD THE PYLON. HE DIVES. HE'S IN.
[02:12:48] TOUCHDOWN SAINTS.
[02:12:52] >> And they're going to be within one
[02:12:53] score. He's going to be reading this
[02:12:55] defensive end right there. And once he
[02:12:58] goes after Chimera, bam, he keeps it
[02:13:02] himself.
[02:13:04] >> And
[02:13:04] >> I thought he was going to option it to
[02:13:06] Rattler for a particularly here at home
[02:13:08] at Bank of America Stadium. They give it
[02:13:10] to Hubard. And Hubard breaks free. Huard
[02:13:12] across the 40. Huard has a first down.
[02:13:15] He's thrown down at the 43 and 1/2 yd
[02:13:18] line. Kool-Aid McKinstry made the
[02:13:20] tackle.
[02:13:21] >> Hey, we're good. We're good. Here we go.
[02:13:25] >> Young fakes the hand off to Hover,
[02:13:26] throws quickly to the near side.
[02:13:28] Cooker's got it. And Coker's got a first
[02:13:29] down.
[02:13:31] >> Heard somebody yell RPO. It wasn't that.
[02:13:33] It was just a Coker on the sideline. And
[02:13:35] Coker.
[02:13:40] >> Third down underneath Coker. And Coker
[02:13:42] is ripped out at the 25 yd line. It's a
[02:13:45] big stop.
[02:13:45] >> Yeah. Studsman stops him and holds them
[02:13:47] to a field goal.
[02:13:49] >> A 42 yd field goal attempt.
[02:13:54] Snap is good. Hold is good. Kick is on
[02:13:56] the way. And it is good. And it's a
[02:13:58] two-score game. 4535.
[02:14:03] They're chatting Chuba Hubard's name
[02:14:05] again here at Bank of America.
[02:14:07] Young throws. Pass complete. McMillan.
[02:14:10] He's got it. First down and more. And he
[02:14:12] drags his defender to the 11 yd line.
[02:14:14] Blackman made the tackle. Hovered in the
[02:14:18] back field with treble eye formation.
[02:14:22] Everybody tight to the line. They go to
[02:14:23] Huard to his right and Huard is TOWARD
[02:14:26] THE END ZONE. THEY'RE GOING TO MARK HIM
[02:14:28] DOWN AT the half yd line. It is a first
[02:14:30] down.
[02:14:32] His knee must have been down
[02:14:35] that the Panthers have scored 50 points
[02:14:38] or more in a ball game.
[02:14:41] >> I want to go back to something that Dave
[02:14:43] Canalis told us. And as we take a second
[02:14:45] look at that touchdown there by Chuba
[02:14:47] Hubard.
[02:14:49] On second down and 10, Noah Fan, the
[02:14:52] tight end in motion. Rattler pressure
[02:14:55] come and intercepted. Mike Jackson, his
[02:14:59] first INT of the year.
[02:15:04] And it's the second interception of the
[02:15:06] day for Rattler.
[02:15:10] He'll give it off to Brooks. And Brooks
[02:15:13] bounces to the right. Brooks has the
[02:15:15] first down. Brooks carries a defender.
[02:15:18] Well, that's a great sign. Howen makes
[02:15:21] the tackle eventually
[02:15:26] >> Young hands it off to Brooks. Brooks
[02:15:28] needs to get to THE 26. HE DID AND MORE.
[02:15:32] He slides down just a hair past the 26
[02:15:36] yd line. Big day again for the Panthers.
[02:15:40] Eye opening season for Chuba Hubard.
[02:15:44] Over 1,500 scrimmage yards this year.
[02:15:47] Bryce Young will take a D. And that'll
[02:15:49] do it for our entire crew. I'm Tom
[02:15:51] McCarthy. So long from Charlotte, North
[02:15:54] Carolina. It is time for bonus coverage
[02:15:57] after a 5235 Panthers win. Let's head
[02:16:00] out to East Rutherford.
[02:16:06] Feels like a Seattle Sunday in December.
[02:16:09] 46° rainy conditions at Lumen Field as
[02:16:13] the Seattle Seahawks and New York Giants
[02:16:15] meet in a crucial week 14 showdown. Adam
[02:16:19] alongside the Hall of Famer Drew Brees.
[02:16:21] Seattle won the toss and defer. Jason
[02:16:24] Meyers with a squiver to start the day,
[02:16:26] but that's going to be well short of the
[02:16:28] landing zone and it's going to be
[02:16:29] excellent field position for the New
[02:16:31] York Giants.
[02:16:35] >> [cheering]
[02:16:36] >> PRESSURE COMING FROM THE SEAHAWKS AND IT
[02:16:38] GETS TO MCCARTHY. IT IS A SACK AND IT'S
[02:16:41] DEVIN WITHERSPOON, THE CORNERBACK with
[02:16:43] his third of the year. He had two pass
[02:16:45] breakups in THAT GAME. PRESSURE COMING.
[02:16:48] BLOCK PUNT. IRVIN CHARLES WILL FLAG IT
[02:16:51] DOWN FOR THE SEAHAWKS INSIDE THE 35. IT
[02:16:55] WAS BLOCKED BY CHARLES AND HE'S GOT IT
[02:16:57] FOR the Hawks.
[02:16:59] [cheering]
[02:17:00] as a high first round pick and he just
[02:17:02] continues to get better and better each
[02:17:03] week.
[02:17:04] >> Carter is back after missing last week
[02:17:05] with a neck injury. LITTLE SHOVEL PASS
[02:17:08] INSIDE. CHARMIN TOUCHDOWN. SEAHAWKS take
[02:17:11] advantage of the block punt and score.
[02:17:16] [cheering]
[02:17:18] Fourman rush typical of Seattle. And it
[02:17:21] is Malik Neighbors who makes the catch
[02:17:24] at the 41 yd line. Touchdown by Job.
[02:17:30] >> They give it to Scataboo and he's able
[02:17:32] to muscle his way through and he picks
[02:17:34] up a good run inside the 30. 12 yds
[02:17:37] there for Cam Scataboo. A first down.
[02:17:41] [cheering]
[02:17:42] Empty set. McCarthy punks twice and
[02:17:46] rolls out.
[02:17:48] BACKING, THROWING BACK OF THE END ZONE.
[02:17:50] GOT A MAN. GOT A TOUCHDOWN. GOT ISAIAH
[02:17:53] LIKELY.
[02:17:56] >> [cheering]
[02:17:56] >> PLAYS WITH HIS legs and and in these
[02:17:58] conditions, this is a heck of a throw.
[02:18:00] At first, I was sitting there going,
[02:18:02] "Run, run." But he sees Isaiah likely
[02:18:05] >> and they're going to lead on the big
[02:18:06] play. They've done this all year since
[02:18:08] JJ McCarthy got into the starting
[02:18:10] lineup. 19 yd touchdown a moment ago.
[02:18:12] >> And you know, something's got to give
[02:18:14] today because this is a a Seahawks
[02:18:16] defense that does not allow the big
[02:18:18] play. So, nice job by that offense of
[02:18:21] overcoming
[02:18:24] Rasheed Shahed, you talked about the
[02:18:26] special teams ability of the Seattle
[02:18:28] Seahawks. He takes it out near midfield.
[02:18:34] >> Blitz coming from the Giants. Darnold
[02:18:36] maneuvering,
[02:18:37] buying time, THROWING BEHIND JACKSON
[02:18:40] Smith and Jigma. What an adjustment for
[02:18:42] one of the top receivers in the league.
[02:18:44] First down.
[02:18:48] On second and five, a check to the run
[02:18:50] and Charbanet with a nice move and a
[02:18:52] first down into the red zone down inside
[02:18:54] the 15 near the 10. A good run for
[02:18:57] Charbanet.
[02:19:00] Darnold quick throw slant broken up.
[02:19:03] Pulson Adbo against Jackson Smith and
[02:19:06] Jigba.
[02:19:08] Jacob Bobin Moyer and is in his fourth
[02:19:11] game as the long snapper for Chris
[02:19:12] Stole. Michael Dixon is with the team
[02:19:14] today. He handles the high snap and
[02:19:17] Jason Meyers
[02:19:18] >> at 6'3, 220 lbs. But this guy is one of
[02:19:22] the elite defensive players in football.
[02:19:25] McCarthy rifle shot got a man and this
[02:19:27] is his speedster and Xavier Gibson who's
[02:19:31] been more involved over the last month.
[02:19:33] These are two very good possession teams
[02:19:35] in the top eight each in the NFL in time
[02:19:37] of possession this year. Here's second
[02:19:40] and 10. Rifle shot and it is caught by
[02:19:43] Neighbors who takes a big hit from the
[02:19:45] backside from Derek Hall. [cheering]
[02:19:51] Third and five. SEAHAWKS GET TO MCCARTHY
[02:19:54] AND IT'S JULIAN LOVE, the former GIANT
[02:19:57] WHO KNOCKS HIM DOWN FOR the sack. His
[02:19:59] first of the season.
[02:20:01] Seven field goals in 30 tries trying to
[02:20:03] knock this one out from 47.
[02:20:07] No good.
[02:20:09] And the Seahawks maintain the lead.
[02:20:15] On third and 12, McCarthy's got an open
[02:20:18] man close to the sticks. It's Eric
[02:20:20] Sabbert, the blocking tight end. That's
[02:20:22] only his fourth catch all season, but
[02:20:25] they take it out to the 45 yd line. So,
[02:20:27] a gain of 10.
[02:20:30] [cheering] The go fullback WITH RICARD
[02:20:32] HERE. SCATTER TRIED TO PUSH HIM. IT'S
[02:20:34] ERNEST JONES COMING UP WITH THE STOP.
[02:20:37] one of the best tacklers in the NFL this
[02:20:39] season.
[02:20:40] >> They do it
[02:20:41] >> on the first carry all season for
[02:20:44] Ricard. They went to him on third and
[02:20:46] one and could not convert. And now
[02:20:48] here's the dangerous Rasheed Shahed.
[02:20:52] There goes THE DANGEROUS RASHEED SHAHED
[02:20:55] DOWN INSIDE THE 25. AND special teams
[02:20:58] continues to dominate for Seattle. We'll
[02:21:01] check the penalty flag.
[02:21:03] >> This is also where you can get those
[02:21:04] tight ends involved. Big targets in the
[02:21:06] red zone. Big catch radiuses.
[02:21:08] >> Partners on the left. Darnell throws
[02:21:12] will come back for Rasheed Shaheen and
[02:21:14] he's got the first down. It's first and
[02:21:16] goal for Seattle.
[02:21:17] >> Yeah, critical down. You're definitely
[02:21:19] defending the run here which means we're
[02:21:21] man-to-man outside Deontay Banks on JSN.
[02:21:24] >> DARNOLD HAS IT DEFLECTED. A LEAPING
[02:21:26] ATTEMPT BY COOK WHO HAS NOT BEEN
[02:21:29] targeted today. And he ends up making
[02:21:31] the catch and being
[02:21:34] See who got it. It was DJ Reer who got
[02:21:36] the hands on it and cup alertly with the
[02:21:39] catch.
[02:21:44] Big third down. Here's McCarthy
[02:21:46] maneuvering. He's got some room to run
[02:21:48] and he smartly uses Ricard as a blocker.
[02:21:51] STAYS IN BOUNDS TO GET MORE yardage down
[02:21:54] to the 39 yd line. Play clock's winding
[02:21:57] down again. They just get the play off.
[02:22:00] Witherspoon is on a corner blitz. THROW
[02:22:02] DOWN THE MIDDLE OF THE FIELD IS CAUGHT
[02:22:03] BY MALIK NEIGHBORS.
[02:22:07] Working all THE WAY DOWN INSIDE THE 10
[02:22:09] YD LINE.
[02:22:10] >> Dropped Malik Neighbors. They let him
[02:22:12] go. Two guys jumped Isaiah likely. They
[02:22:14] probably thought they could get that one
[02:22:16] again.
[02:22:17] >> Instead, they'll settle for the Zabata
[02:22:20] field goal. And at the very least, the
[02:22:22] Giants get points at the end of the
[02:22:24] first half in what was a very tight
[02:22:25] two-minute drill. It'll be Seattle ball
[02:22:27] to start this second half from the 34 yd
[02:22:30] line.
[02:22:31] Darnold a couple of touchdown passes in
[02:22:33] the first half. Rifles to start this one
[02:22:36] and it's a connection for a first down
[02:22:38] as he finds Jackson Smith and Jigbbo for
[02:22:40] his second catch of the day.
[02:22:42] >> There's just so much variety in what
[02:22:43] he's able to do and it all looks the
[02:22:45] same.
[02:22:47] >> Darnold off the playaction fake up and
[02:22:49] downfield. So there's the check down and
[02:22:51] it's a good game for Charvin.
[02:22:54] Catch and run down inside the 35 of New
[02:22:56] York. Darnold empties it out. Wilson,
[02:22:59] the former Packer, is in the slot.
[02:23:02] >> Darnold pumps and throws underneath
[02:23:05] Jackson Smith and Jigma. First down into
[02:23:07] the red zone down the stretch here, your
[02:23:10] ability to win in a lot of different
[02:23:11] ways offensively to complement the
[02:23:13] defense you have is going to be key for
[02:23:15] the Seahawks.
[02:23:16] >> Darnold backs, THROWS, FLOATER, CORNER,
[02:23:20] IT IS CAUGHT. WHAT A CATCH. ONE OF THE
[02:23:23] BEST OF THE YEAR FOR SMITH AND JIGBA.
[02:23:28] This is Drew Phillips, the this nickel
[02:23:31] slot in coverage on JSN. The most
[02:23:34] impressive part of this is at the top of
[02:23:35] the route. Watch how he he recognizes he
[02:23:38] has to come back setting the edge. They
[02:23:40] just have so many really good players
[02:23:42] that they love in one-on-one matchups.
[02:23:44] [cheering]
[02:23:45] >> They rush just four AND THEY STILL GET
[02:23:47] to McCarthy who's able to avoid it
[02:23:49] initially. He will not avoid the second
[02:23:51] surge from Leonard Williams.
[02:23:54] [cheering]
[02:23:59] Birden long batted down.
[02:24:03] >> Dante Fowler gets his hand up yet again.
[02:24:08] >> Seven penalties against the Giants, six
[02:24:10] against Seattle today. QUICK PRESSURE
[02:24:13] AND IT'S KON TIBIDO. HIS FIRST SACK IN
[02:24:16] 441
[02:24:18] days.
[02:24:21] [cheering]
[02:24:24] >> Open the 25. MCCARTHY WITH PRESSURE
[02:24:27] COMING. GETS WRAPPED UP AND FLUNG DOWN
[02:24:29] BY MURPHY. Team leader with seven sacks
[02:24:32] for Seattle.
[02:24:35] [cheering]
[02:24:38] McCarthy going to take a deep shot
[02:24:41] [applause] down the sideline. Incomplete
[02:24:43] this half. As KP was alluding to, six
[02:24:46] Giants plays, three incompletions, three
[02:24:49] negative plays so far. hard. It's
[02:24:50] another three and out
[02:24:51] >> of this offense and gets them back to
[02:24:53] really where they were going into the
[02:24:55] playoffs last year.
[02:24:58] >> Darnold downfield past the sticks. JSN
[02:25:01] first down
[02:25:03] >> and he certainly has the targets to be
[02:25:05] able to to push it.
[02:25:08] >> Third and short. Charmin
[02:25:12] second effort. First down
[02:25:15] will keep him down for the rest of the
[02:25:17] year. He filled in early in the year and
[02:25:18] then backto-back weeks about a month
[02:25:20] ago. Screen pass. JSN MAKING A MOVE.
[02:25:23] STILL ON HIS FEET. TOUCHDOWN. SMITH AND
[02:25:26] JIGBA. ANOTHER DAZZLER.
[02:25:32] >> Just gets lined up on the wrong side. He
[02:25:35] attempts to run late. He's the one
[02:25:37] responsible for covering Jackson Smith
[02:25:40] and Jigba.
[02:25:42] >> And then he got picked by his own guy.
[02:25:44] >> By his own man. And
[02:25:46] that's not the guy you long with five
[02:25:49] defenders up on the line of scrimmage.
[02:25:51] And looks here comes the pressure. Here
[02:25:53] it comes. McCarthy eludes it initially.
[02:25:56] [cheering]
[02:25:57] Still on the move ACROSS HIS BODY.
[02:25:59] LUNGING catch likely makes a man miss.
[02:26:02] He'll be down at the 40. A couple of
[02:26:04] yards shy of the markers. Giants have
[02:26:07] been a very good fourth down offense in
[02:26:09] converting this year. They need two.
[02:26:11] THEY'RE GOING TO GO DEEP AND IT'S GOING
[02:26:13] TO BE PICKED.
[02:26:14] AND GUESS WHO? RODNEY THOMAS ON THE
[02:26:18] FIELD FOR the injured Tai Okana has his
[02:26:21] first interception since 2023.
[02:26:24] >> Now they're in a situation where they're
[02:26:26] down three scores.
[02:26:30] >> And Sam Darnold off play action taking a
[02:26:32] shot. JACKSON SMITH AND JIGBA SEPARATES.
[02:26:37] HE CAN FLY.
[02:26:39] AND HE CAN FLY TO THE END ZONE FOR A
[02:26:41] THIRD TIME TODAY.
[02:26:47] This is just
[02:26:49] JSN doing what JSN does. He hasn't just
[02:26:53] run a pure go route all day today. He's
[02:26:55] run so many of these comebacks. And I
[02:26:58] don't know if Deontay Banks was sitting.
[02:27:00] >> Doesn't necessarily have to be hard
[02:27:01] contact, but a pressure on McCarthy.
[02:27:04] That's another pressure. That's another
[02:27:06] sack. This time it's Fowler.
[02:27:09] his fifth career sack against the New
[02:27:11] York Giants in 10 games.
[02:27:14] [cheering]
[02:27:17] Loads it up again, takes a shot to the
[02:27:20] end zone, and Witherspoon was in
[02:27:24] coverage against Jaylen Hyatt. And flags
[02:27:26] come flying in and he's had one in three
[02:27:29] straight games.
[02:27:31] Oh, he lost it.
[02:27:34] PICKED IT BACK UP NOW AND IT IS
[02:27:37] INTERCEPTED.
[02:27:38] A BROKEN PLAY GETS BUSTED BY ERNEST
[02:27:41] Jones
[02:27:44] and the Seahawk defense lights up the
[02:27:47] Pacific Northwest yet again.
[02:27:49] >> They not only did that but they
[02:27:50] complemented it with the big plays to
[02:27:52] JSN
[02:27:54] and certainly have them feeling really
[02:27:56] good now after the last two appearances.
[02:27:58] >> THERE GOES EMANUEL WILSON NOW. FINALLY
[02:28:01] ADVO catches up to him down inside the
[02:28:03] New York 35 yd line.
[02:28:07] mentor against protege and you can
[02:28:08] almost see John Harbaugh's lips, I'm
[02:28:10] proud of you. Telling Mike McDonald, a
[02:28:12] man he hired as an intern in 2014
[02:28:15] with the Baltimore Ravens spent almost a
[02:28:17] decade together between assistant coach,
[02:28:19] defensive coordinator. They square off
[02:28:21] for the first time today as head coaches
[02:28:24] and Mike McDonald's team dominant in a
[02:28:26] victory today. More after this,
[02:28:31] we welcome you to Allegiance Stadium in
[02:28:33] Las Vegas and the NFL on CBS today. It's
[02:28:36] a battle in the AFC West between a
[02:28:39] couple old friends, the Las Vegas
[02:28:41] Raiders and the Los Angeles Chargers
[02:28:43] looking for their second win of the
[02:28:45] season. Las Vegas playing meaningful
[02:28:47] football into the month of December for
[02:28:50] the first time in a couple of years.
[02:28:51] Still alive in the playoff mix.
[02:28:53] Cleveland about to be a winner over
[02:28:55] Atlanta. So that means the Raiders have
[02:28:56] to win.
[02:29:01] Raiders bring four. Herbert gets it out
[02:29:03] and delivers. That'll be a first down
[02:29:05] connection to Darius Davis who's back in
[02:29:08] the lineup today for the Chargers.
[02:29:09] Didn't
[02:29:13] >> Herbert from the gun on third and six
[02:29:16] pocket money Herbert going to run for
[02:29:18] it. Another first down play by Herbert.
[02:29:21] See playoff picture. What a big win
[02:29:23] there for the Bengals. Herbert second
[02:29:25] down pass finds the waiting arms of
[02:29:28] Johnston. Breaks the initial tackle
[02:29:30] momentarily. That's going to get a
[02:29:32] Chargers first down. can in fact handle
[02:29:34] all the different communication.
[02:29:36] >> Raiders bring four. HERBERT STEPS UP,
[02:29:38] SLINGS ONE TO THE END ZONE. [cheering]
[02:29:41] MCCUNKI TOUCHDOWN.
[02:29:47] >> Justin Herbert leads an 11play drive.
[02:29:50] >> Look a little bit like Justin Herbert,
[02:29:52] but watch Makoni at the top of the
[02:29:53] route. That little rocker step and
[02:29:55] that's what gets that separation.
[02:29:57] Herbert steps up into the pocket. Know
[02:29:59] when to dump the ball off, but don't go
[02:30:01] backwards. Mendoza to the air to begin
[02:30:05] and he's going to complete Jack Bish.
[02:30:08] That'll be a first down completion.
[02:30:10] >> Twe Palotu and Khil Mack have to be a
[02:30:12] constant presence in that back field.
[02:30:14] >> Play action from Mendoza.
[02:30:17] Flushed out of the pocket. Little fake.
[02:30:19] He's going to run for it and they're
[02:30:21] going to save the first down. Nice
[02:30:23] effort defensively.
[02:30:24] >> But when you watch Genty, he gets hit at
[02:30:26] or behind the line of scrimmage on over
[02:30:28] half of his carries. They just haven't
[02:30:30] given him a lot of room. Genty again
[02:30:32] takes the snap. Little jet sweep action.
[02:30:34] This is Devin Tommpkins.
[02:30:38] >> And they did a great job shutting down
[02:30:39] the number one run game last week
[02:30:41] against Tampa Bay.
[02:30:43] >> Mendoza fakes the handoff. Here they
[02:30:45] come. Mendoza
[02:30:47] going to lose yardage as the Chargers
[02:30:49] get to him for the first time today.
[02:30:51] >> It was just a small sack.
[02:30:54] >> Mendoza steps up in the pocket and
[02:30:56] completes. First down. It's Bowers.
[02:31:00] Raiders, just make sure you don't go
[02:31:01] backwards. Get enough yards to kick a
[02:31:03] comfortable field goal.
[02:31:04] >> Hand off Genty going to get him
[02:31:07] >> much better on that potential field goal
[02:31:09] attempt here. A pick up of eight to get
[02:31:11] him inside the 20. Matt Gay who hit that
[02:31:13] go-ahead field goal to win the game in
[02:31:15] Cleveland with about six and change
[02:31:17] left. Raiders ended up holding on for
[02:31:19] the win. And he is good here as it
[02:31:22] continues to get interesting not only in
[02:31:24] the West but the AFC at large. Hand off
[02:31:29] to Hampton.
[02:31:32] [applause and cheering]
[02:31:35] Herbert second down pass. IT'S JOHNSTON
[02:31:37] BREAKING A TACKLE. JOHNSTON SHOWING THE
[02:31:40] WHEELS AND HE WILL SCORE.
[02:31:44] NO FLAGS,
[02:31:46] 70 yds.
[02:31:48] AND HOW ABOUT THIS START FROM the
[02:31:50] Chargers in the open field that they
[02:31:52] have been seemingly waiting for since
[02:31:54] they drafted him in the first round.
[02:31:57] Herbert [music] to Johnston and the
[02:31:59] Chargers making their early statement
[02:32:01] here in Vegas.
[02:32:03] >> Grown man at full speed.
[02:32:05] >> Very challenging.
[02:32:07] >> So they replayed it down. Third down
[02:32:10] pass as the laser beam is caught.
[02:32:13] Michael Mayer going down low for it.
[02:32:16] >> Personally, I would love to see the
[02:32:18] competition committee go to the players
[02:32:20] and let them weigh in and say we believe
[02:32:22] these are fouls and these aren't. And
[02:32:24] then take it from there. All right, we
[02:32:26] have Vang Gene again as Bowowers is
[02:32:27] trying to go up high. Would have been a
[02:32:30] incredible one-handed catch. They could
[02:32:32] put in so many different positions to
[02:32:34] find the key matchups to try to win down
[02:32:36] the field.
[02:32:37] >> Good running start today for Genty. And
[02:32:39] they're going to get him now behind the
[02:32:41] line of scrimmage.
[02:32:42] >> And Mayor, they just don't have that
[02:32:44] person, that go-to target on third down
[02:32:46] that they can trust.
[02:32:49] >> This is Mendoza going through his reads
[02:32:51] to a little bit behind Genty, the
[02:32:53] intended target coming over the middle.
[02:32:56] So Matt Gay, you hit from 38. Alex Ward
[02:32:59] is the long snapper. AJ Cole the holder
[02:33:02] and the operation is sound yet again for
[02:33:06] the Raiders.
[02:33:07] >> He lets them extend this drive and just
[02:33:09] think he got a chance to finally get
[02:33:11] them to third and long. Another penalty
[02:33:12] wipes it out. Herbert faked the pitch to
[02:33:15] Hampton. Going to run for it. Turns the
[02:33:17] corner and he's got it. Herbert staying
[02:33:20] in bounds. Crosby had a shot. See what
[02:33:24] Herbert has done in the red zone till
[02:33:25] this point. Raiders again bring clinging
[02:33:27] for Herbert's pass complete. Nooku
[02:33:31] extending
[02:33:33] waiting for the signal. They're going to
[02:33:35] mark him short.
[02:33:37] What a play by Nooku.
[02:33:39] >> You see right above the thighs making
[02:33:41] contact but just not enough for me to
[02:33:43] overcome.
[02:33:44] >> Potentially tough late for the Chargers.
[02:33:46] Hampton trying to bang his way close to
[02:33:49] the 2 and 1/2 yd line. Hampton
[02:33:51] [cheering] to take this up the middle,
[02:33:52] but Herbert on the bootleg is always an
[02:33:54] option here to watch. Herbert keeps it
[02:33:57] on the keeper. Touchdown.
[02:34:02] [cheering]
[02:34:03] Justin Herbert going to get his third
[02:34:06] rushing touchdown of the season. Proud
[02:34:09] of Crenaw High School and Matt Crosby.
[02:34:12] This is Malik Washington. That's a drive
[02:34:14] starter arch that the Raiders
[02:34:16] desperately needed. almost any
[02:34:18] quarterback regardless of their
[02:34:20] experience level.
[02:34:23] >> Quick release here on a third and eight.
[02:34:25] Gent doing some dancing on the sideline
[02:34:28] in just three and a half games. Here we
[02:34:30] go. Chargers bring an extra rusher.
[02:34:32] Mendoza somehow escapes. Gets it out for
[02:34:36] the first down. Incredible. It's Bowers.
[02:34:40] >> Chris Olirri is bringing the house.
[02:34:43] Mendoza's third down pass is caught.
[02:34:47] Jaylen Naylor.
[02:34:50] >> Here we go. Fourth and two. Mendoza
[02:34:53] protected. Here comes M. Mendoza's pass
[02:34:56] is incomplete. Boy, Mack getting just
[02:34:59] enough pressure. Interesting play call.
[02:35:01] You think maybe you run it to try to
[02:35:03] force the Raiders to to burn a timeout.
[02:35:06] Could work out perfectly here. Their
[02:35:08] pass is caught. First down Johnston as
[02:35:11] his big half continues. And so far in
[02:35:14] this game, he's been able to do just
[02:35:16] that.
[02:35:17] >> Herbert goes through his reads, steps up
[02:35:19] in the pocket, SLINGS ONE, AND IT'S
[02:35:22] CAUGHT. JOHNSTON,
[02:35:24] >> the Chargers receivers have been able to
[02:35:26] win that matchup.
[02:35:29] Herbert on third and three, going to
[02:35:32] maybe run for it. He whiz, takes a SHOT
[02:35:34] AND HE'S GOT IT. They force the Raiders
[02:35:38] to communicate and defend your best play
[02:35:40] in a tempo situation. Herbert to the END
[02:35:44] ZONE AND THAT THING IS PICKED. DID HE
[02:35:46] PICK THAT? It's McCoy.
[02:35:51] >> Really what they're capable of with who
[02:35:52] they brought in on the offensive line
[02:35:54] and also with where they drafted Ashton
[02:35:56] Genty last year. Raiders pick up the
[02:35:59] blitz. They give Mendoza the time. We'll
[02:36:01] check the flag. Genty in the meantime
[02:36:03] has a first down on the catch and run.
[02:36:06] >> They use Genty and have him run wide
[02:36:08] receiver routes downfield. Mendoza
[02:36:11] slinging one. It's Bowers over the
[02:36:14] middle. He's going to get inside the 20
[02:36:16] and the Raiders enter the red zone.
[02:36:19] >> They end up going backward for some
[02:36:21] reason. And now Mendoza's at third and
[02:36:22] long.
[02:36:24] >> Mendoza
[02:36:25] trying to buy some extra seconds. Throws
[02:36:28] over the middle and it's incomplete.
[02:36:31] Intended target was Naylor rushing
[02:36:33] Mendoza through his progressions.
[02:36:36] Matt Gay's perfect afternoon continues
[02:36:40] same way that the players do. You think
[02:36:42] about how you would handle certain
[02:36:44] situations
[02:36:45] with all the offensive minds that he's
[02:36:47] coached with as Herbert is going to get
[02:36:49] leveled.
[02:36:51] First sack for the Raiders. Tonka
[02:36:54] Hemingway getting there first.
[02:36:57] >> Chargers have been able to convert on
[02:36:58] some of these so far in this game.
[02:37:00] Herbert gets it to Maki quickly just
[02:37:03] trying to get him into open space and
[02:37:05] they're going to be well short. That was
[02:37:07] in their last drive. They really haven't
[02:37:09] been able to build the play action game
[02:37:11] off of that.
[02:37:12] >> Fake handoff to Washington. Little
[02:37:14] slight of hand. They pull it back. Get
[02:37:15] it to Connor Hayward and throw deep to
[02:37:18] him. But again, just not somebody that
[02:37:20] can consistently win one-on-one has
[02:37:22] shown up for the Raiders. Mendoza boy
[02:37:24] threads the needle. It's Mayor going to
[02:37:27] get out to the 45, maybe the 46 when you
[02:37:31] don't have your feet set.
[02:37:34] >> Tough set of circumstances, but a little
[02:37:36] flee flicker action. MENDOZA NEAR SIDE
[02:37:39] AND HE GETS IT TO HIS GUY. IT'S TUCKER.
[02:37:42] The defense is limited by the looks that
[02:37:44] they can give the quarterback.
[02:37:49] >> Would be about a 43 yd field goal FROM
[02:37:50] HERE. FOOTBALL IS LIVE. IT'S KNOCKED OUT
[02:37:53] OF THE HANDS OF Mendoza
[02:37:55] waiting for the signal.
[02:37:58] >> What's going on at the bottom of that
[02:38:00] pile?
[02:38:01] >> Well, that was
[02:38:01] >> saw the football scored out at the end
[02:38:03] of that play. I believe the Raiders have
[02:38:04] maintained possession.
[02:38:07] >> Again, his career long 59
[02:38:11] operation looks good and the kick right
[02:38:14] down Broadway.
[02:38:17] Something so small can affect so much
[02:38:20] with the way he takes the snap.
[02:38:22] >> Certainly first year in a new system
[02:38:24] part of the story. Herbert
[02:38:27] slinging one again. It's McCunki on a
[02:38:29] first down completion.
[02:38:31] >> And so this unit hasn't had a lot of
[02:38:33] time on task together and that just adds
[02:38:35] to some of the issues.
[02:38:37] >> Herbert on third and two's going to run
[02:38:39] for it again. First down and more. hard
[02:38:42] stiff arm at the end of that play with
[02:38:44] Nico Dean coming heavy. [cheering]
[02:38:49] What a Shane day dial up here. Crosby
[02:38:51] coming around the edge. HERBERT GETS IT
[02:38:53] OUT. IT'S CAUGHT. TOUCHDOWN. A run. Day
[02:38:56] Gadston.
[02:39:00] Herbert again in the face of pressure. A
[02:39:04] 17 yd strike to Gadston. What an
[02:39:07] offensive day for the Chargers.
[02:39:10] Arande Geston able to bust his way in
[02:39:13] for six. All smiles.
[02:39:16] It just shows you how deep the NFC is.
[02:39:19] >> Just incredible. Some wild finishes.
[02:39:21] Mendoza bottled up and Mendoza sicked.
[02:39:24] It's Mech.
[02:39:27] >> He also said he's been his source of
[02:39:29] motivation. I'll come back and tell you
[02:39:30] why.
[02:39:32] >> Just amazing indeed to see Mack do his
[02:39:34] thing still at the age of 35. This one
[02:39:36] wide open. It's Bish.
[02:39:38] >> Wow. trying to breathe life into this
[02:39:40] Vegas offense. Bash boy, hard spill has
[02:39:44] really hurt them here today.
[02:39:48] >> Chargers again come with an extra
[02:39:50] rusher. Mendoza dancing. Mendoza goes
[02:39:53] down.
[02:39:54] >> Any part of their obvious passing game
[02:39:58] hasn't had any opportunity today. And
[02:40:00] the kick from Gay is no good. [cheering]
[02:40:05] We just can't figure out a way to get
[02:40:06] past the 15 yd line. Chargers going to
[02:40:08] stay with their ground game here on
[02:40:10] second. Down that second stab by
[02:40:12] Hampton.
[02:40:14] [cheering]
[02:40:17] >> Raiders bring five. Chargers try to
[02:40:20] protect Herbert down again.
[02:40:24] >> I don't know who was more aggressive,
[02:40:25] you and your vest indoors or Justin
[02:40:27] Herbert throwing the football today.
[02:40:29] Mendoza play action from his own end
[02:40:31] zone across his body. Gets it to the
[02:40:33] tight end to Ian Thomas
[02:40:35] has absolutely come to life. Coming into
[02:40:37] this game, Mendoza, the most pressured
[02:40:39] quarterback in the NFL.
[02:40:41] >> AND RIGHT ON Q, THEY BURY HIM AGAIN.
[02:40:43] They're going to mark him out of the end
[02:40:45] zone.
[02:40:46] It was Thiier Tart. And now you're
[02:40:49] seeing Tiier Tart and Die get in on the
[02:40:52] action. Here comes another blitz. Here
[02:40:53] they come up the middle. Mendoza on
[02:40:56] fourth down. It's going to fall
[02:40:58] incomplete.
[02:40:59] We're now hoping to get their second win
[02:41:01] of the year. Looking to put the
[02:41:02] finishing touches on this Raiders team.
[02:41:04] Hand off Hampton. and he's GOING TO SPIN
[02:41:06] HIS WAY IN for the touchdown.
[02:41:09] [cheering]
[02:41:09] And the LA Chargers
[02:41:12] just about ready to turn out the lights
[02:41:14] on the Raiders the previous three four
[02:41:17] weeks
[02:41:18] able to get in for six. Quarterbacks get
[02:41:21] all the attention and Herbert is
[02:41:23] obviously the big story, but if you
[02:41:25] don't get a chance to go 17 and get 17
[02:41:28] games under your belt, I know there's a
[02:41:30] you know there's philosophies and
[02:41:31] different debates for Suda Mendoza in
[02:41:34] this game. Saw Derwin James down on that
[02:41:37] right uh Charger sideline out since the
[02:41:40] early part of the season. Have to wonder
[02:41:41] if we're going to see him at all before
[02:41:42] the end of the year as we are inside of
[02:41:45] four minutes left.
[02:41:49] >> Okonnell
[02:41:52] throws to the END ZONE. HE'S GOT TUCKER.
[02:41:55] TOUCHDOWN.
[02:42:00] >> That's what you're going to get from
[02:42:00] Tucker. You're going to get double
[02:42:02] moves. You're going to get crossing
[02:42:03] routes. You're going to get routes that
[02:42:06] stretch the field and you know a veteran
[02:42:08] out there like Dante Jackson. You know
[02:42:10] he's
[02:42:10] >> Raiders going to go for two to try to
[02:42:11] get this to a 14-point differential.
[02:42:15] Okonnell looking back at the end zone
[02:42:18] and it is broken up. Nicely done by
[02:42:21] Elijah Molden.
[02:42:26] And not sure what happened there. It's
[02:42:28] recovered by the Chargers. Troy Dye
[02:42:32] going to scoop it up and run it in for
[02:42:35] six.
[02:42:39] [cheering]
[02:42:41] Not exactly
[02:42:43] what Clint Kubiaak had in mind. It was
[02:42:45] Tommy Iikenberg who lined up over the
[02:42:48] ball to kick out to be die running it
[02:42:52] back for 37.
[02:42:55] Iikenberg just didn't quite get enough
[02:42:57] leg on it. That's a live football.
[02:43:04] [applause and cheering]
[02:43:06] >> Going to hand off to Genty.
[02:43:09] I beg you pardon. Washington. And boy,
[02:43:11] did he get a first down. I think he did.
[02:43:14] >> A crazy life of a coach week to week in
[02:43:17] the NFL and an entire staff for that
[02:43:20] matter after they relieve Mike McDaniel
[02:43:23] of his offensive coordinator position on
[02:43:26] Monday. on a beautiful day from Santa
[02:43:29] Clara and Levi Stadium. [music] It's
[02:43:31] America's game of the week. This NFC
[02:43:33] West showdown between the LA Rams and
[02:43:36] the San Francisco 49ers.
[02:43:38] >> Limited possession type of offense in
[02:43:41] Los Angeles. And it only works with an
[02:43:44] elite defense.
[02:43:45] >> You see Stafford with this inexperienced
[02:43:46] wide receiver group moving pieces across
[02:43:48] the board and then handed it off to
[02:43:50] Blake Corm. And Corm's GOT A BIG HOLE.
[02:43:53] STAYS ON HIS FEET INTO SAN FRANCISCO
[02:43:55] TERRITORY FIGHTING to the 33.
[02:43:59] San Francisco the best defense at
[02:44:01] stopping explosive runs. Corm for 47.
[02:44:05] [cheering]
[02:44:07] He's got it again over the left shot.
[02:44:10] Corm for nine.
[02:44:15] [cheering]
[02:44:15] >> First touch of the day for Williams.
[02:44:17] He's got a nice gain. Kairen Williams to
[02:44:19] the 16.
[02:44:22] First and 10 from the 16. [cheering]
[02:44:26] >> Boot for Stafford. Throws on the move
[02:44:28] into the flats. He's got to complete to
[02:44:30] Claire. Miles Garrett on the other side.
[02:44:32] Healthy today. Third and goal. Stafford
[02:44:35] going in zone and incomplete.
[02:44:38] Tight coverage from up from Upton Stout
[02:44:40] on Daniels. And
[02:44:41] >> they got to stay on track. And you said
[02:44:43] it at that early first down. Stafford
[02:44:46] getting stepped on derailed that red
[02:44:47] zone trip. See the operation right here
[02:44:49] with a new holder in there in Baroner
[02:44:51] and Brandon Mcmanis stays perfect on the
[02:44:53] season from inside of 50 yards. The rim
[02:44:55] >> this is about as elite of a defensive
[02:44:57] player as we have in the entire league.
[02:44:59] Miles get [cheering]
[02:45:00] another flag down. Perie steps up going
[02:45:02] deep. HE'S GOT A WIDE OPEN DEBO SAMUEL.
[02:45:06] We'll see if this stands as they get 53
[02:45:09] yds but he going to flag back around the
[02:45:11] line of scrimmage. Big play after big
[02:45:13] play from the 33 yd line again. Empty
[02:45:18] for Perie.
[02:45:20] Given time going sideline. He's got his
[02:45:22] first hook up to Keenan Allen. And I
[02:45:25] think they've done a nice job managing
[02:45:27] him here down the stretch. Third and
[02:45:28] two.
[02:45:31] Birdie chucking IN THE END ZONE. IT IS
[02:45:34] KD FOR A TOUCHDOWN.
[02:45:36] GEORGE KD PUT SAN Francisco ahead
[02:45:40] in the run game. And then one of the
[02:45:43] final pieces is I think the best true
[02:45:45] inline tight end in all of football does
[02:45:48] the bulk of his damage attached to the
[02:45:49] formation. You don't really see that in
[02:45:52] today's modern NFL, but [cheering] you
[02:45:55] don't see teams play one-on-one.
[02:45:57] >> Well, here's the situation. Third and
[02:45:58] eight where they just have not had the
[02:46:00] answer, not having those targets.
[02:46:03] See if Stafford can find somebody. He's
[02:46:05] got Higgby loose underneath for the
[02:46:06] first down. and Higgby pinballs his way
[02:46:09] to the 45 on a gain of 25. When they're
[02:46:12] on the same page, they've been
[02:46:13] excellent, but there have been those
[02:46:15] breakdowns. Now, both running backs in
[02:46:17] the game here. We'll throw a screen to
[02:46:18] Corm. AND HE'S GOT ALL KINDS of room. A
[02:46:21] block FROM DATSON DOWN TO THE 13. And
[02:46:24] [cheering]
[02:46:27] Stafford looking TO THROW FOR GOING IN
[02:46:29] ZONE. HY CAN'T HAUL IT IN. And then
[02:46:33] perfect inside of 50. He'll stay that
[02:46:36] way and cut it to one.
[02:46:41] On second and seven, Pertie strikes one
[02:46:43] over the middle to Allen for a first
[02:46:44] down to the 42.
[02:46:46] >> You want to play dime the nickel and a
[02:46:47] lot of DBs. We can be physical and run
[02:46:50] the ball right at you.
[02:46:51] >> Pie with a straight drop, but he's been
[02:46:53] so effective this year. He's moved off
[02:46:55] his spine. He takes OFF AND RUNS FOR A
[02:46:58] FIRST DOWN INTO RAMS TERRITORY.
[02:47:01] It's pretty incredible. Caffrey comes
[02:47:02] back in running back. He's got it. hits
[02:47:04] it hard down the middle he goes for
[02:47:07] eight
[02:47:10] off play action
[02:47:13] steps up has McAffrey and Josiah Stewart
[02:47:16] does a nice job to hang with him right
[02:47:18] there that's exactly what you have here
[02:47:19] look at all those big bodies up front
[02:47:22] toss it Maccaffrey lead block from you
[02:47:25] Jack and Christian McAffries to the 15
[02:47:29] still waiting for the first catch today
[02:47:30] from Mike Evans to the bottom of the
[02:47:32] screen they whip IT OVER THE MIDDLE FOR
[02:47:34] A YUSEEK TOUCHDOWN.
[02:47:38] This is routes timing on air. Baron
[02:47:40] Young's the dropper. Watch just get into
[02:47:43] this little pocket and they just don't
[02:47:46] cover him.
[02:47:48] >> Well, you got to worry about KD. Got to
[02:47:50] worry about McAffrey. Got to worry about
[02:47:52] Evans. And then oh yeah, there's the 10
[02:47:54] time Pro Bowl fullback.
[02:47:55] >> It's it it's just the ultimate
[02:47:57] challenge.
[02:47:58] >> Been a whole lot different this year for
[02:48:00] these Rams. It was the top scoring team
[02:48:01] in the NFL last year.
[02:48:03] >> [cheering]
[02:48:03] >> was the top passing offense in the NFL
[02:48:05] last year. And more this Blake Corm with
[02:48:08] another nice run.
[02:48:10] [cheering]
[02:48:11] Third and nine. Stafford has it hit at
[02:48:14] the line and incomplete
[02:48:16] to Forest Buckner.
[02:48:18] >> He's got the superstars around him that
[02:48:19] typically score the points. Warded for
[02:48:21] it right there. Here's a handoff to
[02:48:23] McAffrey straight ahead. First down to
[02:48:26] the 28. [cheering]
[02:48:28] >> Second down and five here out of the
[02:48:30] two-minute warning.
[02:48:32] Curry given time. He finds Evans. First
[02:48:35] catch of the day for Mike Evans. How
[02:48:37] he's embraced all of the elements to
[02:48:39] this 49ers offense and he's brought him
[02:48:41] to life. Five to choose from for birdie
[02:48:43] here. He finds on the sideline Demarcus
[02:48:46] Robinson for a first down.
[02:48:50] >> Now they're coming after him here on
[02:48:52] third down. They flush him, but Makulla
[02:48:54] couldn't get there. Now Py throws out of
[02:48:56] bounds and the blitz effective to force
[02:48:58] the field goal attempt. Panero's been
[02:49:01] perfect inside 50. Just two for six from
[02:49:03] 50 plus though.
[02:49:06] This one sneaks inside the upright. It's
[02:49:09] good.
[02:49:10] They're finding themselves trailing here
[02:49:12] by multiple scores. What's their
[02:49:15] adjustment
[02:49:16] Williams will go right up the gut
[02:49:19] [cheering]
[02:49:19] and an explosive run that'll bring this
[02:49:22] first half to a close. The third and 10
[02:49:24] here. See how many LA brings. Got
[02:49:26] several up at the line of scrimmage and
[02:49:28] bring an extra couple again. And they
[02:49:30] flush bird. HE THROWS BACK AGAINST THE
[02:49:31] GRAIN AND FINDS MCAFFREY.
[02:49:34] MCCAFFREY STILL GOING ALL THE WAY into
[02:49:37] Rams territory. Looked like they had
[02:49:39] him. Instead, it's a gain of 30 to take
[02:49:43] the improv out of Brock Pervy's game.
[02:49:45] Here's Black. Kon Black running hard.
[02:49:48] Black to the 24. Another first down for
[02:49:51] San Francisco.
[02:49:54] First down from the 24.
[02:49:57] Black.
[02:49:58] KALON BLACK.
[02:50:01] KALON BLACK. TOUCHDOWN 49ers
[02:50:06] from 24.
[02:50:09] [cheering]
[02:50:13] Two can't tackle. Watch the job here on
[02:50:16] the edge. Luke Farrell and George KD do
[02:50:20] a great job there on the perimeter.
[02:50:21] That's Miles Garrett. Miles Garrett
[02:50:22] there is the front side defensive end.
[02:50:24] The combination between KD Ferrell and
[02:50:27] Kyle Yuseek.
[02:50:29] That trio of blockers keep more of a
[02:50:32] fourman rush.
[02:50:33] >> Third sack of the day. Second and 19.
[02:50:35] Just like that. [cheering]
[02:50:38] Stafford Atwell gain of 21 and a first
[02:50:41] down is 22 Atwell as his first
[02:50:43] >> with the 49ers. There is an underlying
[02:50:46] physical presence both offensively and
[02:50:48] defensively that is the foundation of
[02:50:50] this team. Third and five. Stafford
[02:50:52] throws and Hippby loses his footing and
[02:50:55] it's been that kind of day, that kind of
[02:50:57] year for this Rams offense. You bring
[02:50:59] all 32 and I like to call it the Greg
[02:51:01] Olsson man of the year with
[02:51:02] >> I'm sure you handled it great though.
[02:51:04] >> I stood and clap no doubt can't haul
[02:51:08] this in. Steuart staying with 11
[02:51:10] personnel like you see here by far the
[02:51:12] most of the last couple weeks.
[02:51:14] [cheering]
[02:51:15] Stanford to throw Parkinson. Kobe
[02:51:19] Parkinson his first catch. Stopped by
[02:51:21] Warner, but he's got a first down.
[02:51:22] >> They've had 18 snaps today after
[02:51:24] virtually abandoning three wide receiver
[02:51:26] formations. [cheering] That is their
[02:51:29] 19th snap of the game. Stafford has
[02:51:31] already been sacked three times.
[02:51:34] Rolling, throwing. Atwells got it for a
[02:51:36] first down. [cheering]
[02:51:41] Stafford retreating AND LOFTED AND HE'S
[02:51:43] GOT A WIDE OPEN ATWELL. And this is
[02:51:46] coming back.
[02:51:48] >> Dane is losing his mind on the sideline.
[02:51:50] >> Interference offense number 89.
[02:51:53] >> See you have a good case. [cheering]
[02:51:58] >> Draw playing for the field goal.
[02:52:01] Two yds for Kron Williams.
[02:52:06] McManis who has been the offense today
[02:52:08] looks for his third make and he's got it
[02:52:12] right down the middle from 49. So, back
[02:52:15] to a two-score game.
[02:52:16] >> That deer thing with two hands because
[02:52:18] the last thing they wanted was Peanut
[02:52:19] coming in and knocking it loose.
[02:52:20] >> Third and two. Outside KD for a first
[02:52:23] down, beating Quinton Lake,
[02:52:25] >> even though they've been there a couple
[02:52:26] times, which is a testament to the way
[02:52:28] that he can get away. Good adjustment by
[02:52:31] KD on another third down conversion.
[02:52:33] Perie to KD. Looks like KD staying in
[02:52:36] the block though. Pie with a straight
[02:52:38] drop throwing sideline. Keenan Allen
[02:52:40] timing route. These guys looking like
[02:52:42] they've been together foran Allen's
[02:52:44] third.
[02:52:46] Here's Black with a head of steam and
[02:52:48] Kalon Black
[02:52:50] catches him for 13 more. And [cheering]
[02:52:53] really a marvelous job all around trying
[02:52:56] to convert another third down. Not going
[02:52:57] to happen this time. That's a sack late
[02:52:59] coming out of the secondary and getting
[02:53:01] Py. First sack of the day for the Rams.
[02:53:04] Sack leads to the attempt from Pinro
[02:53:06] from 42 out of Weightman's hold and he's
[02:53:09] got it. So the lead is back to three
[02:53:12] scores as Panero connects. Only a couple
[02:53:14] seasons away from being benched as the
[02:53:16] number one overall pick and play at a
[02:53:19] high level. Stafford going sideline.
[02:53:20] He's got Parkinson with a stiff arm.
[02:53:23] Gets to midfield. You're not going to
[02:53:24] find a more humble, downto-earth,
[02:53:27] present quarterback. Anyway, [cheering]
[02:53:31] gets picked off by Upton Stout.
[02:53:36] >> Stout has got a sack today. Now has a
[02:53:38] pitch.
[02:53:42] started with McCaffrey,
[02:53:45] bounces to the outside, lowers the
[02:53:48] shoulder and gets close to a first down.
[02:53:51] >> Ultimately, it's a points game and when
[02:53:53] you score 31 puts a lot of pressure on
[02:53:55] your opponent. Incomplete. Still above
[02:53:59] 50% today on third down.
[02:54:02] >> He's looking up at the jumbotron. He's
[02:54:03] mad. That's the problem. They're falling
[02:54:05] under their average. Panero is going to
[02:54:06] miss this one. Not even close to the
[02:54:08] 30.8. Eight.
[02:54:13] >> Blitz is coming. Picked up. Stafford
[02:54:15] beats it to Mumfield. Back to back
[02:54:16] catches. He goes to midfield here.
[02:54:18] Taking their playoff odds to 56%. A loss
[02:54:22] today would drop it to 25. [cheering]
[02:54:25] Stafford throws and finds out well
[02:54:26] having his best game of the season.
[02:54:28] First down inside the 40. The
[02:54:31] perspective you have cuz you know how
[02:54:33] hard it can be when it's good. Man, you
[02:54:37] got to enjoy it because you have no idea
[02:54:38] how long it's going to last. You have no
[02:54:40] idea what he's the only guy to lead two
[02:54:42] franchises in touchdown passes. 443 in
[02:54:46] his career between Detroit and LA.
[02:54:48] Parkinson, another grab, bounces off of
[02:54:51] Green Law, makes it first and goal. I
[02:54:53] don't know why they've gone so slow.
[02:54:56] Stafford stumbles and goes down back of
[02:54:59] the 15. It's Bosa.
[02:55:02] McMahon is looking for his fourth make.
[02:55:05] He's got it.
[02:55:09] >> Guy had quite the week.
[02:55:10] >> Pretty good stretch. Flew to New York.
[02:55:12] Uh-huh. Baby Friday, flight Saturday,
[02:55:15] three touchdown Sunday. Ho home. Uh-huh.
[02:55:18] Debo for a few. Rest of us were grinding
[02:55:21] away
[02:55:23] sideline. Perfect strike from Stafford.
[02:55:26] Monfield again.
[02:55:27] >> That day against Atlanta that we're
[02:55:29] having now with the Rams.
[02:55:32] Higgby
[02:55:35] got a first down.
[02:55:38] >> The one thing they have in their favor
[02:55:40] is like we showed the Bears schedule is
[02:55:42] just a bear.
[02:55:45] I see what you Thanks, man. CJ Daniels
[02:55:47] here for 15. The defensive line has
[02:55:49] dealt with injuries throughout the year
[02:55:51] getting him health. He gives the
[02:55:54] addition of Buckner. Stafford looking in
[02:55:56] zone. PICKED OFF. JIER Brown inbounds a
[02:56:01] fourth consecutive game with an
[02:56:03] interception. with how good San
[02:56:05] Francisco's offense is and the
[02:56:07] willingness to have to score points.
[02:56:09] They have clinched the NFC West already
[02:56:12] 12 and one and the champions of the
[02:56:15] division and now set their sights on
[02:56:17] clinching home field advantage as the
[02:56:19] one seed.
```

## Recaps

- **TB at BAL (TB 33, BAL 32):** Tampa Bay won 33-32 on the final play, when Baker Mayfield threw a 10-yard touchdown to Cade Otton that stood after a replay review. Baltimore had taken a 32-27 lead when Tampa Bay's extra point after Ted Hurst III's fourth-quarter touchdown was blocked and returned for a defensive two-point conversion, but Al-Quadin Muhammad intercepted Jacoby Brissett with 2:04 left. Zyon McCollum also returned a Mark Andrews fumble 67 yards for a Tampa Bay touchdown in the third quarter.
- **NO at CAR (NO 35, CAR 52):** Carolina beat New Orleans 52-35. Bryce Young threw four touchdown passes, two of them to Tommy Tremble (16 and 58 yards), and Chuba Hubbard ran for three touchdowns. Both turnovers were Spencer Rattler interceptions, by Chau Smith-Wade in the first quarter and Michael Jackson in the fourth.
- **KC at CIN (KC 20, CIN 30):** Cincinnati beat Kansas City 30-20. The Chiefs tied it 20-20 on a 38-yard Patrick Mahomes touchdown pass to Cyrus Allen late in the third quarter, and Evan McPherson's 48-yard field goal put the Bengals ahead in the fourth. With 11 seconds left, Dexter Lawrence sacked Mahomes, forced a fumble and recovered it in the end zone for a touchdown. Mahomes threw two interceptions, to Jordan Battle and Bryan Cook.
- **ATL at CLE (ATL 13, CLE 27):** Cleveland beat Atlanta 27-13. Raheim Sanders scored on a 33-yard run in the first quarter and a 3-yard run in the second, and Shedeur Sanders threw a 4-yard touchdown to Harold Fannin in the third. Andy Dalton threw Atlanta's two touchdowns, to Drake London and Bijan Robinson; the extra point after London's score was blocked.
- **TEN at DET (TEN 24, DET 31):** Detroit beat Tennessee 31-24. Jared Goff ran for one touchdown and threw two, and Jameson Williams caught one touchdown and ran for another. Tony Pollard scored twice for Tennessee in the fourth quarter, on a 4-yard run and a 4-yard catch, to close the gap to 31-24. Neither team lost a turnover.
- **CHI at MIA (CHI 29, MIA 23):** Chicago beat Miami 29-23. Caleb Williams threw touchdown passes of 30 yards to Kalif Raymond and 58 yards to Luther Burden III, and Kyle Monangai added a 1-yard touchdown run. Miami's Kyle McCord threw a 17-yard touchdown to Caleb Douglas, and Daniel Carlson kicked four field goals, but the Dolphins trailed 29-20 after Cairo Santos's 40-yard field goal with 3:24 left.
- **DEN at NYJ (DEN 24, NYJ 22):** Denver beat the Jets 24-22. New York led 15-13 after three quarters, with all 15 of its points from five Jason Sanders field goals. Jonah Coleman scored on a 4-yard run with 2:00 left and Bo Nix's two-point pass to Courtland Sutton made it 21-15; Geno Smith then threw a 1-yard touchdown to Adonai Mitchell with 42 seconds left. Bo Nix's 37-yard completion to Troy Franklin set up Wil Lutz's 39-yard field goal with 3 seconds left.
- **IND at PHI (IND 27, PHI 0):** Indianapolis shut out Philadelphia 27-0. Anthony Richardson threw three touchdown passes: 41 yards to Quez Watkins, 5 yards to Anthony Gould and 2 yards to Jonathan Taylor, and Spencer Shrader added field goals of 36 and 23 yards. The game had three turnovers: Deion Burks lost a fumble for Indianapolis, and Philadelphia lost an Elijah Moore fumble (recovered by Sauce Gardner) and a Joe Milton III interception (A.J. Haulcy).
- **HOU at WAS (HOU 19, WAS 22 (OT)):** Washington beat Houston 22-19 in overtime. Houston led 19-13 in the fourth quarter before Sonny Styles intercepted C.J. Stroud and returned it 33 yards, and Jayden Daniels threw a 5-yard touchdown to John Bates with 3:35 left; the extra point was blocked, leaving it 19-19. Drew Stevens kicked the winning 35-yard field goal with 2:36 left in overtime.
- **LAC at LV (LAC 41, LV 18):** The Chargers beat Las Vegas 41-18. Justin Herbert threw touchdown passes to Ladd McConkey, Quentin Johnston (70 yards) and Oronde Gadsden and ran for another score. Las Vegas scored 12 points on four Matt Gay field goals before Aidan O'Connell's 34-yard touchdown to Tre Tucker, and Troy Dye returned the onside kick 38 yards for a Chargers touchdown.
- **NYG at SEA (NYG 10, SEA 38):** Seattle beat the Giants 38-10. Sam Darnold threw five touchdown passes, three of them to Jaxon Smith-Njigba (11, 18 and 89 yards). New York's points came on a J.J. McCarthy touchdown pass to Isaiah Likely and a Dominic Zvada field goal, and the Giants threw two fourth-quarter interceptions, by J.J. McCarthy and Jameis Winston.
- **LA at SF (LA 12, SF 27):** San Francisco beat the Rams 27-12, and ESPN's recap headline says the win clinched the NFC West. Brock Purdy threw touchdown passes to George Kittle and Kyle Juszczyk, and Kaelon Black ran 24 yards for a touchdown. The Rams scored only on four Brandon McManus field goals, and Matthew Stafford threw two fourth-quarter interceptions, to Upton Stout and Ji'Ayir Brown.
- **BUF at GB (BUF 40, GB 37):** Buffalo beat Green Bay 40-37 on Sunday night. Green Bay led 30-13 in the third quarter, and 37-34 after Matthew Golden's second touchdown catch. Josh Allen threw four touchdown passes and scored the winning touchdown on a 1-yard run with 24 seconds left, though the extra point was missed.

## Method and definitions

- Links only; no video files are stored in the repo.
- Explosive plays: completed passes of 20+ yards and rushes of 15+ yards (nflverse yards_gained, excludes plays nullified by penalty).
- Turnovers: interceptions and fumbles lost to the opponent. Fumbles recovered by the fumbling team are listed separately as not lost.
- Team-channel recap links were not collected; NFL.com game center + ESPN written recap are given instead.
- Scoring plays list every touchdown, made field goal, safety, successful 2-pt conversion and defensive 2-pt return. The score after a touchdown includes the try.
- Each game's scoring count was checked against ESPN's scoring plays; all 13 matched.
- Final scores were checked three ways: nflverse play-by-play, nflverse games.csv and ESPN's game summary. All matched.
- Player names are full names from the nflverse weekly roster (gsis id lookup); play descriptions keep the nflverse abbreviated text.

## Sources

- Play-by-play: nflverse play-by-play (nflfastR), 2026 release, stored in this repo under data/historical/pbp_log/2026/wk14/<game_id>.nflverse.parquet; nflverse release pulled into the repo 2026-12-14 06:48 AM ET (sha256 `a378b411b36236bf...`).
- Scores: data/historical/nflverse/games_2026_pulled_20261214T1148Z.csv (nflverse games.csv); ESPN game summary API (site.api.espn.com/apis/site/v2/sports/football/nfl/summary), scoring plays and recap headlines.
- Highlight links: NFL official YouTube channel (youtube.com/@NFL) videos list; verified via YouTube oEmbed (author = NFL) and HTTP 200 on the watch page.
- NFL.com game center pages and the NFL.com highlights video linked on each game page; HTTP 200.
- Links checked 2026-12-14 09:53 AM ET; files built 2026-12-14 09:54 AM ET.
- Transcripts: Firecrawl MCP Alexandria library, youtube-com videos/video_transcript (English), cross-checked identical to the YouTube caption tracks. Video metadata from YouTube, matching Firecrawl youtube-com videos/video_details.
- Clickable links, thumbnails, video details and transcripts added 2026-12-14 10:16 AM ET; thumbnails (img.youtube.com hqdefault) and oEmbed checked HTTP 200 for all 14 videos.

## Repo layout note

The repo has no existing `highlights/` folder. The closest postgame convention is `research/game_reviews/<season>_wk<ww>/`, which holds model grading reviews (for example `2026_wk13/`). This highlights package is kept separate under `highlights/` so it does not mix with the grading reviews.
