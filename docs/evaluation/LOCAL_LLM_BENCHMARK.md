# Sprint 4 historical local classifier transport diagnostics

**6 December 2026 correction.** The calls sent candidate intent codes and language without the user's question. The table records historical response validity, latency and fallback under that interface. It does not measure Gemma 3 1B language classification quality. The experimental adapter is disabled in release configuration. [Evaluation limits](EVALUATION_LIMITATIONS.md)

On 5 December 2026 the tested workstation ran Windows 11 build 26200, Python 3.12.10, Intel Core i7-6600U (2 cores, 4 logical threads), Intel HD 520, and 8,438,509,568 bytes of installed RAM. Ollama 0.40.21 already had `gemma3:1b`. The runtime reported 883,173,621 loaded bytes (about 842 MiB), zero VRAM bytes and 4,096 tokens of context. This is runtime-reported model residency. Process-wide model memory and sustained CPU utilization were unavailable. The test used loopback and the existing OpenAI-compatible provider contract, with no downloads or paid services.

| Route | Applicable cases | Agreement with independent expectations | Provider results | p50 / p95 |
| --- | ---: | --- | --- | --- |
| Deterministic | 22 | 10/22 (5/11 Arabic, 5/11 English) | Six safe negatives, four direct routes, 12 safe ambiguous abstentions | 0.269 / 0.440 ms |
| Real provider, 20 s diagnostic cap | 22 total; 12 provider calls | 10/22 (5/11 per language) | 0/12 valid; 12 `provider_invalid` | 2,041.555 / 8,101.765 ms |
| Real provider, 0.9 s budget | 22 total; 12 provider calls | 10/22 (5/11 per language) | 0/12 valid; 12 `provider_unavailable` | 990.712 / 1,181.131 ms |

Provider timing includes client setup and loopback transport, with the first reported 20 s diagnostic request taking 8,101.765 ms. Only ambiguous questions make model calls. The provider receives enumerated candidate intents and the locale. Six paired questions deliberately share candidate sets with opposite priorities, which exposes an information limit at this boundary. All four injection cases and both unsupported questions were stopped before contacting the provider; this verifies the application boundary for those inputs. A reserved non-listening loopback port produced `provider_unavailable` and no decision in 910.572 ms. The separate integrated benchmark verified the API preserves safe abstention when the provider fails.

**Historical outcome:** The interface produced no accepted responses at the tested budgets. Deterministic routing remains active. [Separate registered-phrase regression](AGENT_EVALUATION.md)

This command describes the historical diagnostic on the rc.1 snapshot with an already installed model. Current routing abstains before provider dispatch on explicit compound requests.

```text
python -m scripts.benchmark_local_classifier --endpoint http://127.0.0.1:11434/v1 --model gemma3:1b --diagnostic-timeout 20
```
