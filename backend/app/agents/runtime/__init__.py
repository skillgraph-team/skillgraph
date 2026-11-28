"""The agent runtime.

- messages.py: the envelope agents and the orchestrator exchange (D-007)
- definition.py: what an agent is, and what a tool is
- steps.py: the shape of one LLM turn (call a tool, or give the final answer)
- loop.py: runs one agent (M5.1), with the M5.2 checks
- permissions.py: which agent may use which tool
- read_tools.py, read_only.py: the read-only tools and the session they read through
- data_blocks.py, refs.py: untrusted text in data blocks; ids an answer may cite
- orchestrator.py: runs a plan of agent tasks, with retries (M5.3)
- limits.py: the per-run limits on LLM calls, tokens and time (M5.4)
- errors.py: why a run stopped
The run log is saved by app/services/run_log.py (M5.4).
"""
