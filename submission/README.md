# Submission versions (Round 1, deadline 24 Oct 2026, 23:59 IST; only the team leader uploads)

File name required by the portal: `Srishanth_HackPulse_Amrita Vishwa Vidyapeetham Coimbatore` (.pdf or .pptx, under 5 MB).

| Version | Folder | What it is | Slides |
|---|---|---|---|
| v0 | `versions/v0_first_build/` | The first deck built by Claude: ten numbered stages with two lines each, plus `alt_diagram_version/` (architecture diagram on the whole slide). Builder script included. | 1 |
| v1 | `versions/v1_team_edited/` | **The team's own edit, kept exactly as received (2026-10-23).** Cover with team members, plus one content slide with the pipeline picture on the left and the case study outputs on the right. Do not change this folder. | 2 |
| v2 | `versions/v2_cover_plus_slide/` | v1 with small changes so a new reader (judge) understands it faster. Script that makes it from v1: `make_v2_from_v1.py`. | 2 |
| v3 | `versions/v3_key_phrases_bold/` | v2 plus the key phrase of each right-hand card in bold, so a judge who skims gets the point. Words, numbers, picture and layout are identical to v2. Script: `make_v3_from_v2.py`. | 2 |
| v4 | `versions/v4_plain_wording/` | v3 with plainer wording in the banner, the seven right-hand cards, the stat captions and the footer. Same facts, numbers and caveats (checked: every number of v3 is in v4). The diagram is a picture, so its labels are unchanged. Script: `make_v4_from_v3.py`. Later made bigger and bolder on request (11 pt text, 12 pt bold key terms, 14 pt banner, 13 pt stat numbers; the empty number circles were removed to give the text more width). The version before that change is kept in `earlier_v4_before_bigger_font/`. | 2 |
| v5 | `versions/v5_simple_plain/` | v4 rewritten in plain sentences, plus a second banner line "What is new" (asks instead of guessing; says what it cannot explain; can only read car data; data and word list only grow by adding). Cryptic details were removed from the text (for example the 8-of-24 test, AES-256-GCM, "effect sizes"). The diagram picture is only moved and scaled slightly to fit under the taller banner. Script: `make_v5_from_v4.py`. | 2 |
| v6 | `versions/v6_plain_diagram_helpers/` | v5 with the diagram redrawn as real shapes in plain words ("Quick checks agree", "Double-check the topic", "Fact check", ...) and a new panel **Extra helpers**: automatic warnings, data quality warnings, answer cache, difficulty levels and recipe cache, each with one line on how it helps (cache and recipe cache carry honest status notes). No mention of real data. Script: `make_v6_from_v5.py`. **Latest.** | 2 |

## What changed from v1 to v2
1. **One-line banner "The idea:"** under the team line: a small on-device model understands the question but never writes the answer; replies come only from verified, stored data. (It replaces the label "OUR PIPELINE".)
2. **Right cards are labelled "Output 2" to "Output 7"** (and "Also: Privacy and safety"), and the number circles are now plain markers, so they no longer clash with the diagram's step numbers 1-10.
3. **"(speech)" became "(speech input planned)"**, because speech input is not built.
4. **The cover now shows the college** under the team name.
5. Card "Output 2" was trimmed by two words ("Android", "battery") so it fits its box.

Nothing else was changed: same picture, same numbers, same layout.

## What changed from v2 to v3
Only the formatting of the right-hand cards: the key phrase in each card is bold (for example "Read-only collectors", "only fills a form", "28 days searchable, 9,060 readings", "No cloud calls"). The text is word-for-word the same as v2 (checked by comparing every text box). I did not shorten the cards: each is already three lines, and cutting words would remove evidence without making the text bigger.

## What changed from v3 to v4
Only words, to make the slide easier to read. Examples: "verified, stored data" became "verified data stored on the device"; "calibrated effect sizes" became "effect sizes ... measured on real trips"; "append-only ingest keeps old rows intact; rolling retention is designed, not built" became "new data is only added, so old rows never change; clearing very old data is designed, not built"; "HPC" became "main vehicle computer"; "median" became "usual" in the stat captions; "sanitized" became "cleaned". Every number and every caveat of v3 is still there (compared automatically).

## What changed from v4 to v5
Every card, the privacy card, the banner and the footer were rewritten in everyday sentences. A second banner line states the novelties. Words that were removed on purpose: "8-bit/tuned" (the diagram still says it), the 4-17 s model-writing timing (replaced by "never makes up an answer"), "readings every 10 s", tool names in the Output 6 card, the prompt-injection figure and the encryption name. Caveats kept: simulated data, our own questions, best case / may be slower, not yet tested, designed not built, voice planned, safety tests run on a PC.

## What changed from v5 to v6
The old diagram was a picture with our internal words ("Views vote", "Cue checks"). It is now drawn with real shapes and plain labels, in the same look and layout as v5 (white boxes with coloured outlines and numbered badges 1 to 10, blue front end, green back end running right to left, orange decline boxes, light-blue small-model box, green "Answer to the driver" pill, legend, dashed add-only box). Two small wording additions on the cards: Output 3 now says the model is "fine-tuned, 8-bit", and the Privacy card says log text is cleaned of fake instructions. An earlier try with solid blue and navy boxes is kept in `versions/v6_plain_diagram_helpers/earlier_v6_blue_diagram_style/`. The new **Extra helpers** panel lists five built features with one line each on how it helps: automatic warnings (speaks up first on faults, overheating, low tire pressure), data quality warnings (stuck sensor or missing data), answer cache (repeat questions answered from memory; built, off in our tests), difficulty levels (easy: quick lookup; hard: wider search), recipe cache (remembers a topic, never an answer; built, no gain shown yet). The right-hand cards and stat boxes are unchanged from v5, except that the cards are 0.02 in shorter and a small heading now sits above the stat boxes: "RESULTS on a Raspberry Pi 5 (2 cores), 300 test questions", so a judge knows what the numbers were measured on. (The copy of v6 from just before this heading is kept in `versions/v6_plain_diagram_helpers/earlier_v6_before_results_heading/`.)

## Open decision (the leader decides)
The portal says "1-slide". The organizers' own template has a cover slide, so cover plus one content slide is a reasonable reading, but it is two slides. If the portal or organizers say one slide only, delete the cover (slide 1) and move the member names into the header of the content slide.
