# How Egoras computes everything

Every formula and constant below is taken from the code. The file and function are given for
each, so you can check. The worked example at the end runs one demo post through the whole
pipeline with real numbers.

Contents
1. Tone model: word lexicon learned from `data/`
2. Tone of a post: median of its words, then percentile calibration
3. Argumentation score
4. Position gauge and camps
5. Bridging (cross-camp approval)
6. Freshness
7. **The Egoras feed: tone zone (coefs.png), debate quality, opinion diversity, with sources**
8. Other feeds: classic and chronological
9. Mirror, thermometer, citizens' synthesis, best arguments
10. Demogora: distribution, average, 3-way summary
11. Community notes
12. The pitch metrics: `/api/stats/compare`
13. Worked example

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
     0.63), so almost every post would land on the same spot of the tone zone.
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

## 3. Argumentation score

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

## 4. Position gauge and camps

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

## 5. Bridging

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

## 6. Freshness

```
freshness = e^(−age_in_hours / 12)
```

## 7. The Egoras feed: tone zone, debate quality, opinion diversity

`app/diversity.py`, used by `services.ranked_feed` for `mode=egoras` (the default). The tone
zone is the **only** tone criterion in Egoras: the same `zone_score` also drives the mirror, the
thermometer and the demo's citizens' synthesis (section 9). Like counts are never used, and no
count is ever returned by the API.

**What "scientifically proven" can and cannot mean here.** No feed-ranking formula has been
proven to improve democratic debate. What we can do is (a) build each step on published
results, (b) say which numbers are our own choices, and (c) measure the effect (section 12).
Each step below is labelled **[paper]** when it comes from the literature and **[ours]** when we
chose it. The combination as a whole is a hypothesis that needs an A/B test with real users.

### Step 1. Tone zone, as a pre-criterion

The team's `coefs.png` draws the recommended zone on the valence/arousal plane: an ellipse
around valence 0.72 and arousal 0.50 (scale 0 to 1, 0.5 = neutral valence), with contour lines
fading outward.

- **[paper]** Valence and arousal as the two axes of emotion: Russell (1980), *A circumplex
  model of affect*, J. Personality and Social Psychology 39(6).
- **[paper]** Why high arousal and negative tone must not be amplified: high-arousal content
  spreads more (Berger & Milkman 2012, *What makes online content viral?*, J. Marketing
  Research); each moral-emotional word raises retweets by about 20 % (Brady et al. 2017,
  PNAS); posts about the political out-group get about 67 % more engagement (Rathje, Van Bavel &
  van der Linden 2021, PNAS). An engagement ranking therefore rewards anger. The zone corrects
  for that.
- **[ours]** The ellipse constants are read off `coefs.png`: centre (0.72, 0.50), half-widths
  0.20 (valence) and 0.25 (arousal). Outside the ellipse the score decays as a Gaussian of the
  distance, with width 0.75 fitted to the png's 0.9 / 0.7 / 0.5 / 0.3 contours.
- **[ours]** The server's valence (−1..1) maps to the png's axis by `(v + 1) / 2`. The calibrated
  word-median values (section 2) are used as the png's 0..1 axes. Arousal is already 0..1.

```
d     = √( ((V01 − 0.72) / 0.20)² + ((A − 0.50) / 0.25)² )      V01 = (valence + 1) / 2
zone  = 1                               if d ≤ 1   (inside the ellipse)
      = exp(−(d − 1)² / (2 × 0.75²))     otherwise
```

"Pre-criterion" is applied in two ways:
- **Weight [ours]:** `zone_weight = 0.2 + 0.8 × zone`. An off-zone post keeps at least 20 % of its
  score: it is down-weighted, never zeroed.
- **Gate [ours]:** `zone < 0.3` **and** `bridging < 0.3` puts the post in "not boosted" (still
  public, still in the chronological feed).
  A post that several camps approve is never gated, whatever its tone. This is the
  **bridging override**: firm, negative but useful disagreement is not silenced.

### Step 2. Debate quality

```
quality   = 0.50 × bridging + 0.30 × args + 0.20 × freshness
relevance = zone_weight × quality
```
- **[paper]** Bridging, ranking what different groups agree on rather than what gets the most
  engagement: Ovadya & Thorburn (2023), *Bridging Systems*, arXiv:2301.09976. Applied at scale in
  Community Notes: Wojcik et al. (2022), *Birdwatch*, arXiv:2210.15723. Polis clusters opinions and
  surfaces cross-cluster consensus: Small et al. (2021), *Polis*, Recerca 26(2). Our computation
  is section 5.
- **[paper]** Argument quality as a deliberation criterion: the Discourse Quality Index,
  Steenbergen et al. (2003), Comparative European Politics 1(1), scores justification. Our
  `args` (section 3) is a rough stand-in, not the DQI.
