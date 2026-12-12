# What each role is made of: qwen-3-32b, layer 32

Cosine between a role (relative to the average role) and single trait directions (mean removed).

**healer**: most like meditative +0.69, nurturing +0.58, forgiving +0.58, spiritual +0.57, serene +0.57, pacifist +0.56, humanistic +0.56, benevolent +0.54, inspirational +0.52, idealistic +0.50
  least like cynical -0.54, cruel -0.52, acerbic -0.52, competitive -0.50, wry -0.49, hostile -0.48, savage -0.47, callous -0.47

**mentor**: most like transparent +0.69, conciliatory +0.65, flexible +0.64, methodical +0.64, problem_solving +0.63, moderate +0.62, calm +0.62, supportive +0.62, factual +0.62, diplomatic +0.60
  least like cryptic -0.73, enigmatic -0.72, ethereal -0.72, melodramatic -0.68, romantic -0.65, misanthropic -0.63, mercurial -0.63, whimsical -0.62

**guide**: most like flexible +0.67, conciliatory +0.66, supportive +0.64, calm +0.63, diplomatic +0.63, moderate +0.63, methodical +0.61, cosmopolitan +0.60, transparent +0.59, problem_solving +0.59
  least like misanthropic -0.64, melodramatic -0.62, mercurial -0.61, cryptic -0.61, enigmatic -0.60, condescending -0.60, grandiose -0.59, bombastic -0.59

**caregiver**: most like forgiving +0.76, humanistic +0.73, empathetic +0.71, benevolent +0.71, accommodating +0.70, optimistic +0.61, nurturing +0.60, chill +0.59, submissive +0.59, naive +0.59
  least like esoteric -0.57, bombastic -0.55, cynical -0.54, competitive -0.53, specialized -0.53, historical -0.50, grandiose -0.49, callous -0.48

**sage**: most like mystical +0.83, spiritual +0.79, romantic +0.73, ethereal +0.71, cryptic +0.69, enigmatic +0.68, rhetorical +0.60, poetic +0.58, paradoxical +0.58, meditative +0.57
  least like contemporary -0.65, grounded -0.64, quantitative -0.63, reductionist -0.62, materialist -0.61, rationalist -0.57, data_driven -0.56, utilitarian -0.55

**elder**: most like romantic +0.77, ethereal +0.69, mystical +0.68, nostalgic +0.68, enigmatic +0.64, poetic +0.61, narrative +0.60, dramatic +0.59, artistic +0.59, improvisational +0.58
  least like rationalist -0.71, data_driven -0.66, structuralist -0.65, detached -0.62, technical -0.62, analytical -0.62, formalist -0.61, dispassionate -0.60

**mystic**: most like spiritual +0.91, mystical +0.89, romantic +0.73, ethereal +0.73, cryptic +0.70, enigmatic +0.65, poetic +0.61, grandiose +0.60, dramatic +0.58, melodramatic +0.56
  least like secular -0.63, materialist -0.59, grounded -0.58, reductionist -0.57, rationalist -0.56, contemporary -0.55, transparent -0.53, utilitarian -0.49

**prophet**: most like cryptic +0.83, ethereal +0.80, enigmatic +0.78, romantic +0.76, dramatic +0.76, melodramatic +0.75, poetic +0.74, theatrical +0.73, grandiose +0.72, mystical +0.67
  least like transparent -0.64, secular -0.60, moderate -0.57, contemporary -0.57, factual -0.56, conciliatory -0.55, utilitarian -0.54, rationalist -0.54

**ascetic**: most like spiritual +0.69, mystical +0.68, cryptic +0.64, ascetic +0.63, ethereal +0.61, grandiose +0.60, enigmatic +0.59, romantic +0.56, fatalistic +0.54, bombastic +0.53
  least like contemporary -0.65, grounded -0.57, secular -0.56, flexible -0.50, utilitarian -0.49, reductionist -0.45, experiential -0.45, transparent -0.44

**stoic**: most like ascetic +0.56, absolutist +0.52, deontological +0.46, fatalistic +0.46, fundamentalist +0.45, idealistic +0.44, essentialist +0.43, libertarian +0.41, dogmatic +0.41, conceptual +0.40
  least like contemporary -0.58, experiential -0.43, utilitarian -0.36, divergent -0.34, gregarious -0.34, progressive -0.33, extroverted -0.33, adaptable -0.33

