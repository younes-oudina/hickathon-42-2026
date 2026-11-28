# How Egoras computes everything

Every formula and constant below is taken from the code. The file and function are given for
each, so you can check. The worked example at the end runs one demo post through the whole
pipeline with real numbers.

Contents
1. Tone model: word lexicon learned from `data/`
2. Tone of a post: median of its words, then percentile calibration
3. Heat ("emballement") and positive energy
4. Argumentation score
5. Position gauge and camps
6. Bridging (cross-camp approval)
7. Freshness
8. The Egoras score and the "not boosted" rule
9. Other feeds: classic and chronological
10. Mirror, thermometer, best arguments
11. Demogora: distribution, average, 3-way summary
12. Community notes
13. The pitch metric: `/api/stats/compare`
14. Worked example

---

## 1. Tone model: word lexicon learned from `data/`

`tools/build_lexicon.py`, output `app/scoring/lexicon_fr.tsv` (71,229 words).

**Why it is learned and not just read.** `data/` contains no word list. Each speech has NRC
aggregates such as `nrc_V_median`. `Features_dictionary_EN_FR.xlsx` says these come from
"English text + NRC VAD": the speech was translated to English, then each English word was
looked up in the NRC VAD lexicon (scale 0..1, 0.5 = neutral). So the French word → value
mapping is not in the data. We learn one value per French word that best explains those
per-speech medians.

**Steps**
1. Speeches: `clean_text`, `nrc_V_median`, `nrc_A_median` from `x_train_final.csv` and
   `x_test_final.csv`. Only speeches of at most 2,500 characters are used (1,242,671 speeches).
2. Tokenisation: lower-case the text, then keep runs of letters matching `[a-zà-öø-ÿœæ]+`.
   "C'est" gives `c`, `est`. Drop one-letter tokens and a fixed list of French function words
   (`le`, `de`, `est`, `pas`, `vous`, `monsieur`, `président`, … the full list is in the script).
3. Vocabulary: words appearing in at least **8** speeches.
4. Model: each speech's median is predicted as the weighted average of its words' values.
   - Feature for word w in speech d: `count(w in d) / (number of vocabulary words in d)`.
   - Ridge regression without intercept, `alpha = 1.0`, with two targets (valence median and
     arousal median).
   - The coefficients are the word values, clipped to [0, 1].
5. Two fits, merged:
   - Fit A on speeches of at most 300 characters. Posts are short, so this fit is the most faithful.
   - Fit B on all speeches up to 2,500 characters, for extra vocabulary.
   - A word's value comes from fit A when A has it, otherwise from fit B.
6. Held-out check, on 20,000 short speeches not used for fitting: correlation between the
   median of the learned word values and the dataset's own median.
   - **0.67 for valence** (mean absolute error 0.047).
   - **0.58 for arousal** (mean absolute error 0.050).
   - These figures are stored in `lexicon_fr_quantiles.json` under `held_out_check`.

## 2. Tone of a post

`app/scoring/lexicon.py`, class `CalibratedWordMedianScorer` (the default scorer).

1. Same tokenisation as above. Only words present in the lexicon are kept, and repeated words
   count each time.
2. Raw tone, on the NRC 0..1 scale:
   - `V_raw = median(valence of the kept words)`
   - `A_raw = median(arousal of the kept words)`
3. **Percentile calibration.**
   - Why: word medians are always near neutral (90 % of speeches have `V_raw` between 0.46 and
     0.63), so the ranking thresholds would never fire.
   - Each raw value is replaced by its percentile among 60,000 short speeches of `data/`. The
     table holds 101 quantiles in `lexicon_fr_quantiles.json`, and values between two quantiles
     are interpolated linearly. The result `p` is between 0 and 1.
   - `valence = 2 × p(V_raw) − 1`, on −1..+1
   - `arousal = p(A_raw)`, on 0..1
   - The mapping is monotonic: it changes the scale, not the order of posts.
4. No known word: `valence = 0`, `arousal = 0.5`.

The uncalibrated version (`WordMedianScorer`) returns `valence = 2 × V_raw − 1` and `arousal = A_raw`.
Pick it with `EGORAS_SCORER=app.scoring.lexicon:WordMedianScorer`.

Known limits:
- Negation is ignored, because `pas` is a function word and is not scored.
- Punctuation, capitals and emojis are ignored.
- The learned arousal is weak for insults.

## 3. Heat and positive energy

`app/ranking.py`, with `σ(x) = 1 / (1 + e^(−x))`.

```
heat = σ(10 × (arousal − 0.65)) × σ(10 × (−valence − 0.4))
```
Heat is close to 1 only when **both** conditions hold: arousal is above about 0.65 and valence
is below about −0.4. Calm but negative disagreement keeps a heat near 0.