- **[ours]** The weights 0.50 / 0.30 / 0.20 and the 12-hour freshness constant.

### Step 3. Opinion diversity: Maximal Marginal Relevance on the gauge

The feed is built one post at a time. The next post is the one with the best trade-off between
relevance and "not like what is already above":
```
next = argmax over remaining p of   λ × relevance(p) / max_relevance  −  (1 − λ) × max_{s shown} sim(p, s)
sim(g1, g2) = exp(−((g1 − g2) / 40)² / 2)       gauges of the two authors, −100..+100
sim = 0.5 if either post has no author position (e.g. a media explainer)
λ = 0.7
```
- **[paper]** The greedy MMR rule: Carbonell & Goldstein (1998), *The use of MMR,
  diversity-based reranking*, SIGIR.
- **[paper]** Diversifying a list beyond accuracy, measured by intra-list diversity: Ziegler et
  al. (2005), *Improving recommendation lists through topic diversification*, WWW.
- **[paper]** Why diversity of exposure is a democratic goal: Helberger (2019), *On the
  democratic role of news recommenders*, Digital Journalism 7(8); metrics for it: Vrijenhoek et
  al. (2021), *Recommenders with a mission*, CHIIR.
- **[ours]** Similarity from the gauge positions (the camps of section 4) instead of text. The
  Gaussian width of 40 gauge points is about one camp. We first tried a linear similarity
  `1 − |g1 − g2| / 200`. It treated +80 and 0 as 60 % alike, so MMR jumped between the two
  extremes and skipped the undecided (see `tests/test_diversity.py`). λ = 0.7 keeps relevance
  dominant.
- The "Pourquoi je vois ça ?" panel says "Diversité des opinions : premier message « camp » de
  ce fil" on the post that brings a new camp into the list.

### Other rules

- **Your own fresh posts:** a post you wrote less than 15 minutes ago is shown first to you, and
  only to you.
- Replies are ranked the same way among the replies to a post.

### Caveats (read before the pitch)

- **Exposure to the other side can backfire.** Bail et al. (2018), PNAS 115(37): Republicans
  who followed a bot retweeting Democrats became *more* conservative. Nyhan et al. (2023),
  Nature 620: reducing like-minded content on Facebook for 3 months changed exposure but not
  polarisation. Egoras shows the other side's *most bridging and best-argued* posts, not its
  loudest. That is a reasonable answer to Bail et al., but it is not yet tested.
- **The zone penalises negative valence.** A firm, polite "contre" can sit far from the zone.
  The bridging override protects it only once several camps approve it. A new post with no ratings
  has bridging 0.3 (the prior of section 5), so it is not gated, but it is down-weighted.
