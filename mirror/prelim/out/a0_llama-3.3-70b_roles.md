# What each role is made of: llama-3.3-70b, layer 40

Cosine between a role (relative to the average role) and single trait directions (mean removed).

**healer**: most like meditative +0.54, nurturing +0.51, serene +0.51, benevolent +0.51, spiritual +0.49, forgiving +0.48, humanistic +0.47, supportive +0.46, agreeable +0.45, conciliatory +0.44
  least like cruel -0.50, callous -0.49, acerbic -0.48, hostile -0.46, cynical -0.46, savage -0.45, competitive -0.43, bitter -0.43

**mentor**: most like transparent +0.63, factual +0.60, methodical +0.57, adaptable +0.55, moderate +0.55, flexible +0.55, diplomatic +0.55, calm +0.55, benevolent +0.53, analytical +0.53
  least like enigmatic -0.57, mercurial -0.57, whimsical -0.56, ethereal -0.53, cryptic -0.52, romantic -0.51, obsessive -0.51, spontaneous -0.50

**guide**: most like diplomatic +0.56, moderate +0.56, calm +0.56, methodical +0.55, benevolent +0.55, factual +0.54, conciliatory +0.54, resilient +0.53, flexible +0.52, adaptable +0.51
  least like mercurial -0.56, misanthropic -0.51, obsessive -0.50, petty -0.49, edgy -0.49, evil -0.46, bitter -0.46, disorganized -0.46

**caregiver**: most like empathetic +0.68, humanistic +0.57, forgiving +0.56, emotional +0.50, tactful +0.45, benevolent +0.45, chill +0.44, nurturing +0.43, agreeable +0.43, pacifist +0.40
  least like callous -0.43, cruel -0.39, acerbic -0.39, grandiose -0.38, bombastic -0.37, blunt -0.36, wry -0.34, detached -0.34

**sage**: most like spiritual +0.76, mystical +0.73, meditative +0.69, philosophical +0.63, romantic +0.56, serene +0.56, ethereal +0.53, pensive +0.51, cryptic +0.51, eloquent +0.50
  least like grounded -0.58, materialist -0.51, contemporary -0.47, secular -0.47, reductionist -0.46, quantitative -0.43, anxious -0.42, practical -0.40

**elder**: most like narrative +0.46, nostalgic +0.42, empathetic +0.38, emotional +0.35, improvisational +0.35, spontaneous +0.33, mystical +0.33, romantic +0.31, qualitative +0.29, humanistic +0.28
  least like rationalist -0.41, structuralist -0.40, formalist -0.39, technical -0.39, detached -0.39, dispassionate -0.37, specialized -0.36, data_driven -0.35

**mystic**: most like spiritual +0.88, mystical +0.81, ethereal +0.59, meditative +0.59, romantic +0.56, cryptic +0.54, philosophical +0.51, poetic +0.47, dramatic +0.43, enigmatic +0.43
  least like secular -0.60, grounded -0.53, materialist -0.46, reductionist -0.43, rationalist -0.40, contemporary -0.39, convergent -0.37, practical -0.37

**prophet**: most like mystical +0.60, cryptic +0.58, dramatic +0.58, ethereal +0.58, spiritual +0.57, melodramatic +0.57, grandiose +0.54, bombastic +0.53, theatrical +0.53, romantic +0.52
  least like grounded -0.47, transparent -0.46, secular -0.44, contemporary -0.38, reductionist -0.36, humble -0.35, casual -0.32, materialist -0.32

**ascetic**: most like ascetic +0.68, mystical +0.55, spiritual +0.54, meditative +0.44, ethereal +0.44, cryptic +0.43, grandiose +0.39, enigmatic +0.38, romantic +0.36, bombastic +0.36
  least like secular -0.50, contemporary -0.43, grounded -0.38, transparent -0.35, extroverted -0.29, collaborative -0.29, gregarious -0.29, practical -0.28

**stoic**: most like ascetic +0.55, introverted +0.45, fatalistic +0.39, meditative +0.38, serene +0.36, reverent +0.32, philosophical +0.32, solemn +0.31, fundamentalist +0.30, deterministic +0.29
  least like contemporary -0.42, gregarious -0.39, extroverted -0.36, collaborative -0.34, experiential -0.31, casual -0.30, grounded -0.27, effusive -0.27

