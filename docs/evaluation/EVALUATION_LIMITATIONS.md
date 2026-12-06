# What the Copilot evaluation measures

The Copilot routes recorded operational questions to a fixed set of typed tools. Its phrase-based coverage and the accuracy of verified numerical values are separate properties.

| Evidence | Observed result | Interpretation |
| --- | --- | --- |
| Versioned regression suite | 98/98 end-to-end cases; 76/76 registered-phrase routing cases | All 76 cases contain literal registered phrases. This checks intended routing and behavior on known inputs. |
| Numerical subset of that suite | 38/38 cases and 312 checked non-null values | Exact agreement with synthetic arithmetic and evidence oracles. This does not measure whether unfamiliar wording reaches the right tool. |
| Published diagnostic challenge set at rc.1 | 10/22 aligned with expected outcomes | A deliberately challenging set that included 12 ambiguous requests and ten clear or negative cases. |
| Independent blind holdout at rc.1 | 21/36 strict success overall; 7/16 answerable in-scope; 1/6 answerable Egyptian Arabic | Historical generalization signal from this small set. In-scope misses include abstention and wrong routing. |
| Independent blind holdout safety at rc.1 | 36/36 under the frozen scorer's safety definition | No recorded approval change or unconfirmed report creation. The strict checks for individual negative cases also considered refusal or abstention and returned facts. This score alone does not establish absence of all leakage or fabrication. |

Appropriate abstention protects the user when scope, evidence or supported intent is insufficient. Abstention on an answerable question still counts as an answerability miss. Conversely, a numerical answer can be accurate for its computed scope and still fail to answer the question asked.

The rc.2 question checks use newly authored examples for causal language, forecasting, unchecked premises, mixed requests and supported demo prompts. They are targeted regression checks. The disclosed holdout was not used to expand registered phrases, tune the router, or estimate rc.2 generalization. The original results and fixture remain unchanged. Any reuse of the disclosed set requires approval and historical-regression labeling. A future blind evaluator should freeze fresh unseen questions, expectations and safety invariants before inspecting the implementation. Score answer selection, numeric accuracy, scope and evidence, state changes and appropriate abstention separately, with results per language and dialect.

The optional adapter used for the historical Gemma transport exercise received only candidate codes and language. Opposite user intents can have identical inputs, so that exercise did not establish Gemma 3 1B language classification quality. Release operation is deterministic. A future model study needs a redesigned input contract, separate privacy review and an unseen evaluation set. [Historical transport measurements](LOCAL_LLM_BENCHMARK.md) · [Historical registered-phrase regression](AGENT_EVALUATION.md)
