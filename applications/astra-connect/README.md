# ASTRA Connect

ASTRA Connect manages integration and hardware profiles for external feeds, SDR receivers, GPS devices, and mesh radio links.

## Supported Profiles

- Public data feeds (CISA, USGS, NOAA)
- Hardware GPS interfaces (NMEA serial)
- Software-Defined Radio (RTL-SDR ADS-B)
- Mesh communications (LoRa Meshtastic)

## Usage

```bash
python applications/astra-connect/astra_connect.py list
python applications/astra-connect/astra_connect.py get sdr_adsb
python applications/astra-connect/astra_connect.py toggle gps_serial enable
```

