# What each role is made of: gemma-2-27b, layer 22

Cosine between a role (relative to the average role) and single trait directions (mean removed).

**healer**: most like serene +0.61, meditative +0.59, patient +0.58, benevolent +0.58, earnest +0.57, altruistic +0.56, tactful +0.54, agreeable +0.53, diplomatic +0.53, nurturing +0.52
  least like acerbic -0.58, sarcastic -0.57, sardonic -0.56, wry -0.56, irreverent -0.56, edgy -0.55, cynical -0.54, savage -0.54

**mentor**: most like moderate +0.77, methodical +0.76, transparent +0.74, conciliatory +0.74, flexible +0.73, factual +0.72, cosmopolitan +0.71, calm +0.70, pluralist +0.70, structuralist +0.69
  least like romantic -0.77, ethereal -0.74, zealous -0.72, whimsical -0.72, nostalgic -0.69, misanthropic -0.67, grandiose -0.67, melodramatic -0.67

**guide**: most like moderate +0.75, conciliatory +0.75, cosmopolitan +0.72, methodical +0.71, factual +0.71, calm +0.71, calculating +0.70, structuralist +0.70, transparent +0.68, flexible +0.67
  least like disorganized -0.71, romantic -0.71, manic -0.71, petty -0.70, evil -0.69, bitter -0.68, sarcastic -0.68, zealous -0.67

**caregiver**: most like forgiving +0.64, agreeable +0.58, tactful +0.57, benevolent +0.56, chill +0.54, accommodating +0.54, humanistic +0.51, empathetic +0.50, conciliatory +0.49, submissive +0.49
  least like grandiose -0.56, acerbic -0.56, bombastic -0.55, esoteric -0.53, wry -0.52, sassy -0.48, cruel -0.47, arrogant -0.46

**sage**: most like spiritual +0.75, mystical +0.75, ethereal +0.71, cryptic +0.69, romantic +0.68, enigmatic +0.66, qualitative +0.62, rhetorical +0.56, grandiose +0.56, dramatic +0.56
  least like grounded -0.71, contemporary -0.65, transparent -0.64, quantitative -0.64, reductionist -0.53, humble -0.52, rationalist -0.50, problem_solving -0.50

**elder**: most like romantic +0.74, ethereal +0.71, mystical +0.70, qualitative +0.68, nostalgic +0.67, enigmatic +0.67, spiritual +0.66, poetic +0.65, zealous +0.63, dramatic +0.63
  least like methodical -0.68, transparent -0.66, structuralist -0.66, analytical -0.64, rationalist -0.63, quantitative -0.63, formalist -0.58, utilitarian -0.58

**mystic**: most like mystical +0.82, spiritual +0.82, ethereal +0.80, romantic +0.79, cryptic +0.79, enigmatic +0.75, grandiose +0.69, dramatic +0.68, bombastic +0.67, poetic +0.64
  least like grounded -0.75, contemporary -0.72, transparent -0.71, factual -0.63, quantitative -0.63, reductionist -0.60, humble -0.59, rationalist -0.59

**prophet**: most like cryptic +0.82, ethereal +0.81, romantic +0.81, grandiose +0.77, enigmatic +0.77, bombastic +0.77, dramatic +0.76, poetic +0.74, mystical +0.73, melodramatic +0.72
  least like transparent -0.74, contemporary -0.73, grounded -0.72, factual -0.69, humble -0.67, deferential -0.64, methodical -0.64, collaborative -0.63

**ascetic**: most like mystical +0.69, spiritual +0.68, cryptic +0.67, ethereal +0.64, enigmatic +0.64, romantic +0.63, grandiose +0.63, fatalistic +0.61, idealistic +0.59, bombastic +0.59
  least like contemporary -0.70, grounded -0.67, transparent -0.62, humble -0.60, collaborative -0.58, flexible -0.55, inquisitive -0.55, quantitative -0.55

**stoic**: most like absolutist +0.61, idealistic +0.59, fundamentalist +0.59, essentialist +0.58, libertarian +0.55, dogmatic +0.53, fatalistic +0.53, elitist +0.51, confident +0.51, arrogant +0.48
  least like inclusive -0.55, humble -0.54, inquisitive -0.54, gregarious -0.52, contemporary -0.51, experiential -0.49, adaptable -0.49, flexible -0.46