```
positive energy = max(0, valence) × arousal
```

## 4. Argumentation score

`app/scoring/argumentation.py`, `argumentation_score(text)`.

```
args = clip( 0.25 × markers + min(words, 60) / 120 + (0.1 if the text contains a digit) , 0, 1)
```
- `markers` is the number of distinct markers found in the lower-cased text. The French markers
  are `parce que`, `car `, `donc`, `selon`, `étude`, `source`, `rapport`, `par exemple`,
  `en effet`, `cependant`, `toutefois`, `mais`, `chiffre`, `%`, `d'après`, `je propose` and
  `compromis`. There are English equivalents too.
- `words` is the number of whitespace-separated words.

Exception: the seeded demo posts keep the hand-written `args` values from the original demo. New
posts use the formula.

## 5. Position gauge and camps

`app/gauge.py`. Each person sets a gauge on each egora from −100 (fully contre) to +100 (fully pour).

| Camp | Gauge |
|---|---|
| fortement contre | −100 … −60 |
| plutôt contre | −59 … −21 |
| partagé | −20 … +20 |
| plutôt pour | +21 … +59 |
| fortement pour | +60 … +100 |

- **A person's camp on a post** is the camp of their gauge **in that post's egora**. People with
  no position there are ignored for bridging, but still count as engagement in the classic feed.