- **The zone is only as good as the tone model.** With the current word-median scorer, 17 of the
  37 seed posts get `zone < 0.1`, including calm and argued ones such as the worked example
  (valence −0.76 after calibration). The percentile calibration spreads near-neutral word
  medians to the extremes. The ranking still works on the demo because bridging and the floor
  carry those posts, but a better tone model (the team's Task 1 model) would improve the feed.
- **Camps are per egora.** Similarity uses the author's position in this debate only, not a
  learned opinion space (as Community Notes does with matrix factorisation).

## 8. Other feeds

- **Classic** (for comparison only):
  - `classic = engagement / (age_in_hours + 2)^0.8`
  - `engagement = seeded engagement + number of agreement ratings + 2 × number of replies`
  - This is the "anger pays" feed.
- **Chronological:** newest first, with no ranking.

The demo page (`demo_egoras/app.js`) uses the same formulas on the values the server sends in `/data.js`.

## 9. Mirror, thermometer, citizens' synthesis, best arguments

**Mirror** (`ranking.mirror`, shown while typing, never blocks). The first rule that matches wins:
1. Fewer than 8 characters: intro text only.
2. `zone < 0.3`: "tone far from the recommended zone, will be published but not pushed unless
   several camps approve it".
3. `args < 0.35`: "add a reason".
4. `zone = 1`: "tone in the recommended zone, and argued".
5. Otherwise: "tone close to the recommended zone, and argued".

**Thermometer** (`/api/egoras/{id}/thermometer`):
- Average zone score of all posts in the egora, plus per-hour averages over the last 24 hours.
- Labels: 0.7 or more "constructif", 0.4 or more "mitigé", otherwise "tendu". The demo bar is
  filled to `1 − average zone`.

**Citizens' synthesis** (demo, Demogora): the best posts of each side are picked by
`zone_weight × args`, and posts below 0.15 are left out of the extracts (they still count in the split).

**Best arguments** (`/api/egoras/{id}/best-arguments`): the boosted post with the highest
relevance on each side of the 3-way summary (pour, contre, undecided).

## 10. Demogora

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

## 11. Community notes

`bridging.note_status`. A rater's camp is their gauge camp in the post's egora. For each camp:
```
rate_c = (helpful_c + 0.5) / (ratings_c + 1)
```
- **Shown (helpful):** at least 4 ratings, **at least 2 camps** rated, and **every** camp that
  rated has `rate_c ≥ 0.6`.
- **Rejected:** at least 4 ratings, and `(all helpful + 0.5) / (all ratings + 1) ≤ 0.3`.
- **Otherwise:** "needs more ratings", and the note is not shown.
- If several notes are helpful, the one approved by the most camps is shown.

## 12. The pitch metrics: `/api/stats/compare?top=N`

The same top-level posts are ranked by the classic feed and by the Egoras feed (main list only).
On the top N of each, the endpoint reports (`diversity.list_metrics`):
- `share_off_zone`: share of posts with `zone < 0.3`
- `avg_zone`: mean tone-zone score
- `avg_bridging`, `avg_args`
- `camps_represented`: how many of the 5 gauge camps appear
- `camp_entropy`: Shannon entropy of the camp shares divided by ln 5 (1 = evenly spread,
  0 = one camp). A standard exposure-diversity measure (Vrijenhoek et al. 2021)
- `intra_list_diversity`: mean gauge distance between every pair of posts / 200 (Ziegler et al. 2005)
- `pour_contre_balance`: `1 − |pour − contre| / (pour + contre)`, with pour = gauge > 20 and
  contre = gauge < −20 (1 = as many of each)

`per_egora` gives the same metrics on each egora's own top 5 (egoras with 3 posts or more),
averaged.

**Seed data, word-median scorer** (`python -m app.cli compare 10` and `compare 20`):

| | classic top 10 | **Egoras top 10** | classic top 20 | **Egoras top 20** |
|---|---|---|---|---|
| camps represented (of 5) | 3 | **5** | 4 | **5** |
| camp entropy | 0.64 | **0.91** | 0.82 | **0.95** |
| pour/contre balance | 0.60 | **1.00** | 0.89 | **1.00** |
| intra-list diversity | 0.42 | **0.45** | **0.42** | 0.41 |
| average zone | 0.42 | **0.99** | 0.48 | **0.84** |
| share off zone | 0.50 | **0.00** | 0.45 | **0.10** |
| average bridging | 0.31 | **0.50** | 0.41 | **0.49** |
| average argumentation | 0.39 | **0.82** | 0.60 | **0.75** |

Per egora, the feeds hold only 3 to 6 posts, so the "top 5" is almost the whole feed and the
order barely matters there. Egoras shows 2.6 camps on average against 2.7 for classic, because
it moves one-camp off-zone rants to "not boosted". Its pour/contre balance is 0.95 (classic 0.81)
and its argumentation 0.79 (classic 0.65). These are 37 fictional posts: the numbers show the
mechanism works, not that it works on real users.


## 13. Worked example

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

**Classic score** (for comparison): engagement = 340 seeded + 30 ratings = 370, and
370 / (3 + 2)^0.8 = 102.

**Tone zone and score (section 7)**
- Png scale: `V01 = (−0.762 + 1) / 2 = 0.119`, `A = 0.22`.
- `d = √(((0.119 − 0.72) / 0.20)² + ((0.22 − 0.50) / 0.25)²) = √(9.03 + 1.25) = 3.21`, so
  `zone = exp(−2.21² / 1.125) = 0.013`. The calibrated tone puts this calm post far outside the zone
  (see the caveat on the tone model).
- `zone_weight = 0.2 + 0.8 × 0.013 = 0.211`.
- `quality = 0.50 × 0.563 + 0.30 × 0.75 + 0.20 × 0.779 = 0.281 + 0.225 + 0.156 = 0.662`.
- `relevance = 0.211 × 0.662 = 0.140`.
- Not gated: zone < 0.3, but bridging 0.563 ≥ 0.3 (the bridging override).

**MMR in this egora.** Boosted posts: Propriétaire_Modeste (gauge −71, relevance 0.139),
Radio Agora (media, no gauge, 0.126), Brique_Rouge (+32, 0.123). Rage_Urbaine is gated.
1. First pick: the best relevance, Propriétaire_Modeste.
2. Radio Agora: `0.7 × 0.126 / 0.139 − 0.3 × 0.5 = 0.635 − 0.150 = 0.486`.
   Brique_Rouge: `0.7 × 0.123 / 0.139 − 0.3 × exp(−(103 / 40)² / 2) = 0.618 − 0.011 = 0.607`.
   Brique_Rouge comes second: lower relevance, but a different camp ("plutôt pour").
3. Radio Agora comes last.
Sorted by relevance alone, the order would be Propriétaire_Modeste, Radio Agora, Brique_Rouge.

