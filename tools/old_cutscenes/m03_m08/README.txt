Relative dialogue conversion
============================

build.py --scene m06_mount now chooses relative timing by default. Use
--clock relative or --clock absolute to explicitly choose a scheme for a
scene. Only the requested scene's authoring source/spec/report is regenerated;
build.py does not install it or write DATA. Geometry and Blender dumps are
unchanged by timing conversion.

relative_timing.py selects source anchors without using WAV lengths:
- The allocated facial window ends at the earlier of the old lipsync tail,
  the next spoken cue, or the end of the scene. Positive pauses after the old
  facial window remain physical time; overlapping tails never rewind MAIN.
- Independent character motions in the last third of that allocated window
  are emitted AFTER facial(), with a negative time_delay from its end.
- Touching same-channel clips (including transition overlap) and locomotion
  are excluded from that heuristic. This is conservative timing inference,
  not semantic animation analysis. Review unusual motion sequences manually.
- Body, head and hand clips have separate channels. Co-timed camera cuts,
  placements, IK, prop connections and related overlapping pose transitions
  protect their motions from being moved independently. Sidesteps, running
  and strolling are physical motion too.
- Dialogue camera cuts at line starts use the current MAIN clock. Offset cuts
  within a line use a cloned relative clock advanced by append_time. Cameras
  in a post-facial pause use MAIN append_time directly.
- A walking entrance spanning the first spoken lines keeps its original
  timers until the first dialogue-aligned camera cut. The dialogue clock waits
  for the entrance only when the spoken lines finish sooner.
- A final departure/tracking shot retains its original minimum time from the
  last line's start. Its actions stay on one timer across the old facial tail.
  A longer facial still extends the end of the scene.
- Physical sequences crossing a facial window into a positive source pause
  (walking or prop interaction) keep a shared timer and a minimum interval.
  Audio-only lines retain their source interval and wait for longer RU audio,
  without inventing facial clips for them.

M06 mount has two end-anchored motions in line 80: body release at -2.5 seconds
and head base pose at -0.8 seconds. The entrance remains 10.5 seconds; the last
shot retains at least 6 seconds. At current RU lengths the scene is 36.204 s.

Checks, run from D:/work/Freelancer-Decomp:
  python -B tools/old_cutscenes/m03_m08/test_relative_timing.py
  python -B tools/old_cutscenes/m03_m08/build.py --scene m06_mount
  D:/Games/FL_MOD/Assets/Pythonlancer/.venv/Scripts/python.exe -B tools/old_cutscenes/m03_m08/check.py --scene m06_mount --working-ru

--working-ru uses current Pythonlancer props/API/dump and the installed RU
WAVs. Add --installed to validate the installed Python scene. Without
--working-ru, the historical master RU fixture remains available. Reports
include every action's original time, selected anchor and resulting time.
Single-scene checks leave the historical whole-campaign summaries intact.
THN comparison is in memory only. The user generates final THN with single.py;
these tools never launch the game.

M06 review, 26 November 2026
---------------------------
Five current Python scenes were updated: briefing, lab_land, order_deck,
prison_new and offer_accept. torpedo_alert is explicitly excluded. Existing
offer, lab_room, action-only scenes and the accepted mount remain unchanged.
Use --working-scripts when building from current dialogue scripts with the
saved source timing audit. There is no need to fetch the master branch.

The 17 regression tests include exact source-window replay for all five
scenes, shorter/longer dialogue, and the prison walk/stop and smoking sequence.
m06_timing_review.py prepares the narrow update plan and diffs; --apply installs
only its five checked Python files and validates them using installed RU audio.
It verifies protected hashes for torpedo_alert, mission bindings, all blends
and dumps, and the other current M06 Python scenes. No THN/DATA generation.
Review: D:/work/Freelancer-Decomp/out/story_cutscenes/m03_m08/m06_timing_review/README.txt

M07 review, 26 November 2026
---------------------------
Seven current scenes use reviewed relative timing: battleship, check_artifact,
gunners, offer, reward, omega13 and tau_arrival. offer_accept and offer_decision
need no changes. M06 sources, including torpedo_alert, remain protected.