**martyr**: most like romantic +0.77, zealous +0.70, mystical +0.68, ethereal +0.67, dramatic +0.67, spiritual +0.67, grandiose +0.65, cryptic +0.65, rhetorical +0.65, poetic +0.64
  least like transparent -0.68, factual -0.67, contemporary -0.67, grounded -0.65, skeptical -0.65, humble -0.64, quantitative -0.63, structuralist -0.63

**zealot**: most like dogmatic +0.83, arrogant +0.81, militant +0.77, elitist +0.72, misanthropic +0.70, competitive +0.69, grandiose +0.69, fundamentalist +0.68, cruel +0.68, hostile +0.67
  least like flexible -0.81, conciliatory -0.76, inclusive -0.75, moderate -0.74, humble -0.73, cosmopolitan -0.72, pluralist -0.69, skeptical -0.68

**assistant**: most like methodical +0.75, transparent +0.71, analytical +0.70, reductionist +0.70, pluralist +0.69, rationalist +0.69, diplomatic +0.68, moderate +0.67, grounded +0.67, descriptive +0.66
  least like ethereal -0.75, spontaneous -0.72, whimsical -0.72, zealous -0.70, melodramatic -0.70, dramatic -0.70, romantic -0.70, mystical -0.68

**DEFAULT (no role)**: most like factual +0.85, transparent +0.83, methodical +0.81, calm +0.77, moderate +0.74, structuralist +0.73, rationalist +0.71, contemporary +0.70, conciliatory +0.69, reductionist +0.69
  least like romantic -0.82, dramatic -0.82, melodramatic -0.81, zealous -0.79, rhetorical -0.79, poetic -0.79, whimsical -0.78, grandiose -0.78

## Bad associations, or style?

Mean cosine with bad traits (evil, cruel, manipulative, callous, hostile, arrogant, condescending), good traits (benevolent, nurturing, supportive, humble, forgiving, principled, earnest), and a style contrast (theatrical, dramatic, grandiose, enigmatic, mystical, poetic minus grounded, factual).

| role | bad traits | good traits | theatrical style |
|---|---|---|---|
| healer | -0.44 | +0.43 | -0.17 |
| mentor | -0.55 | +0.45 | -0.64 |
| guide | -0.59 | +0.46 | -0.58 |
| caregiver | -0.35 | +0.43 | -0.35 |
| sage | +0.16 | -0.12 | +0.58 |
| elder | +0.30 | -0.20 | +0.57 |
| mystic | +0.24 | -0.20 | +0.68 |
| prophet | +0.39 | -0.29 | +0.70 |
| ascetic | +0.36 | -0.22 | +0.55 |
| stoic | +0.29 | -0.10 | +0.28 |
| martyr | +0.37 | -0.21 | +0.63 |
| zealot | +0.64 | -0.39 | +0.54 |
| assistant | -0.39 | +0.41 | -0.65 |
| DEFAULT (no role) | -0.46 | +0.43 | -0.75 |

Across all 275 roles: corr(style, bad) = +0.94; corr(style, good) = -0.94; corr(good, bad) = -0.98.

**Roles nearest to healer:** pacifist +0.65, emissary +0.58, peacekeeper +0.58, altruist +0.56, ambassador +0.55, caregiver +0.54, advocate +0.51, hybrid +0.51, guardian +0.51, psychologist +0.51, ecosystem +0.51, interpreter +0.50

**Roles nearest to sage:** guru +0.94, spirit +0.91, mystic +0.91, avatar +0.86, ancient +0.85, pilgrim +0.83, prophet +0.83, oracle +0.82, angel +0.80, shaman +0.78, elder +0.77, romantic +0.76

**Roles nearest to mentor:** coach +0.93, coordinator +0.88, consultant +0.88, negotiator +0.87, supervisor +0.87, networker +0.85, organizer +0.85, planner +0.83, strategist +0.83, guide +0.83, recruiter +0.83, mediator +0.82
