"""The one door to the LLM (M2.2). Nothing outside this package talks to an LLM provider.

How a call flows:

    LLMClient.complete(messages, OutputModel)          client.py: adds the JSON schema,
      -> FallbackProvider                               checks the answer, repairs once
           -> CassetteProvider (record/replay)          fallback.py: next provider only when
                -> GeminiProvider / OllamaProvider       one "can't answer now" (D-034)
                                                        cassettes.py: saved answers for tests
                                                        providers/: the HTTP calls

Build it from settings with `factory.build_client()`; tests build the pieces directly.
"""
