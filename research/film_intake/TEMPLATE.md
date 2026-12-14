# Film notes from another AI (workaround until Ghost6 has its own video keys)

Hand the prompt below to the AI that can watch video (e.g. ChatGPT). Save its JSON answer as
`research/film_intake/<season>_wkNN/<game_id>.<analyst>.json`, for example
`research/film_intake/2026_wk14/2026_14_NO_CAR.chatgpt.json`, and commit it to main.

What happens next, automatically: the final-status workflow sees the new file, checks every play against
the official play-by-play (quarter + clock within 30 s, the named player touched the ball, yards within 3),
quarantines anything that does not match, and grades the four exam answers against the official log.
The game is then marked **film via external analyst** (verified or unverified). It is never marked as
Ghost6 having watched the video itself.

Get the exam questions for a game with:
`python -m engines.film_intake questions --game 2026_14_NO_CAR`
(they are always: each team's most targeted receiver, the longest play from scrimmage, every TD scorer).

---

## Prompt to give the other AI

> Watch this official NFL highlight video: <PASTE THE YOUTUBE OR NFL.COM LINK>.
> Game: <AWAY> at <HOME>, <SEASON> week <N>. Game id: <GAME_ID>.
>
> Only report what you can actually see or hear in the video. If the scorebug, clock, a name or a number is
> not readable, use null. Do not fill gaps from memory, box scores or articles. Never invent a play, a
> player, a clock, a score or yardage.
>
> Return ONLY this JSON (no prose):
> ```json
> {
>   "game_id": "<GAME_ID>",
>   "analyst": {"name": "chatgpt", "model": "<exact model name>", "operator": "Rico", "watched_at": "<UTC time>"},
>   "videos": [{"url": "<link>", "title": "<video title>", "channel": "<channel name>", "duration_s": 0}],
>   "observations": [
>     {
>       "video_url": "<link>",
>       "video_start_s": 0, "video_end_s": 0,
>       "quarter": 1, "game_clock": "MM:SS",
>       "down_distance": "3rd & 4 or null",
>       "offense": "<team code>",
>       "ball_carrier_or_target": "<player name as shown, e.g. T.Tremble>",
>       "formation": "string or null", "motion": null,
>       "coverage_shell": "string or null", "pressure_source": "string or null",
>       "qb_decision": "string or null",
>       "result": "what happened", "yards": 0,
>       "visible": ["what you actually saw"],
>       "inferred": ["what you are guessing"],
>       "visibility_limits": "e.g. broadcast angle, receiver off screen",
>       "confidence": 0.0
>     }
>   ],
>   "answers": {
>     "Who was <AWAY>'s most targeted receiver?": "<name or null>",
>     "Who was <HOME>'s most targeted receiver?": "<name or null>",
>     "Which player made the longest play from scrimmage?": "<name or null>",
>     "Which players scored touchdowns?": ["<name>", "..."]
>   }
> }
> ```
> One observation per play you can see. Put every guess in "inferred", not "visible".
