"""The agent runtime.

- messages.py: the envelope agents and the orchestrator exchange (D-007)
- definition.py: what an agent is, and what a tool is
- steps.py: the shape of one LLM turn (call a tool, or give the final answer)
- loop.py: runs one agent (M5.1), with the M5.2 checks
- permissions.py: which agent may use which tool
- read_tools.py, read_only.py: the read-only tools and the session they read through
- data_blocks.py, refs.py: untrusted text in data blocks; ids an answer may cite
- errors.py: why a run stopped
Later: orchestrator, retries and run log (M5.3, M5.4).
"""