The planner now supports continuous physical blocks spanning several lines.
Their cloned clocks advance through all actions with append_time. Dialogue
waits for the relevant physical cue and for preceding speech; subsequent shots
cannot overtake an unfinished entrance, gunfight or exit. Background tracks
can keep their physical intervals without delaying foreground facial/cameras.
Block boundaries are explicit reviewed authoring decisions in mission7_review.py,
not automatic semantic recognition of animation names. Sparse independent late
motions still follow facial ends with negative delays outside these blocks.

mission7_review.py also records authorized current-script reconciliation:
removed lines and their retired gesture sequences, the freeport 90/100 -> 80/90
mapping, current Cadiz enemy1 speakers and the duplicated Omega13 30/35 FX cue.
Generated Python contains REVIEW comments. No VOICE_LINES or actor definitions
are edited. Cached source dialogue is used only to identify the old cues;
current scripts supply the emitted text, indices and speaker bindings.

Use --working-ru --source-ru for pre-sync validation against current
D:/Games/FL_MOD/Assets/AUDIO_CUTSCENE_RU. This selects a different audio input
explicitly; it never falls back to substitute WAVs or changes the runtime API.
Reports are source_ru_check.json (or installed_source_ru_check.json). Three
current audio names are missing from DATA and need the user's normal audio sync.
Different source/DATA WAV hashes alone do not mean stale audio: DATA is encoded.

The 22 tests include source-window replay, deliberate removal of obsolete
dialogue slots, unchanged action parameters, 75%/150% voice durations, physical
walk/stop/prop/fire intervals, camera order, and parallel background movement.
m07_timing_review.py prepares the diffs and immutable inputs; --apply copies
only its seven validated Python files and rechecks all nine M07 scenes in memory.
The user remains responsible for final audio/DATA synchronization and single.py.
Review: D:/work/Freelancer-Decomp/out/story_cutscenes/m03_m08/m07_timing_review/README.txt

M06 briefing facial metadata trial
---------------------------------
m06_briefing_facial.py imports 63 original facial clips into 28 audio_meta
records using LipSyncManager.save_line_meta, the same save path as single.py
meta. Original motion props are read structurally from the current old THN
and checked against the audited source. Only relative onset is calculated;
parameters and overlaps are not fitted to WAVs. Multiline props are folded to
one line so the existing console LipsParser can reopen/edit/save each record.

The scene patch starts from the CURRENT user-edited Python and removes only
auto_lip=True. It does not regenerate the scene, alter extra_delay, or revert
the user's pause/prop changes. Line 150 has no source facial and stays audio-only.
Preparation exercises the native save/read and console parser on all records;
native rendering in memory proves that all non-facial events and clocks match
the user's snapshot. --apply writes only the two reviewed source files and
preserves all other metadata records. No THN or DATA writes.
Review: D:/work/Freelancer-Decomp/out/story_cutscenes/m03_m08/m06_briefing/facial_meta/README.txt

M07 battleship refresh, 3 December 2026
-------------------------------------
The current script restores line 60. Its obsolete removal rule and four retired
gesture events are removed from mission7_review.py. Regenerating only battleship
with --clock relative --working-scripts now emits all 18 current dialogue lines.
The emitter leaves the facial pause at its native default instead of injecting
extra_delay=0. The checker uses actual facial clock advances separately from WAV
duration, so native defaults and explicit per-call pauses remain independent.
The other scene files and audio metadata are unchanged.
Review: D:/work/Freelancer-Decomp/out/story_cutscenes/m03_m08/m07_battleship/scenario_refresh/README.txt

M07 reward refresh, 3 December 2026
---------------------------------
The current script restores lines 30/40 and the original joke in line 50.
Their obsolete deletion rules are removed. Camera 66 is restored; idle 69
returns from reply 60 to its original interval (-0.8 from line 30's facial).
All six current lines and 97 action/attachment events pass the native RU check.
The 22 timing tests now replay the complete reward source window too.
Only this scene and its six English script strings are updated; battleship,
other scenes and metadata remain unchanged. No final THN/audio generation.
Review: D:/work/Freelancer-Decomp/out/story_cutscenes/m03_m08/m07_reward/scenario_refresh/README.txt