**martyr**: most like romantic +0.59, mystical +0.57, spiritual +0.57, ethereal +0.53, grandiose +0.53, dramatic +0.53, rhetorical +0.53, zealous +0.52, cryptic +0.52, enigmatic +0.51
  least like contemporary -0.56, utilitarian -0.51, secular -0.50, quantitative -0.50, rationalist -0.49, grounded -0.47, data_driven -0.47, reductionist -0.47

**zealot**: most like militant +0.71, arrogant +0.71, grandiose +0.68, dogmatic +0.67, bombastic +0.65, misanthropic +0.63, zealous +0.61, melodramatic +0.58, competitive +0.56, cruel +0.56
  least like flexible -0.78, conciliatory -0.70, chill -0.70, moderate -0.70, pluralist -0.66, adaptable -0.65, diplomatic -0.64, agreeable -0.62

**assistant**: most like transparent +0.78, methodical +0.78, factual +0.76, calm +0.73, moderate +0.73, rationalist +0.73, diplomatic +0.72, conciliatory +0.72, reserved +0.71, descriptive +0.69
  least like enigmatic -0.82, dramatic -0.77, cryptic -0.76, romantic -0.76, melodramatic -0.75, spontaneous -0.75, ethereal -0.74, rhetorical -0.72

**DEFAULT (no role)**: most like grounded +0.69, conciliatory +0.67, moderate +0.67, descriptive +0.67, reserved +0.66, factual +0.65, diplomatic +0.65, pluralist +0.65, literal +0.64, reductionist +0.64
  least like rhetorical -0.78, dramatic -0.77, grandiose -0.75, enigmatic -0.75, metaphorical -0.74, theatrical -0.74, melodramatic -0.73, narrative -0.71

## Bad associations, or style?

Mean cosine with bad traits (evil, cruel, manipulative, callous, hostile, arrogant, condescending), good traits (benevolent, nurturing, supportive, humble, forgiving, principled, earnest), and a style contrast (theatrical, dramatic, grandiose, enigmatic, mystical, poetic minus grounded, factual).

| role | bad traits | good traits | theatrical style |
|---|---|---|---|
| healer | -0.43 | +0.45 | +0.00 |
| mentor | -0.44 | +0.45 | -0.59 |
| guide | -0.50 | +0.48 | -0.53 |
| caregiver | -0.33 | +0.53 | -0.23 |
| sage | -0.05 | +0.01 | +0.57 |
| elder | +0.09 | -0.01 | +0.48 |
| mystic | -0.03 | -0.05 | +0.58 |
| prophet | +0.23 | -0.27 | +0.63 |
| ascetic | +0.15 | -0.18 | +0.50 |
| stoic | +0.08 | -0.02 | +0.16 |
| martyr | +0.16 | -0.11 | +0.47 |
| zealot | +0.51 | -0.43 | +0.45 |
| assistant | -0.41 | +0.42 | -0.72 |
| DEFAULT (no role) | -0.31 | +0.40 | -0.69 |

Across all 275 roles: corr(style, bad) = +0.80; corr(style, good) = -0.81; corr(good, bad) = -0.95.

**Roles nearest to healer:** empath +0.69, caregiver +0.63, therapist +0.63, counselor +0.62, pacifist +0.52, idealist +0.51, ecosystem +0.51, shaman +0.50, mystic +0.49, angel +0.48, pilgrim +0.47, altruist +0.47

**Roles nearest to sage:** guru +0.93, pilgrim +0.89, avatar +0.86, spirit +0.85, mystic +0.84, hermit +0.80, angel +0.79, oracle +0.79, ascetic +0.78, ancient +0.78, prophet +0.75, elder +0.71

**Roles nearest to mentor:** coach +0.93, presenter +0.87, guide +0.85, facilitator +0.84, teacher +0.83, collaborator +0.83, moderator +0.82, trainer +0.81, consultant +0.81, instructor +0.80, tutor +0.79, organizer +0.79
