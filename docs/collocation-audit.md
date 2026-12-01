# Collocation audit

A random sample of 300 collocations **as displayed** (the top 6 per pattern that the full build shows) was drawn from the
release dataset and judged by hand. The sample used seed 2026 from a pool of 39,375 displayed collocations. The corpora were
41.0M tokens of FineWiki and 40.5M tokens of FineWeb-Edu.

| Verdict | Count |
|---|---|
| correct: a natural, useful collocation | 292 |
| weak: true usage, but not worth teaching | 7 |
| wrong: misleading for a learner | 1 |

**Precision: 99.7%** when only *wrong* items count as errors, and **97.3%** when *weak* items count as errors too. The one
wrong item led to a rule change: *presently* was added to the excluded sentence adverbs.

Earlier audits during development, each followed by rule changes (see [BUILD.md](BUILD.md#6-collocations-colloc_extractpy-colloc_scorepy-enrich_collocationspy)):

| Sample | Data | Correct | Weak | Wrong |
|---|---|---|---|---|
| 1 | pilot, first rules | 285 | – | 15 |
| 2 | 5M tokens per corpus | 291 | 5 | 4 |
| 3 | 5M tokens, revised rules | 295 | 4 | 1 |
| 4 (this one) | 41M tokens per corpus | 292 | 7 | 1 |

`f` is the count in FineWiki / FineWeb-Edu; `ld` is the pooled logDice.

| # | Pattern | Collocate | ld | f | Verdict | Note |
|---|---|---|---|---|---|---|
| 1 | verb + culture | shape | 7.84 | 8 / 16 | correct |  |
| 2 | verb + expression | inhibit | 7.21 | 3 / 6 | correct |  |
| 3 | verb + hope | lose | 7.23 | 16 / 39 | correct |  |
| 4 | adj + acid | folic | 9.31 | 5 / 67 | correct |  |
| 5 | marginally + adj | better | 8.06 | 5 / 4 | correct |  |
| 6 | geographical + noun | distribution | 8.66 | 7 / 22 | correct |  |
| 7 | verb + protection | ensure | 8.70 | 17 / 51 | correct |  |
| 8 | hybrid + noun | vehicle | 9.20 | 5 / 39 | correct |  |
| 9 | verb + collision | survive | 7.25 | 4 / 3 | correct |  |
| 10 | substantially + adj | larger | 7.08 | 7 / 10 | correct |  |
| 11 | adverb + opposite | completely | 7.40 | 5 / 7 | correct |  |
| 12 | adj + total | cumulative | 8.85 | 4 / 3 | correct |  |
| 13 | verb + electrically | connect | 8.71 | 4 / 10 | correct |  |
| 14 | verb + firmly | hold | 8.70 | 7 / 26 | correct |  |
| 15 | verb + occurrence | prevent | 6.21 | 6 / 16 | correct |  |
| 16 | organized + noun | religion | 8.21 | 5 / 7 | correct |  |
| 17 | adj + commentary | social | 6.41 | 33 / 16 | correct |  |
| 18 | promote + noun | education | 7.96 | 48 / 36 | correct |  |
| 19 | train + verb | derail | 8.97 | 14 / 6 | correct |  |
| 20 | move + noun | capital | 8.73 | 50 / 24 | correct |  |
| 21 | seminal + noun | text | 6.19 | 3 / 3 | correct |  |
| 22 | navigational + noun | instrument | 6.37 | 3 / 3 | correct |  |
| 23 | adj + reader | avid | 10.10 | 16 / 22 | correct |  |
| 24 | verb + ancestor | share | 6.90 | 8 / 22 | correct |  |
| 25 | backward + noun | compatibility | 11.17 | 8 / 7 | correct |  |
| 26 | conventional + noun | wisdom | 10.33 | 10 / 73 | correct |  |
| 27 | verb + owner | compensate | 9.25 | 7 / 8 | correct |  |
| 28 | verb + aircraft | equip | 7.86 | 13 / 4 | correct |  |
| 29 | verb + pattern | identify | 7.78 | 10 / 65 | correct |  |
| 30 | international + noun | law | 9.77 | 156 / 229 | correct |  |
| 31 | finger + verb | point | 8.26 | 4 / 6 | weak | subject + verb reading is rare; *point a finger* is the real collocation |
| 32 | verb + center | open | 7.44 | 28 / 15 | correct |  |
| 33 | graduate + noun | college | 8.72 | 9 / 4 | weak | *graduate college* is informal US; standard is *graduate from college* |
| 34 | verb + potentially | lead | 9.09 | 11 / 42 | correct |  |
| 35 | adj + transition | seamless | 9.06 | 6 / 4 | correct |  |
| 36 | adj + awakening | spiritual | 7.06 | 4 / 6 | correct |  |
| 37 | very + noun | beginning | 11.18 | 48 / 124 | correct |  |
| 38 | carry out + noun | attack | 8.97 | 86 / 26 | correct |  |
| 39 | adj + relief | topographic | 10.17 | 21 / 5 | correct |  |
| 40 | dream + verb | come | 6.20 | 14 / 26 | correct |  |
| 41 | adverb + wooded | densely | 10.05 | 6 / 3 | correct |  |
| 42 | adj + thought | suicidal thoughts | 10.15 | 5 / 55 | correct |  |
| 43 | adj + place | wrong | 7.63 | 7 / 41 | correct |  |
| 44 | similarity + prep | between | 8.38 | 93 / 177 | correct |  |
| 45 | verb + revival | undergo | 6.34 | 5 / 3 | correct |  |
| 46 | adj + luck | better | 6.45 | 9 / 9 | correct |  |
| 47 | verb + group | form | 9.30 | 263 / 116 | correct |  |
| 48 | ultimate + noun | destination | 7.81 | 6 / 6 | correct |  |
| 49 | adj + population | human | 8.46 | 28 / 223 | correct |  |
| 50 | verb + fight | fight | 7.53 | 5 / 14 | weak | cognate object (*fight the good fight*); odd as a list item |
| 51 | group + verb | sue | 6.04 | 6 / 10 | correct |  |
| 52 | arrive + adverb | shortly | 8.21 | 6 / 6 | correct |  |
| 53 | adj + phenomenon | strange | 7.33 | 4 / 8 | correct |  |
| 54 | readily + adj | available | 11.96 | 56 / 306 | correct |  |
| 55 | unusual + noun | shape | 7.43 | 8 / 10 | correct |  |
| 56 | adj + engineering | genetic | 9.65 | 25 / 112 | correct |  |
| 57 | imitate + noun | art | 6.50 | 3 / 3 | correct |  |
| 58 | group + noun | units | 6.37 | 5 / 4 | correct |  |
| 59 | adj + fish | juvenile | 8.54 | 4 / 22 | correct |  |
| 60 | peel + prep | off | 6.47 | 3 / 7 | correct |  |
| 61 | adj + embassy | foreign | 6.68 | 10 / 6 | correct |  |
| 62 | earn + noun | degree | 11.50 | 842 / 126 | correct |  |
| 63 | obscure + adverb | partially | 7.56 | 4 / 4 | correct |  |
| 64 | adj + rock | igneous | 10.13 | 34 / 51 | correct |  |
| 65 | transport + prep | to | 6.13 | 274 / 305 | correct |  |
| 66 | persuade + noun | company | 6.07 | 5 / 5 | weak | true but not a collocation worth learning |
| 67 | dental + noun | appointment | 7.89 | 3 / 13 | correct |  |
| 68 | verb + opposition | voice | 9.07 | 12 / 6 | correct |  |
| 69 | verb + athlete | send | 6.82 | 28 / 3 | correct |  |
| 70 | verb + assistance | render | 8.66 | 17 / 6 | correct |  |
| 71 | verb + relationship | develop | 7.98 | 76 / 113 | correct |  |
| 72 | geosynchronous + noun | orbit | 9.50 | 6 / 4 | correct |  |
| 73 | icy + noun | water | 6.04 | 3 / 12 | correct |  |
| 74 | adj + will | strong | 6.17 | 5 / 17 | correct |  |
| 75 | interrupt + noun | production | 6.24 | 3 / 6 | correct |  |
| 76 | verb + argument | refute | 7.75 | 3 / 7 | correct |  |
| 77 | have + adverb | presently | 6.47 | 8 / 13 | wrong | *presently* is a sentence adverb (= currently), not a collocate of *have*; now excluded |
| 78 | advance + adverb | rapidly | 8.65 | 15 / 26 | correct |  |
| 79 | verb + project | initiate | 8.70 | 53 / 34 | correct |  |
| 80 | tropical + noun | depression | 10.61 | 152 / 8 | correct |  |
| 81 | verb + muscle | strengthen muscles | 9.74 | 3 / 78 | correct |  |
| 82 | broad + noun | range | 10.25 | 94 / 220 | correct |  |
| 83 | verb + valiantly | fight | 9.68 | 6 / 6 | correct |  |
| 84 | verb + participation | facilitate | 6.88 | 4 / 7 | correct |  |
| 85 | adj + ceremony | memorial | 8.78 | 9 / 6 | correct |  |
| 86 | verb + verdict | return | 8.92 | 26 / 9 | correct |  |
| 87 | observe + noun | behavior | 7.91 | 8 / 35 | correct |  |
| 88 | phylogenetic + noun | tree | 8.89 | 9 / 35 | correct |  |
| 89 | verb + injunction | issue | 7.78 | 16 / 12 | correct |  |
| 90 | verb + audit | conduct | 7.09 | 7 / 20 | correct |  |
| 91 | verb + controversy | settle | 7.59 | 4 / 5 | correct |  |
| 92 | deceased + noun | father | 8.85 | 9 / 6 | correct |  |
| 93 | adj + offence | minor | 6.24 | 5 / 3 | correct |  |
| 94 | verb + territory | cede | 9.07 | 14 / 12 | correct |  |
| 95 | adj + phrase | famous | 6.05 | 3 / 5 | correct |  |
| 96 | radical + noun | reform | 8.17 | 7 / 13 | correct |  |
| 97 | retain + noun | moisture | 8.56 | 3 / 45 | correct |  |
| 98 | penal + noun | code | 10.17 | 23 / 26 | correct |  |
| 99 | invade + noun | country | 8.09 | 10 / 17 | correct |  |
| 100 | adj + plain | grassy | 8.77 | 4 / 5 | correct |  |
| 101 | reinforce + noun | idea | 7.46 | 8 / 35 | correct |  |
| 102 | adj + budget | tight | 8.90 | 4 / 15 | correct |  |
| 103 | light + verb | go out | 9.26 | 10 / 12 | correct |  |
| 104 | dry + noun | season | 9.89 | 75 / 101 | correct |  |
| 105 | extinguish + noun | flame | 10.55 | 11 / 9 | correct |  |
| 106 | adj + duty | civic | 7.92 | 5 / 10 | correct |  |
| 107 | nuclear + noun | weapon | 11.47 | 156 / 366 | correct |  |
| 108 | side + verb | sides fight | 7.07 | 5 / 5 | correct |  |
| 109 | adj + loop | closed | 8.56 | 3 / 6 | correct |  |
| 110 | adj + energy | solar | 10.55 | 61 / 444 | correct |  |
| 111 | verb + step | climb steps | 7.14 | 4 / 10 | correct |  |
| 112 | allow + noun | access | 9.54 | 129 / 146 | correct |  |
| 113 | verb + ship | damage | 8.02 | 30 / 11 | correct |  |
| 114 | verb + life | save | 10.80 | 267 / 521 | correct |  |
| 115 | inflammatory + noun | condition | 7.36 | 4 / 46 | correct |  |
| 116 | deeply + adj | concerned | 9.52 | 11 / 12 | correct |  |
| 117 | pray + noun | prayer | 8.98 | 3 / 5 | weak | cognate object; *say a prayer* is the usual collocation |
| 118 | verb + hotly | contest | 11.98 | 25 / 14 | correct |  |
| 119 | plan + noun | campaign | 7.52 | 15 / 9 | correct |  |
| 120 | ratify + noun | convention | 8.82 | 5 / 4 | correct |  |
| 121 | object + verb | move | 7.55 | 12 / 30 | correct |  |
| 122 | verb + point | reach | 9.11 | 97 / 202 | correct |  |
| 123 | verb + recognition | deserve | 8.12 | 5 / 9 | correct |  |
| 124 | verb + actively | promote | 9.55 | 21 / 33 | correct |  |
| 125 | adj + distress | financial | 6.31 | 12 / 7 | correct |  |
| 126 | painting + prep | by | 7.86 | 106 / 14 | correct |  |
| 127 | block + noun | road | 8.85 | 37 / 18 | correct |  |
| 128 | electrostatic + noun | charge | 8.53 | 3 / 12 | correct |  |
| 129 | foster + noun | development | 8.37 | 21 / 35 | correct |  |
| 130 | cast + noun | doubt | 10.89 | 45 / 51 | correct |  |
| 131 | adj + array | broad | 8.27 | 6 / 34 | correct |  |
| 132 | adj + artillery | heavy | 8.77 | 61 / 17 | correct |  |
| 133 | isolate + noun | virus | 8.60 | 6 / 16 | correct |  |
| 134 | verb + consequences | consider | 6.04 | 6 / 16 | correct |  |
| 135 | delay + noun | project | 7.26 | 17 / 13 | correct |  |
| 136 | verb + pilot | kill | 7.20 | 24 / 5 | correct |  |
| 137 | forensic + noun | examination | 8.23 | 9 / 5 | correct |  |
| 138 | pointed + noun | end | 6.34 | 7 / 6 | correct |  |
| 139 | verb + exactly | fit | 8.48 | 3 / 9 | correct |  |
| 140 | meet + noun | criterion | 10.29 | 146 / 191 | correct |  |
| 141 | abortive + noun | attempt | 8.59 | 12 / 6 | correct |  |
| 142 | adj + predator | nocturnal | 8.80 | 4 / 5 | correct |  |
| 143 | adverb + viable | commercially | 11.30 | 24 / 28 | correct |  |
| 144 | adj + base | naval | 10.19 | 71 / 33 | correct |  |
| 145 | verb + convention | follow | 7.32 | 31 / 23 | correct |  |
| 146 | adj + year | early years | 8.64 | 112 / 114 | correct |  |
| 147 | dancer + verb | dancers wear | 8.77 | 10 / 4 | correct |  |
| 148 | grasp + adverb | fully | 7.20 | 4 / 16 | correct |  |
| 149 | adj + wealth | vast | 7.31 | 4 / 11 | correct |  |
| 150 | adj + fashion | linear | 8.05 | 6 / 10 | correct |  |
| 151 | replete + prep | with | 7.84 | 33 / 52 | correct |  |
| 152 | verb + law | pass | 10.44 | 130 / 238 | correct |  |
| 153 | adj + peg | wooden | 6.73 | 3 / 4 | correct |  |
| 154 | celestial + noun | object | 8.32 | 5 / 34 | correct |  |
| 155 | verb + outbreak | attribute | 7.22 | 4 / 4 | correct |  |
| 156 | adj + means | principal | 6.47 | 3 / 4 | correct |  |
| 157 | verb + hair | shave | 8.62 | 8 / 4 | correct |  |
| 158 | soldier + verb | march | 7.56 | 3 / 6 | correct |  |
| 159 | share + adverb | equally | 9.77 | 14 / 18 | correct |  |
| 160 | trusted + noun | friend | 6.47 | 5 / 3 | correct |  |
| 161 | verb + ship | attack | 8.35 | 36 / 19 | correct |  |
| 162 | adj + independence | full | 6.83 | 15 / 19 | correct |  |
| 163 | verb + base | build | 6.52 | 25 / 27 | correct |  |
| 164 | verb + beat | miss | 7.40 | 5 / 7 | correct |  |
| 165 | decrease + adverb | slightly | 8.69 | 6 / 16 | correct |  |
| 166 | verb + sperm | store | 7.01 | 4 / 7 | correct |  |
| 167 | design + adverb | specially | 11.64 | 59 / 130 | correct |  |
| 168 | culture + verb | dominate | 7.35 | 3 / 4 | correct |  |
| 169 | run + noun | campaign | 8.75 | 76 / 20 | correct |  |
| 170 | exhibit + noun | behavior | 9.19 | 25 / 57 | correct |  |
| 171 | adj + worker | humanitarian | 8.08 | 6 / 15 | correct |  |
| 172 | verb + centre | connect | 6.05 | 6 / 3 | weak | true but not a collocation worth learning |
| 173 | fungal + noun | pathogen | 9.44 | 8 / 10 | correct |  |
| 174 | adj + professor | full | 9.06 | 157 / 11 | correct |  |
| 175 | verb + equipment | house | 7.14 | 11 / 6 | correct |  |
| 176 | verb + option | choose | 8.59 | 17 / 72 | correct |  |
| 177 | adj + season | dry | 9.89 | 75 / 101 | correct |  |
| 178 | adj + variable | random | 10.82 | 104 / 42 | correct |  |
| 179 | adj + face | human | 6.92 | 16 / 55 | correct |  |
| 180 | murder + adverb | brutally | 12.07 | 24 / 13 | correct |  |
| 181 | adverb + pitched | high | 12.53 | 6 / 5 | correct |  |
| 182 | verb + culture | promote | 7.44 | 30 / 19 | correct |  |
| 183 | adj + noise | white | 7.83 | 27 / 34 | correct |  |
| 184 | theatrical + noun | play | 7.47 | 11 / 3 | correct |  |
| 185 | technological + noun | advancement | 10.86 | 21 / 75 | correct |  |
| 186 | verb + nomination | receive | 9.22 | 446 / 13 | correct |  |
| 187 | verb + biography | write | 8.37 | 122 / 23 | correct |  |
| 188 | adverb + long | slightly longer | 8.84 | 38 / 18 | correct |  |
| 189 | broadcast + noun | show | 9.33 | 74 / 8 | correct |  |
| 190 | adj + subject | compulsory | 6.98 | 6 / 3 | correct |  |
| 191 | read + adverb | widely | 9.19 | 56 / 44 | correct |  |
| 192 | shady + noun | area | 6.24 | 4 / 37 | correct |  |
| 193 | bacterial + noun | strain | 8.38 | 3 / 17 | correct |  |
| 194 | contribute + noun | portion | 7.29 | 10 / 6 | correct |  |
| 195 | news + verb | break | 8.59 | 9 / 11 | correct |  |
| 196 | influence + adverb | heavily | 10.56 | 104 / 63 | correct |  |
| 197 | academic + noun | program | 8.61 | 72 / 23 | correct |  |
| 198 | decrease + adverb | substantially | 8.92 | 5 / 12 | correct |  |
| 199 | linguistic + noun | background | 6.39 | 3 / 3 | correct |  |
| 200 | alien + noun | invasion | 9.32 | 10 / 8 | correct |  |
| 201 | movement + verb | advocate | 6.90 | 3 / 3 | correct |  |
| 202 | delegate + noun | power | 7.05 | 11 / 20 | correct |  |
| 203 | verb + chart | top | 12.11 | 186 / 3 | correct |  |
| 204 | adj + repair | necessary repairs | 7.26 | 4 / 11 | correct |  |
| 205 | verb + imbalance | correct | 9.36 | 4 / 17 | correct |  |
| 206 | adj + justice | racial | 8.61 | 14 / 20 | correct |  |
| 207 | cancer + verb | spread | 10.40 | 4 / 89 | correct |  |
| 208 | author + verb | note | 9.35 | 13 / 87 | correct |  |
| 209 | unhappy + prep | with | 8.14 | 74 / 31 | correct |  |
| 210 | verb + date | push | 7.59 | 16 / 3 | correct |  |
| 211 | verb + footprint | reduce | 8.06 | 3 / 132 | correct |  |
| 212 | verb + session | convene | 7.69 | 4 / 4 | correct |  |
| 213 | heal + adverb | properly | 7.37 | 3 / 13 | correct |  |
| 214 | rotary + noun | engine | 8.97 | 11 / 4 | correct |  |
| 215 | verb + parent | help parents | 7.79 | 10 / 20 | correct |  |
| 216 | transmit + noun | data | 8.73 | 23 / 101 | correct |  |
| 217 | adj + parade | military | 6.82 | 23 / 11 | correct |  |
| 218 | geophysical + noun | survey | 9.02 | 7 / 12 | correct |  |
| 219 | adj + flag | national | 8.56 | 133 / 52 | correct |  |
| 220 | end + adverb | happily | 8.83 | 13 / 3 | correct |  |
| 221 | potentially + adj | damaging | 9.23 | 4 / 23 | correct |  |
| 222 | spiritual + noun | beliefs | 7.71 | 10 / 15 | correct |  |
| 223 | introduce + noun | character | 7.98 | 63 / 21 | correct |  |
| 224 | verb + diversity | increase | 6.51 | 12 / 26 | correct |  |
| 225 | urge + noun | government | 9.36 | 36 / 42 | correct |  |
| 226 | inclement + noun | weather | 10.13 | 36 / 25 | correct |  |
| 227 | adj + classic | instant | 9.61 | 11 / 3 | correct |  |
| 228 | conventional + noun | vehicle | 6.87 | 3 / 10 | correct |  |
| 229 | promote + adverb | simultaneously | 6.45 | 3 / 3 | weak | true but not a collocation worth learning |
| 230 | verb + approach | apply | 7.68 | 11 / 44 | correct |  |
| 231 | secondary + noun | education | 10.09 | 202 / 73 | correct |  |
| 232 | disabled + noun | people | 7.76 | 72 / 52 | correct |  |
| 233 | insane + noun | asylum | 11.65 | 13 / 7 | correct |  |
| 234 | adj + detail | precise | 7.40 | 6 / 13 | correct |  |
| 235 | adj + functioning | proper | 8.45 | 6 / 37 | correct |  |
| 236 | fade + adverb | quickly | 6.64 | 10 / 14 | correct |  |
| 237 | adj + fact | simple | 7.95 | 3 / 57 | correct |  |
| 238 | adj + climate | warm | 10.26 | 31 / 117 | correct |  |
| 239 | search + verb | fail | 6.35 | 6 / 3 | correct |  |
| 240 | adj + pregnancy | unwanted | 10.22 | 5 / 26 | correct |  |
| 241 | interest + verb | lie | 8.15 | 19 / 16 | correct |  |
| 242 | verb + contact | lose | 7.49 | 45 / 24 | correct |  |
| 243 | adj + district | historic | 10.48 | 279 / 41 | correct |  |
| 244 | infection + verb | cause | 8.44 | 5 / 87 | correct |  |
| 245 | adj + access | limited | 9.13 | 36 / 76 | correct |  |
| 246 | adj + daughter | unmarried | 8.85 | 12 / 4 | correct |  |
| 247 | adj + contact | electrical | 7.73 | 9 / 21 | correct |  |
| 248 | adj + release | limited | 8.15 | 49 / 3 | correct |  |
| 249 | verb + ambiguity | resolve | 7.48 | 3 / 5 | correct |  |
| 250 | play + noun | basketball | 8.85 | 314 / 22 | correct |  |
| 251 | novel + verb | explore | 7.85 | 10 / 4 | correct |  |
| 252 | verb + wholly | own | 11.41 | 101 / 11 | correct |  |
| 253 | verb + grave | mark | 6.91 | 13 / 5 | correct |  |
| 254 | fly + noun | fighter | 9.33 | 21 / 6 | correct |  |
| 255 | verb + presentation | give | 6.06 | 35 / 55 | correct |  |
| 256 | easy + noun | access | 10.57 | 80 / 141 | correct |  |
| 257 | adj + insight | deep | 7.66 | 9 / 28 | correct |  |
| 258 | verb + poverty | eliminate | 7.96 | 8 / 20 | correct |  |
| 259 | adj + condition | climatic conditions | 8.46 | 28 / 76 | correct |  |
| 260 | adj + means | primary | 6.48 | 8 / 13 | correct |  |
| 261 | mutilate + noun | body | 6.02 | 7 / 3 | correct |  |
| 262 | adj + pursuit | relentless | 8.69 | 3 / 4 | correct |  |
| 263 | verb + massacre | order | 6.85 | 6 / 4 | correct |  |
| 264 | verb + band | form | 9.38 | 328 / 7 | correct |  |
| 265 | take + noun | place | 12.19 | 6954 / 3638 | correct |  |
| 266 | adj + violence | ethnic | 7.83 | 9 / 13 | correct |  |
| 267 | adj + mob | white | 6.46 | 15 / 7 | correct |  |
| 268 | verb + sin | forgive | 11.74 | 15 / 46 | correct |  |
| 269 | adj + combat | fierce | 8.34 | 4 / 4 | correct |  |
| 270 | adj + challenge | major | 7.90 | 22 / 114 | correct |  |
| 271 | verb + disorder | develop | 6.94 | 3 / 75 | correct |  |
| 272 | supervise + noun | dissertation | 10.45 | 34 / 3 | correct |  |
| 273 | impact + noun | quality | 7.84 | 4 / 31 | correct |  |
| 274 | predatory + noun | fish | 8.67 | 4 / 19 | correct |  |
| 275 | adj + logic | mathematical | 9.05 | 16 / 16 | correct |  |
| 276 | adj + proprietorship | sole | 8.08 | 5 / 6 | correct |  |
| 277 | adj + producer | executive | 11.79 | 364 / 6 | correct |  |
| 278 | severe + noun | injury | 9.06 | 33 / 50 | correct |  |
| 279 | diagnose + noun | patient | 8.75 | 7 / 38 | correct |  |
| 280 | adj + framework | institutional | 8.77 | 5 / 20 | correct |  |
| 281 | verb + track | contain | 7.62 | 122 / 3 | correct |  |
| 282 | numerical + noun | simulation | 10.10 | 8 / 23 | correct |  |
| 283 | annual + noun | conference | 9.30 | 23 / 17 | correct |  |
| 284 | verb + magic | work | 8.70 | 3 / 16 | correct |  |
| 285 | adj + infantry | heavy | 6.41 | 10 / 5 | correct |  |
| 286 | adj + plateau | central | 6.36 | 7 / 9 | correct |  |
| 287 | verb + monarchy | abolish | 9.04 | 8 / 9 | correct |  |
| 288 | inherent + noun | flaw | 8.22 | 3 / 5 | correct |  |
| 289 | kill + noun | people | 10.49 | 443 / 375 | correct |  |
| 290 | adj + house | upper | 8.35 | 59 / 16 | correct |  |
| 291 | adj + union | industrial | 6.05 | 3 / 6 | correct |  |
| 292 | verb + check | pass | 6.06 | 4 / 5 | correct |  |
| 293 | adj + combination | perfect | 6.85 | 3 / 8 | correct |  |
| 294 | verb + recording | release | 8.28 | 133 / 6 | correct |  |
| 295 | adj + operation | joint | 8.39 | 33 / 14 | correct |  |
| 296 | iconic + noun | figure | 6.66 | 8 / 6 | correct |  |
| 297 | adj + essay | literary | 7.76 | 6 / 19 | correct |  |
| 298 | adj + traffic | through | 9.85 | 18 / 3 | correct |  |
| 299 | verb + symptom | cause symptoms | 8.88 | 18 / 272 | correct |  |
| 300 | man + verb | wear | 7.94 | 28 / 28 | correct |  |
