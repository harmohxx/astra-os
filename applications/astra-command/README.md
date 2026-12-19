# ASTRA Command

`astra_command.py` is a local, read-only system metric collector. It provides
actual host metrics for a future desktop dashboard and intentionally returns
`null` where a platform does not expose a metric. It performs no remote calls.
