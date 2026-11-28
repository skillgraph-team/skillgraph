"""One module per LLM provider. Each one turns messages into one HTTP call and the answer
into a `Reply`. Shared HTTP handling (errors, retries) is in `http.py`."""
