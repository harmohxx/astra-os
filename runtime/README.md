# ASTRA runtime image

Build a real, non-root application environment:

```bash
docker build -f runtime/Dockerfile -t astra-runtime .
docker run --rm -e ASTRA_AUTHORIZED_SCOPE=example.org astra-runtime cisa-kev
docker run --rm -e ASTRA_AUTHORIZED_SCOPE=198.51.100.0/24 astra-runtime trace 198.51.100.10
```

The `shodan` command requires `SHODAN_API_KEY` and permits only a single host
inside `ASTRA_AUTHORIZED_SCOPE`. The image deliberately has no embedded API keys
and runs as an unprivileged user.
