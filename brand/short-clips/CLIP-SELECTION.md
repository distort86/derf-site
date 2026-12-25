# Concert short-clip selection

This note is the normative strategy for choosing which concert recording to clip, where to cut, and when automation must stop. Issue #96 picked those answers by hand. Issue #234 renders an approved manifest. This file, `selection-policy.yaml`, and `setlist-offsets.yaml` are the rules `short-clips plan` applies before anything is downloaded or rendered.

A person following only this document can explain why issue #96 used Ionoteka and Jam Fest mixed sources rather than Underground Metal Fest, why Save Your Life starts at 665 s, and how next week’s clip is proposed without re-deriving the rules in chat.

## What plan does

```text
candidates.yaml  →  short-clips plan --policy selection-policy.yaml  →  clip-set.yaml
```

`plan` does not download, preview, or render. Every output row has `approved: false`. Fetch and render stay blocked until a person or a later agent sets `approved: true` on that row. If a human gate fires, the plan `status` is `NEEDS_DECISION`.

Default clip length is 35 s. A request above 59 s is rejected so a Short still has a safety margin under 60 s.

## Layer A — which recording

Candidates come from official community uploads first: VK videos owned by `211531138` (`vkvideo.ru` / `vk.com`) and the YouTube channel `@D_E_R_F`. A repost on another owner stays a fallback even when its view count is higher.

Among eligible sources for one song:

1. Drop hosts that are not in `allowed_hosts`.
2. Drop a source whose title, description, venue, or date matches a `blocked_events` row. Underground Metal Fest on 2026-11-15 is blocked because those files have unmixed live sound. Issue #96 rejected that whole day.
2b. Sources matching `deprioritized_events` stay in the pool but rank **after** mixed captures (Свежесть Фест, Fish Fabrique, 2026-12-19 — board / room mix, second queue until Ionoteka, Strast Fest, or Jam Fest exist for the same song).
3. Prefer an official community upload over a repost.
4. Prefer a description or title that credits a mixed capture. The credit patterns include Viktor Levchenko / Виктор Левченко and an Ionoteka multitrack. Issue #96 moved Schmerz, Save Your Life, and You off the unmixed festival takes onto mixed Ionoteka and Jam Fest sources.
5. Prefer a song-scoped upload, whose title contains the song name, over a full-concert file, unless the only remaining source is the full show and `setlist-offsets.yaml` names the song.
6. Rank the rest by public view count, using VK views when the candidate list carries them.

One primary source is kept per song per clip set. Other eligible recordings are listed as `fallbacks`.

Ranking order is official upload, then mix label, then song-scoped file, then view count. A mixed official song upload therefore outranks a louder repost. The numeric `score` on each row follows that same order, so a later reviewer can compare the draft without re-reading the candidate list.

## Layer B — where to cut

Strategies run in the policy order. The first match wins unless the candidate already carries `start_sec`.

| Strategy | When it applies |
| --- | --- |
| `hook_window_manual` | A person or an earlier accepted set already named `start_sec`. Issue #96 accepted Schmerz at 66 s on `456239141` and You at 48 s on `456239144`. |
| `setlist_offset` | The source is a full-show file and `setlist-offsets.yaml` maps the song. Save Your Life on the Jam Fest full show `456239142` starts at 665 s. |
| `hook_window_search` | A WAV path is supplied. The planner samples windows across the allowed span and keeps the highest audio RMS. |
| `avoid_fade` | After a start is chosen, the first and last 5 s of the source stay unused. |

`repeat_chorus` is reserved for a later revision. Version 1 does not guess song structure.

If the only source is a full-show file and the song has no setlist offset, plan stops. A full-show row without a gallery `song` field does **not** enter the candidate pool for arbitrary rotation titles; it only matches songs listed under that `source_url` in `setlist-offsets.yaml`. `propose-daily` and `preview-daily` must not call energy hook search on such a full show to fill `start_sec` and still keep the rotation song name—that would mislabel the audible track.

If energy search finds a flat level, the audio is treated as speech or tuning, not a song, and plan stops.

## Layer C — crop

Version 1 does not run a face model. Frame size selects a preset:

* 1920×1080 uses `crop_preset_ionoteka_widescreen` (`608:1080:656:0`), the issue #96 widescreen crop.
* 1280×720 uses `crop_preset_stage_720p` (`405:720:crop_x:0`). `crop_x` stays manual after a preview.

A later render must refuse a preview whose centre crop is letterbox-only or more than 40% black pixels. Plan records that gate; it does not inspect frames.

## Layer D — one weekly set

For a weekly batch:

* `repeat_song_days` in `selection-policy.yaml` should equal **`eligible_song_count`** from `sync-catalog` (distinct song titles with at least one non-blocked source). Skip a normalized title if ledger shows it within that many calendar days of `as_of`. `0` disables the title cooldown.
* Keep at most one clip per concert date unless the request asks for a medley.
* When two songs would otherwise share a date, keep the earlier song in the request and skip the later one.

## Human gates

Plan sets `NEEDS_DECISION` and does not treat the draft as approved when:

* The top two eligible sources have view counts within 5% and carry different mix labels.
* A blocked event matches, and that source’s views are in the top quartile of the song’s candidates. The block may be wrong; a person decides.
* A song exists only inside a full-show file and has no setlist offset.
* Energy search returns flat energy.
* No eligible source remains.

## Issue #96, read back through these rules

The accepted set on 21 December 2026 was:

1. Schmerz — Ionoteka, 1 October 2025 — `video-211531138_456239141`, start 66 s.
2. Вампир — Ionoteka, 1 October 2025 — `video-211531138_456239128`.
3. Save Your Life — Jam Fest full show, 26 October 2025 — `video-211531138_456239142`, start 665 s.
4. You — Jam Fest, 26 October 2025 — `video-211531138_456239144`, start 48 s.

Underground Metal Fest on 15 November 2026 was dropped because the live sound was unmixed. That is Layer A: blocked event, then mixed credit, then song-scoped official uploads. Save Your Life starts at 665 s because that song sits inside the full Jam Fest file and the curated offset table records the accepted cut. Next week’s proposal is the same `plan` command on a new candidate list, not a fresh argument about taste.

## Files

* `selection-policy.yaml` — blocked events, credit patterns, duration, strategy order, crop presets.
* `setlist-offsets.yaml` — full-show offsets and the accepted issue #96 song-upload starts.
* `short-clips plan` — writes the draft manifest, scores, fallback sources, and preview path names.
* `fixtures/hook-energy.wav` and `fixtures/flat-energy.wav` — energy-search checks.

Operator media stays off-repo. This directory holds the recipe only.
