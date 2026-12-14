**Table 1. Descriptive statistics by document type**

| Document | Variable | N | Mean | SD | P25 | Median | P75 |
|---|---|---|---|---|---|---|---|
| 10-K | Peer similarity | 146 | 28.97 | 4.83 | 26.17 | 28.23 | 30.58 |
| 10-K | Own-past similarity | 127 | 84.27 | 10.53 | 80.02 | 87.33 | 91.20 |
| 10-K | Boilerplate | 139 | 9.56 | 4.50 | 6.11 | 8.50 | 12.09 |
| 10-K | Specificity | 147 | 13.05 | 3.07 | 10.72 | 12.55 | 14.92 |
| 10-K | AI share (pp) | 147 | 2.25 | 3.45 | 0.00 | 0.65 | 3.00 |
| 10-K | Narrative words | 147 | 7,369 | 3,112 | 4,832 | 7,474 | 9,420 |
| 10-Q | Peer similarity | 473 | 25.57 | 2.81 | 23.53 | 25.35 | 27.34 |
| 10-Q | Own-past similarity | 413 | 81.20 | 10.07 | 74.09 | 83.76 | 88.89 |
| 10-Q | Boilerplate | 473 | 9.60 | 6.38 | 4.26 | 8.29 | 13.14 |
| 10-Q | Specificity | 473 | 18.51 | 4.27 | 15.63 | 18.50 | 21.23 |
| 10-Q | AI share (pp) | 473 | 1.13 | 1.75 | 0.00 | 0.00 | 1.77 |
| 10-Q | Narrative words | 473 | 5,755 | 2,158 | 4,155 | 5,608 | 7,234 |
| ER | Peer similarity | 620 | 18.93 | 3.00 | 16.70 | 19.52 | 21.24 |
| ER | Own-past similarity | 540 | 77.11 | 12.92 | 70.69 | 80.12 | 86.57 |
| ER | Boilerplate | 620 | 8.39 | 7.03 | 3.09 | 6.45 | 10.63 |
| ER | Specificity | 620 | 16.56 | 4.34 | 13.66 | 15.86 | 19.22 |
| ER | AI share (pp) | 620 | 2.03 | 3.10 | 0.00 | 0.17 | 3.12 |
| ER | Narrative words | 620 | 2,881 | 1,460 | 1,765 | 2,714 | 3,848 |

*Measures in percent of narrative text; AI share = Liang et al. (2024) estimate, adjective vocabulary.*


**Table 2. Disclosure measures before and after ChatGPT**

|  | Peer similarity (1) | Peer similarity (2) | Own-past similarity (1) | Own-past similarity (2) | Boilerplate (1) | Boilerplate (2) | Specificity (1) | Specificity (2) |
|---|---|---|---|---|---|---|---|---|
| Post ChatGPT | 0.339 | 0.087 | 4.047*** | 1.161* | 1.319** | 0.359 | 0.232 | 0.467 |
|  | (0.206) | (0.150) | (0.725) | (0.675) | (0.561) | (0.451) | (0.449) | (0.443) |
|  | [0.145] | [0.558] | [0.000] | [0.085] | [0.016] | [0.463] | [0.627] | [0.318] |
| Firm FE | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Document-type FE | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Time FE (six-month bins) | No | No | No | No | No | No | No | No |
| Linear time trend | No | Yes | No | Yes | No | Yes | No | Yes |
| High-exposure linear trend | No | No | No | No | No | No | No | No |
| Mean of dependent variable | 22.65 | 22.65 | 79.51 | 79.51 | 8.99 | 8.99 | 16.89 | 16.89 |
| R-squared | 0.811 | 0.812 | 0.607 | 0.613 | 0.654 | 0.656 | 0.452 | 0.452 |
| Observations | 1,239 | 1,239 | 1,080 | 1,080 | 1,232 | 1,232 | 1,240 | 1,240 |
| Firms | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 |

*Standard errors clustered by firm in parentheses; wild cluster bootstrap p-values (999 draws, Rademacher) in brackets; * p<0.10, ** p<0.05, *** p<0.01 (wild bootstrap). Measures in percent. Post = filed on or after 30 Nov 2022.*


**Table 3. Difference-in-differences: high vs low AI exposure (Babina et al. 2024)**

|  | Peer similarity (1) | Peer similarity (2) | Own-past similarity (1) | Own-past similarity (2) | Boilerplate (1) | Boilerplate (2) | Specificity (1) | Specificity (2) |
|---|---|---|---|---|---|---|---|---|
| Post x High AI exposure | 0.631 | -0.012 | -2.411* | 0.288 | 0.364 | -0.209 | 0.033 | 0.643 |
|  | (0.430) | (0.220) | (1.446) | (1.414) | (1.197) | (1.022) | (0.832) | (0.941) |
|  | [0.171] | [0.949] | [0.099] | [0.815] | [0.790] | [0.865] | [0.972] | [0.547] |
| Firm FE | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Document-type FE | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Time FE (six-month bins) | Yes | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| Linear time trend | No | No | No | No | No | No | No | No |
| High-exposure linear trend | No | Yes | No | Yes | No | Yes | No | Yes |
| Mean of dependent variable | 22.51 | 22.51 | 80.34 | 80.34 | 8.44 | 8.44 | 16.65 | 16.65 |
| R-squared | 0.821 | 0.822 | 0.643 | 0.644 | 0.579 | 0.579 | 0.459 | 0.459 |
| Observations | 1,053 | 1,053 | 918 | 918 | 1,047 | 1,047 | 1,054 | 1,054 |
| Firms | 17 | 17 | 17 | 17 | 17 | 17 | 17 | 17 |

*Standard errors clustered by firm in parentheses; wild cluster bootstrap p-values (999 draws, Rademacher) in brackets; * p<0.10, ** p<0.05, *** p<0.01 (wild bootstrap). Measures in percent. Post = filed on or after 30 Nov 2022. High AI exposure = above-median pre-ChatGPT share of AI-skilled employees (17 firms, 8 high).*


**Table 4. AI share and disclosure measures within firms**

|  | Peer similarity | Own-past similarity | Boilerplate | Specificity |
|---|---|---|---|---|
| AI share (pp) | -0.218* | -0.425 | -0.021 | -0.107 |
|  | (0.112) | (0.391) | (0.122) | (0.135) |
|  | [0.052] | [0.387] | [0.872] | [0.481] |
| Firm FE | Yes | Yes | Yes | Yes |
| Document-type FE | Yes | Yes | Yes | Yes |
| Time FE (six-month bins) | Yes | Yes | Yes | Yes |
| Linear time trend | No | No | No | No |
| High-exposure linear trend | No | No | No | No |
| Mean of dependent variable | 22.81 | 80.91 | 9.30 | 16.98 |
| R-squared | 0.833 | 0.644 | 0.722 | 0.527 |
| Observations | 764 | 724 | 761 | 764 |
| Firms | 20 | 20 | 20 | 20 |

*Standard errors clustered by firm in parentheses; wild cluster bootstrap p-values (999 draws, Rademacher) in brackets; * p<0.10, ** p<0.05, *** p<0.01 (wild bootstrap). Measures in percent. Post = filed on or after 30 Nov 2022. Out-of-sample documents only (documents used to build the reference corpora excluded).*
