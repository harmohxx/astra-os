# ASTRA local services

`astra_services.py` implements real local storage for the Authority,
Investigate, Evidence, Eye, and Emergency modules. It uses SQLite and stores a
hash-linked audit chain; it does not invent external records or provide network
surveillance.

```bash
python3 applications/astra-services/astra_ctl.py --state-dir ./astra-state init
python3 applications/astra-services/astra_ctl.py --state-dir ./astra-state user-add bootstrap admin system-administrator
```

In production the CLI must be wrapped by a system service with authenticated
sessions and filesystem permissions. The current CLI is intended for local,
single-operator development and automated tests.
