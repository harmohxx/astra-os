# ASTRA Sentinel

`sentinel_status.py` inspects actual installed defensive tools and prints their
real command output or the truthful `not-installed`/`error` state. It never
starts scans, alters firewall policy, or claims an alert. Tools are optional and
must be installed/configured independently in the Debian image.
