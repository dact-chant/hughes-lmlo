# Full-corpus search asset sizing

FlexSearch **0.8.212**; 3,755 search records. Gzip sizes use level 9 and are estimates; the static host must enable HTTP compression.

| Collection | Records | Index JSON | Index gzip | Result metadata JSON | Metadata gzip | Search assets gzip* |
|---|---:|---:|---:|---:|---:|---:|
| `manuscript-reference-index` | 1,424 | 362,468 | 60,031 | 554,249 | 48,137 | 108,168 |
| `manuscript-sources` | 2,013 | 4,312,304 | 762,649 | 1,059,811 | 180,003 | 942,652 |
| `humberts-antiphonal` | 248 | 1,719,188 | 244,057 | 123,446 | 23,808 | 267,865 |
| `rhymed-offices` | 70 | 2,026,191 | 266,914 | 35,278 | 8,716 | 275,630 |
| **Total** | **3,755** | **8,420,151** | **1,333,651** | **1,772,784** | **260,664** | **1,594,315** |

Approved aggregate index-only budget: **8,000,000 bytes target** and **10,000,000 bytes hard cap** (decimal MB). No stricter per-collection cap applies. Current maximum index gzip: **762,649 bytes**; aggregate: **1,333,651 bytes**.
Collection-local numeric search IDs compact the exported postings. Result metadata maps them back to unchanged canonical IDs and record URLs.
For context, separately compressed index plus result metadata totals **1,594,315 bytes** across collections; the largest combined collection request is **942,652 bytes**. These combined figures include result metadata, which is excluded from the approved index-only caps; the manifest and JavaScript runtime are also excluded.

*Search assets gzip is the sum of separately compressed index and result-metadata files; the manifest and JavaScript runtime are not included. Result metadata is fetched alongside an index but was excluded from the approved index-only budget. Browser memory, actual server compression, and request latency are not measured by this build.