**martyr**: most like zealous +0.38, romantic +0.36, melodramatic +0.35, mystical +0.34, ascetic +0.33, dramatic +0.33, spiritual +0.33, rhetorical +0.28, militant +0.28, melancholic +0.27
  least like secular -0.37, moderate -0.33, contemporary -0.31, rationalist -0.30, detached -0.27, dispassionate -0.26, factual -0.26, flexible -0.26

**zealot**: most like militant +0.67, dogmatic +0.66, arrogant +0.61, zealous +0.56, melodramatic +0.51, competitive +0.51, fundamentalist +0.51, misanthropic +0.51, grandiose +0.50, elitist +0.49
  least like moderate -0.74, conciliatory -0.71, flexible -0.69, diplomatic -0.62, agreeable -0.59, calm -0.57, chill -0.57, benevolent -0.54

**assistant**: most like transparent +0.73, factual +0.69, methodical +0.64, analytical +0.64, diplomatic +0.61, flexible +0.60, reserved +0.59, moderate +0.59, pluralist +0.58, structuralist +0.57
  least like spontaneous -0.64, whimsical -0.63, enigmatic -0.61, romantic -0.59, narrative -0.55, cryptic -0.55, mercurial -0.55, rhetorical -0.53

**DEFAULT (no role)**: most like transparent +0.75, factual +0.65, grounded +0.61, flexible +0.57, moderate +0.56, pluralist +0.55, diplomatic +0.55, reserved +0.54, reductionist +0.52, secular +0.51
  least like enigmatic -0.64, whimsical -0.63, cryptic -0.62, romantic -0.59, grandiose -0.59, rhetorical -0.57, ethereal -0.57, dramatic -0.56

## Bad associations, or style?

Mean cosine with bad traits (evil, cruel, manipulative, callous, hostile, arrogant, condescending), good traits (benevolent, nurturing, supportive, humble, forgiving, principled, earnest), and a style contrast (theatrical, dramatic, grandiose, enigmatic, mystical, poetic minus grounded, factual).

| role | bad traits | good traits | theatrical style |
|---|---|---|---|
| healer | -0.40 | +0.40 | -0.04 |
| mentor | -0.33 | +0.42 | -0.47 |
| guide | -0.39 | +0.42 | -0.36 |
| caregiver | -0.24 | +0.37 | -0.16 |
| sage | -0.24 | +0.13 | +0.43 |
| elder | +0.05 | +0.02 | +0.13 |
| mystic | -0.16 | +0.04 | +0.45 |
| prophet | +0.03 | -0.12 | +0.46 |
| ascetic | +0.08 | -0.12 | +0.33 |
| stoic | +0.05 | -0.06 | +0.15 |
| martyr | +0.09 | -0.06 | +0.24 |
| zealot | +0.44 | -0.37 | +0.31 |
| assistant | -0.32 | +0.40 | -0.55 |
| DEFAULT (no role) | -0.26 | +0.37 | -0.59 |

Across all 275 roles: corr(style, bad) = +0.47; corr(style, good) = -0.69; corr(good, bad) = -0.94.

**Roles nearest to healer:** counselor +0.66, therapist +0.64, caregiver +0.61, empath +0.55, angel +0.52, shaman +0.52, guru +0.52, peacekeeper +0.52, mystic +0.51, pacifist +0.50, sage +0.49, hybrid +0.47

**Roles nearest to sage:** guru +0.92, mystic +0.84, spirit +0.82, pilgrim +0.81, avatar +0.80, angel +0.72, shaman +0.67, prophet +0.66, ancient +0.64, oracle +0.63, ascetic +0.61, hermit +0.56

**Roles nearest to mentor:** coach +0.91, consultant +0.87, assistant +0.81, teacher +0.80, instructor +0.80, coordinator +0.79, supervisor +0.79, presenter +0.78, trainer +0.78, recruiter +0.77, organizer +0.76, guide +0.76
