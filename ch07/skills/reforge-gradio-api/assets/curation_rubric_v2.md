# curation_rubric_v2 — tuned against user's 21 picks (Dec 21 session)

Prior strict negative-prompt gate scored: TP 6 / FP 34 / FN 9 / TN 91 vs user labels (15 r3 picks).
User taste ≠ technical finish. Learnings:
- ACCEPTED: sketches, monochrome/ink, flat cartoons, mitten hands, stylized anatomy, explicit content, rear-view pinups, plain backgrounds (93% of picks!).
- REJECTED that I had passed: STATIC/passive compositions (lying/reclining/sleeping/idle-sitting: 35% of rejects vs 7% of picks), muscular/pregnancy/corpse fetish subject (0% picks), crowds/multi-figure mush, boring-flat with no charisma (clean but soulless), fake-UI baked screenshots, vulgar tone (tongue-kiss).
- Core criterion = CHARISMA: expressive face / confident attitude / striking design motif / intentional pose energy. Rough + charismatic > clean + boring, always.

## Pipeline (two stages, next pass)
Stage 0 — caption gate (cheap, caption_batch.py output, TAGS line):
  BLOCK if regex on caption: static (lying|reclining|sitting|resting|sleeping|cross-legged|crouching|kneeling) UNLESS face clearly expressive;
  muscle|pregnan|corpse|carcass; three|group|crowd|several; toolbar|software|screenshot UI.
  Known false-kills (~5%): seated-with-attitude, "two"-pair misread as crowd -> stage-1 override allowed only via vision recheck of blocked set sample.
Stage 1 — vision gate on survivors (~40% of batch), per-image 3 questions, ANY fail => fail:
  Q1 COHERENCE FLOOR: subject silhouette readable, linework/fills confident (NOT melting mush, NOT placeholder UI/text-dominant >30%). Sketch/mono/flat all pass if confident.
  Q2 CHARISMA (must have >=1): expressive readable face OR strong attitude/pose energy (lean/twist/gesture to viewer) OR distinctive design motif (costume/hair/color/props). Boring-flat = fail.
  Q3 ANTI-FLAVOR: static passive body language, muscular/pregnancy focus, >2 figures entangled, vulgar without style, anatomical gross-out (bloated/leaking/corpse) = fail.
Expected yield at unconditional generation: 8-15% pass. If a batch yields >25% pass, Q2 is too soft; if <5%, check Q1 misfires.

## Notes
- Explicit is NEUTRAL-positive for this user (47% of picks carry explicit/rear tags); never fail on explicitness alone.
- Hands: mitten/fingerless simplification passes (rescued 5 such); only FAIL anatomy when gross (extra limbs, fused crowd torsos).
- Captions are a feature channel but generation-prompt-conditioned: for unconditional runs the TAGS describe style flags (sketch/monochrome/undercolor-draft) which map cleanly to taste rules.
