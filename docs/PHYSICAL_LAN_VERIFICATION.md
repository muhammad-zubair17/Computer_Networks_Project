# Physical LAN Verification

## Test Environment

- Date: 18 December 2026
- Network: eduroam
- Physical devices: Two laptops
- Server: 10.202.40.209:5000
- Remote laptop: 10.202.38.6
- Transport: UDP
- Concurrent players: Four
- Distribution: Two clients per laptop
- Capture tool: Wireshark/TShark 4.6.8
- Capture interface: Physical Wi-Fi adapter

## Functional Acceptance Tests

| Test | Result |
|---|---|
| Four concurrent players connect | PASS |
| Automatic match start | PASS |
| Player visibility across both laptops | PASS |
| Cross-device movement synchronization | PASS |
| Coin and score synchronization | PASS |
| Match timer synchronization | PASS |
| Match completion after 120 seconds | PASS |
| Consistent winner or draw | PASS |
| Coordinated replay | PASS |
| Abrupt remote-client timeout | PASS |
| Disconnected player removed | PASS |
| Remaining clients continue operating | PASS |
| Match timer continues after disconnection | PASS |
| Server remains operational | PASS |

All 14 functional acceptance checks passed.

## Network Connectivity

ICMP ping did not succeed between the laptops.
However, an application-level UDP JOIN/WELCOME exchange
confirmed bidirectional connectivity.

A scoped Windows Firewall rule permitted inbound UDP
traffic on server port 5000 from the remote laptop.

## Wireshark Evidence

Capture: captures/physical_lan.pcapng

| Metric | Observed value |
|---|---:|
| Capture duration | 29.7775268 seconds |
| Total UDP packets | 2981 |
| INPUT packets | 1789 |
| SNAPSHOT packets | 1192 |
| Unclassified packets | 0 |
| UDP conversations | 2 |
| Average packet rate | 100 packets/s |
| Captured traffic rate | 61 kbps |
| Average packet size | 77 bytes |

The two UDP conversations correspond to the two remote
clients. Local clients communicate through loopback and
are therefore excluded from this physical Wi-Fi capture.

The observed traffic rates agree with the configured
30 Hz client input rate and 20 Hz server snapshot rate.

The captured traffic rate includes both directions and
Ethernet headers. It is not directly comparable to the
downstream-only IPv4/UDP bandwidth metric used in the
controlled scalability experiments.

### Capture Integrity

SHA256:

9bf335d79843a733969b682c30d12e975e36578ed7dba086dbefb1ff3f17c63b

## Abrupt Disconnection

The Remote2 client was forcibly terminated on the remote
laptop without a graceful LEAVE exchange.

The server reported a timeout for Player 2. The player
was removed while the remaining clients and active match
continued operating.

## Evidence Files

- captures/physical_lan.pcapng
- captures/physical_lan_metadata.txt
- captures/physical_lan_conversations.txt
- results/physical_lan_evidence.zip

The ZIP archive contains all four client telemetry CSV
files. Archive integrity was verified successfully.

The archive is distributed separately with the submission
package rather than tracked in Git.

## Limitations

The physical LAN acceptance test was conducted on two
laptops using one campus Wi-Fi network.

The physical LAN server telemetry files were empty and
are excluded from quantitative analysis.

Physical LAN functional verification is supported by
manual acceptance checks, client telemetry and packet
capture evidence.

Controlled performance measurements and precise timeout
measurements are reported separately from the automated
experimental trials.

## Conclusion

The application successfully supported four concurrent
players distributed across two physical laptops.
Authoritative synchronization, match completion, replay
and abrupt disconnection handling were verified over
the physical network.