- **3-way summary** (posts' `stance`, Demogora): pour if gauge > 20, contre if gauge < −20,
  undecided (`abs`) otherwise.

## 6. Bridging

`app/bridging.py`, `bridging_from_votes`.

**Agreement.** Each reader's "D'accord ?" slider (−100 … +100) is stored as `a` between −1 and +1.
For each camp c:
```
up_c   = Σ max(0,  a)
down_c = Σ max(0, −a)
r_c    = (up_c + 1) / (up_c + down_c + 2)      Laplace smoothing; an unrated camp would sit at 0.5
```

**Raw bridging:**
- If at least 2 camps rated the post: `raw = min over rating camps of r_c`, the least convinced camp.
- If only 1 camp rated it: `raw = 0.3 × r_c`. Applause from a single camp is worth little.

**Shrinkage toward a prior**, so new posts are neither pushed up nor buried:
```
n          = number of raters with a known camp
confidence = n / (n + 5)
bridging   = confidence × raw + (1 − confidence) × 0.3
```
With no rating at all, `bridging = 0.3`.

**"Approving camps"** (shown as "jugé utile par N camps"): the number of camps with `r_c > 0.5` and `up_c > 0`.

## 7. Freshness

```
freshness = e^(−age_in_hours / 12)
```

## 8. The Egoras score and the "not boosted" rule

`app/ranking.py`, `egoras_score`.

```
score = 0.40 × bridging
      + 0.25 × args
      + 0.20 × (1 − heat)
      + 0.05 × positive energy
      + 0.10 × freshness
```
The Egoras feed sorts posts by `score`, highest first. Like counts are never used, and no count
is ever returned by the API.

- **Not boosted:** if `heat > 0.5` **and** `bridging < 0.3`, the post leaves the main list. It
  goes to the collapsed "not boosted" section, stays public, and appears normally in the
  chronological feed. Nothing is ever deleted.
- **Your own fresh posts:** a post you wrote less than 15 minutes ago is shown first to you, and
  only to you.
- Replies are ranked with the same formula among the replies to a post.

## 9. Other feeds

- **Classic** (for comparison only):
  - `classic = engagement / (age_in_hours + 2)^0.8`
  - `engagement = seeded engagement + number of agreement ratings + 2 × number of replies`
  - This is the "anger pays" feed.
- **Chronological:** newest first, with no ranking.

The demo page (`demo_egoras/app.js`) uses the same formulas on the values the server sends in `/data.js`.

## 10. Mirror, thermometer, best arguments

**Mirror** (`ranking.mirror`, shown while typing, never blocks). The first rule that matches wins:
1. Fewer than 8 characters: intro text only.
2. `heat > 0.5`: "very energetic and negative, will be published but not pushed".
3. `args < 0.35`: "add a reason".
4. `positive energy > 0.3`: "energetic and positive".
5. Otherwise: "calm and argued".

**Thermometer** (`/api/egoras/{id}/thermometer`):
- Average heat of all posts in the egora, plus per-hour averages over the last 24 hours.
- Labels: below 0.15 "calme", below 0.35 "animé", otherwise "ça chauffe".
- The demo page uses its own labels on the same average: below 0.15 "serein", below 0.30 "animé".

**Best arguments** (`/api/egoras/{id}/best-arguments`): the highest-scoring boosted post on each
side of the 3-way summary (pour, contre, undecided).

## 11. Demogora

`services.stance_split`. For each amendment:
- **Counts.** Real gauge positions plus the demo's seeded past participants. Seeded contre
  participants are placed half at −80 and half at −40, seeded undecided ones at 0, and seeded
  pour ones half at +40 and half at +80.
- **Histogram.** The share in each of the 5 camps, as rounded percentages.
- **Average.** `round(Σ gauge / n)`, shown as "moyenne +22".
- **3-way summary** for the deputies:
  - contre % = the two contre camps
  - partagés % = partagé
  - pour % = the two pour camps

## 12. Community notes

`bridging.note_status`. A rater's camp is their gauge camp in the post's egora. For each camp:
```
rate_c = (helpful_c + 0.5) / (ratings_c + 1)
```
- **Shown (helpful):** at least 4 ratings, **at least 2 camps** rated, and **every** camp that
  rated has `rate_c ≥ 0.6`.
- **Rejected:** at least 4 ratings, and `(all helpful + 0.5) / (all ratings + 1) ≤ 0.3`.
- **Otherwise:** "needs more ratings", and the note is not shown.
- If several notes are helpful, the one approved by the most camps is shown.

## 13. The pitch metric: `/api/stats/compare?top=N`

The same top-level posts are ranked by the classic feed and by the Egoras feed (main list only).
On the top N of each, the endpoint reports:
- average heat
- share of posts with heat > 0.5
- average args
- number of gauge camps represented
- average bridging

It also reports `heat_reduction = 1 − (Egoras average heat / classic average heat)`.

On the seeded demo with the word-median model: top 10, classic average heat 0.093 vs Egoras
0.023, so **−75 %**. Average argumentation is 0.39 vs 0.87.

---

## 14. Worked example

Post by *Propriétaire_Modeste* in "Loi sur l'encadrement des loyers", posted 3 hours ago,
author gauge −71 (fortement contre):

> Je loue un seul studio, c'est mon complément de retraite. Avec l'encadrement plus les travaux
> de rénovation énergétique obligatoires, je ne rentre plus dans mes frais. Je comprends
> l'objectif, mais les petits bailleurs vont vendre, et l'offre va baisser.

**Tone**

The post has 21 words found in the lexicon: loue, seul, studio, complément, retraite,
encadrement, travaux, rénovation, énergétique, obligatoires, rentre, frais, comprends, objectif,
petits, bailleurs, vont, vendre, offre, va, baisser.
- `V_raw` = median of their 21 valences = **0.4536**, the value of "vendre".
- `A_raw` = median of their arousals = **0.4106**.
- Calibration: 0.4536 sits at the 11.9th percentile, so `valence = 2 × 0.119 − 1 = −0.762`.
  0.4106 sits at the 22nd percentile, so `arousal = 0.22`.
- Heat = σ(10 × (0.22 − 0.65)) × σ(10 × (0.762 − 0.4)) = 0.0134 × 0.974 = **0.013**.
  The post is quite negative but calm, so heat is near 0.
- Positive energy = 0, because valence is negative.

**Argumentation:** 0.75 (hand label of the demo post). The formula would give 0.25 × 1 marker
("mais") + 39/120 = 0.575.

**Bridging** (30 raters with a position):

| Camp | Raters | up | down | r = (up+1)/(up+down+2) |
|---|---|---|---|---|
| fortement contre | 6 | 4.00 | 0.00 | 0.833 |
| plutôt contre | 7 | 4.63 | 0.00 | 0.849 |
| partagé | 5 | 3.04 | 0.34 | 0.751 |
| plutôt pour | 6 | 2.10 | 1.01 | **0.607** (minimum) |
| fortement pour | 6 | 2.81 | 0.70 | 0.691 |

- `raw` = 0.607
- `confidence` = 30 / 35 = 0.857
- `bridging` = 0.857 × 0.607 + 0.143 × 0.3 = **0.563**
- All 5 camps approve, which gives "jugé utile par 5 camps".

**Freshness:** e^(−3/12) = **0.779**

**Score**
```
0.40 × 0.563 + 0.25 × 0.75 + 0.20 × (1 − 0.013) + 0.05 × 0 + 0.10 × 0.779
= 0.225 + 0.1875 + 0.197 + 0 + 0.078 = 0.688
```
- It is not "not boosted", because heat ≤ 0.5.
- Classic score: engagement = 340 seeded + 30 ratings = 370, and 370 / (3 + 2)^0.8 = 102.
