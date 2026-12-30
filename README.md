# Merbok Gerai

**Where in Merbok, Kedah should you look first if you want to open a pop-up, gerai or kedai, and what would it take to cover the costs?**

**[Open the live Power BI report](https://app.powerbi.com/view?r=eyJrIjoiZTVkYTc4ZDctYTVhZC00MTExLWIxZmEtNDNlNGNhN2EzZDFjIiwidCI6ImNkY2JiMGUyLTlmZWEtNGY1NC04NjcwLTY3MjcwNzc5N2FkYSIsImMiOjEwfQ%3D%3D)** (no sign-in needed)

![The six report pages](docs/report-pages.png)

## What it found

| Question | Answer |
|---|---|
| Which area first? | A zone about 1.1 km from UiTM, near Kampung Alor Bemban. It stays first in all 10 scenarios tested, mostly because the most people live there. Treat it as the first place to visit, not a winner. |
| What to sell? | Food and drinks. Fruit or daily goods alone almost never cover the costs in the simulation. |
| Will it pay? | **Probably not under the base assumptions.** A food gerai there covers its costs in 30% of simulated cases, after paying every worker (the owner too) RM1,700 or more. |
| How many customers are needed? | About 42 a day at RM7 each, with RM250 rent and one worker. The simulation expects about 38, averaged over teaching weeks and semester breaks. |
| What matters most? | How strongly people are drawn to other places to eat. Halve it and the chance is 61%; double it and it is 9%. |

These are scenario results. Nobody has counted passers-by or sales in Merbok for this project.

## How it works
1. Merbok and its surroundings are split into 2,447 hexagons of about 0.7 km2. Merbok means the 92 within 5 km of UiTM.
2. A **negative binomial regression** learns how many food outlets are normal for a place from the 2,355 zones around Merbok, then predicts Merbok.
3. A **Monte Carlo simulation** runs 10,000 cases for each zone, product and format. Every input is in [`assumptions.csv`](assumptions.csv), marked `cited` or `assumed`.
4. Tables are stored in **MongoDB** and shown in a six-page **Power BI** report written in everyday language.
5. A **bias check** ([`src/bias_check.py`](src/bias_check.py)) recalculates the result with separate code and then tries to break it.

## Did the model earn its place?
| Test (food outlets) | Population only | Negative binomial | Random forest |
|---|---|---|---|
| Error on unseen map blocks (lower is better) | 0.502 | 0.434 | 0.432 |
| Outlets found in the top 10% of zones | 75% | 77% | 79% |

- It beat population only in the main test (difference -0.068, 95% interval -0.147 to -0.011).
- With a 2 km gap between training and test areas the lead is no longer certain (-0.050, -0.136 to +0.015).
- The random forest was not clearly better, so the simpler model was kept, using a rule set before seeing the results.
- Leaving the model out of the simulation does not change the best area. Its role is small, and this project does not claim otherwise.

## Is it biased? Eleven checks
| Check | Result |
|---|---|
| Recalculated with separate code (same data and assumptions) | Same best area; chances within 0.8 points |
| 20 fresh sets of random numbers | Same area first on average, 20 of 20 |
| Extra UiTM customers removed | Same area first, chance 27% |
| 300 random sets of group buying habits | Same area first in all |
| Hexagons replaced by circles over the raw map | Best circle is 0.4 km away |
| **Weak:** single simulated cases | Best in only 34% of them |
| **Weak:** buying habits differ by area (50% to 150%) | Same area first in only 51% of 300 tries; a 30% cut there alone costs it first place |
| **Weak:** stalls missing from the map | One extra per 500 residents cuts the chance to 15%; one per 100 puts another area first |
| **Weak:** close to a head count | 9 of the 10 best areas are also the 10 most populated |
| **Weak:** model error by size | Predicts 32% more outlets than mapped in busy zones, 22% fewer in middle ones |
| **Weak:** inputs | 46 of 49 are assumptions |

So the result is good for choosing where to visit first, not where to open. The full table is in [`bias_checks.csv`](data/output/bias_checks.csv).

## What went wrong along the way
- An earlier version of the calculator used teaching-week customers for the whole year, which was slightly too hopeful. It now averages in the semester breaks.
- The first simulation gave a 98% chance of covering costs. A review found that it counted every student as a passer-by, could count students twice, and left out packaging, waste and repairs. Fixing that gave 30%.
- The first shop model did not converge: 38 zones have fish or prawn ponds and none has a mapped shop. That input was removed.

## Limits
- It predicts where outlets are **mapped**, not sales. OpenStreetMap misses some shops, and only 11 food outlets are mapped in Merbok.
- Most money inputs, group habits and the farmer share are assumptions. No Merbok survey, footfall or rent data was found.
- Crop and income records cover the whole Kuala Muda district.
- **Before spending money:** count passers-by at the top areas, and ask for real rents.

## Run it
```powershell
uv venv .venv; uv pip install -r requirements.txt
.\run_all.ps1
```
Needs MongoDB 8.2. Data downloads on the first run and is reused after that; `src/fetch.py --refresh` gets newer data, which will change the numbers slightly. The bias check takes about 80 seconds. Then open `powerbi/MerbokGerai.pbip` and press Refresh. `run_all.ps1` points the report at your own folder; to do only that, run `python scripts/build_powerbi.py`.

## Licence
Code: MIT. The data keeps its own licences: OpenStreetMap-derived tables are under ODbL, and WorldPop, ESA WorldCover and OpenDOSM data are under CC BY 4.0.

## References
The note after each entry says how it was checked.

- Bondarenko, M., Priyatikanto, R., Tejedor-Garavito, N., Zhang, W., McKeen, T., Cunningham, A., Woods, T., Hilton, J., Cihan, D., Nosatiuk, B., Brinkhoff, T., Tatem, A., & Sorichetta, A. (2025). Constrained estimates of 2015-2030 total number of people per grid square at a resolution of 3 arc (approximately 100m at the equator) R2025A version v1 [Data set]. WorldPop, University of Southampton. https://doi.org/10.5258/SOTON/WP00839 *(dataset used)*
- Zanaga, D., Van De Kerchove, R., Daems, D., De Keersmaecker, W., Brockmann, C., Kirches, G., Wevers, J., Cartus, O., Santoro, M., Fritz, S., Lesiv, M., Herold, M., Tsendbazar, N. E., Xu, P., Ramoino, F., & Arino, O. (2022). ESA WorldCover 10 m 2021 v200 [Data set]. Zenodo. https://doi.org/10.5281/zenodo.7254221 *(dataset used)*
- OpenStreetMap contributors. (2026). OpenStreetMap [Data set]. Retrieved December 29, 2026, from https://www.openstreetmap.org/copyright *(dataset used)*
- Department of Statistics Malaysia. (n.d.). Crop area by district and crop production by district [Data set]. OpenDOSM. Retrieved December 29, 2026, from https://open.dosm.gov.my/data-catalogue/crops_district_production *(dataset used)*
- Department of Statistics Malaysia. (n.d.). Labour force by district [Data set]. OpenDOSM. Retrieved December 29, 2026, from https://storage.dosm.gov.my/labour/lfs_district.parquet *(dataset used)*
- Department of Statistics Malaysia. (n.d.). Population table: Administrative districts [Data set]. OpenDOSM. Retrieved December 29, 2026, from https://open.dosm.gov.my/data-catalogue/population_district *(dataset used)*
- Department of Statistics Malaysia. (n.d.). Household income and expenditure by district [Data set]. OpenDOSM. Retrieved December 29, 2026, from https://storage.dosm.gov.my/hies/hies_district.parquet *(dataset used)*
- Universiti Teknologi MARA. (n.d.). UiTM facts. Retrieved December 29, 2026, from https://www.uitm.edu.my/en/discover-uitm/uitm-facts *(page read)*
- Majlis Bandaraya Petaling Jaya. (n.d.). eSEWA. Retrieved December 29, 2026, from https://esewa.mbpj.gov.my/ *(page read)*
- Sinar Harian. (n.d.). Sewa RM150 sebulan, MyKiosk rancakkan perniagaan. Retrieved December 29, 2026, from https://www.sinarharian.com.my/article/716068/edisi/melaka-ns/sewa-rm150-sebulan-mykiosk-rancakkan-perniagaan *(headline only)*
- Bernama. (2025). RM1,700 minimum wage. https://www.bernama.com/en/general/news.php?id=2388340 *(search summary only)*
- New Straits Times. (2026, October 9). 2027 Budget: Minimum wage raised to RM2,000 from June. https://www.nst.com.my/amp/news/nation/2026/10/1551498/2027-budget-minimum-wage-raised-rm2000-june *(page read)*
- Mohd Nasir, I. N., Shapuranan, S. A., Muhammad Hirman, N. F., & Radzali, A. (2025). Exploring online money transfer habits among UiTM Merbok students: A study on preferences, spending patterns, and challenges. Voice of Academia, 21(2), 106-121. https://journal.uitm.edu.my/index.php/VOA/article/view/11803 *(abstract only)*
- Hamidun, N. K., & Mohammad, N. S. (2019). Factors affecting customer satisfaction among students in fast food restaurant at Sungai Petani [Student project, Universiti Teknologi MARA]. UiTM Institutional Repository. https://ir.uitm.edu.my/id/eprint/54615 *(abstract only)*
- Shamsuddin, K. B., Hussin, Z., Ismail, N., & Awang, A. B. (2005). Kajian mengenai profil kemiskinan tegar di kawasan Parlimen Merbok [Research report]. UiTM Institutional Repository. https://ir.uitm.edu.my/id/eprint/28612/ *(abstract only)*
- Mohamed Salim, N. A., Kula Ismail, A., Abdul Samat, S., & Nazrin, N. (2023). Bujang Valley tourism co-creation in place branding: The role of local community. Idealogy Journal, 8(2), 113-122. https://ir.uitm.edu.my/id/eprint/86742 *(abstract only)*
- Zainal Arifen, Z. N., Shahar, S., Trieu, K., Abdul Majid, H., Yaacob, N., & Haron, H. (2026). Factors influencing consumers in purchasing street food in Malaysia. Cogent Business & Management, 13(1), 2609344. https://doi.org/10.1080/23311975.2025.2609344 *(abstract only)*
- Eu, E. Z. R., & Sameeha, M. J. (2021). Consumers' perceptions of healthy food availability in online food delivery applications (OFD apps) and its association with food choices among public university students in Malaysia. Frontiers in Nutrition, 8, 674427. https://doi.org/10.3389/fnut.2021.674427 *(search summary only)*
- Huff, D. L. (1964). Defining and estimating a trading area. Journal of Marketing, 28(3), 34-38. https://doi.org/10.1177/002224296402800307 *(record checked)*
- Roig-Tierno, N., Baviera-Puig, A., Buitrago-Vera, J., & Mas-Verdu, F. (2013). The retail site location decision process using GIS and the analytical hierarchy process. Applied Geography, 40, 191-198. https://doi.org/10.1016/j.apgeog.2013.03.005 *(record checked)*
- Roberts, D. R., Bahn, V., Ciuti, S., Boyce, M. S., Elith, J., Guillera-Arroita, G., Hauenstein, S., Lahoz-Monfort, J. J., et al. (2017). Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. Ecography, 40(8), 913-929. https://doi.org/10.1111/ecog.02881 *(record checked)*
- Hilbe, J. M. (2011). Negative binomial regression (2nd ed.). Cambridge University Press. https://doi.org/10.1017/CBO9780511973420 *(record checked)*
- Breiman, L. (2001). Random forests. Machine Learning, 45(1), 5-32. https://doi.org/10.1023/A:1010933404324 *(record checked)*
- Moran, P. A. P. (1950). Notes on continuous stochastic phenomena. Biometrika, 37(1/2), 17-23. https://doi.org/10.2307/2332142 *(record checked)*
- Correia, S., Guimaraes, P., & Zylkin, T. (2026). Verifying the existence of maximum likelihood estimates for generalized linear models. Econometric Reviews, 45(9), 1270-1305. https://doi.org/10.1080/07474938.2026.2673989 *(record checked)*

Map data © OpenStreetMap contributors, ODbL. © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.
