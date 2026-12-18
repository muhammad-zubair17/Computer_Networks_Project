# Multiplayer LAN Game with Network Synchronization

A real-time multiplayer 2D coin-collection game demonstrating
authoritative client-server architecture, UDP communication,
snapshot interpolation, network fault handling, and performance
evaluation under controlled network conditions.

## Project Information

| Field | Details |
|---|---|
| Course | Computer Networks |
| Institution | NUST - SEECS |
| Class | BSAI-2A |
| Group | 6 |
| Project | 9 - Multiplayer LAN Game with Network Synchronization |
| Language | Python |
| Graphics Framework | Pygame Community Edition |
| Transport Protocol | UDP |

### Team Members

| Name | Registration Number |
|---|---|
| Muhammad Zubair | 544000 |
| Muhammad Abdullah | 548790 |
| Muhammad Qasim Ghazanfar | 543391 |

## Overview

The project investigates how real-time multiplayer applications
maintain consistent game state despite network delay, jitter,
packet loss, and client disconnections.

An authoritative server controls player movement, coin collection,
scores, match progression, and session management. Clients send
movement inputs instead of directly modifying authoritative state.

Two rendering approaches are implemented:

- Direct rendering: displays the latest received server state.
- Interpolation: reconstructs intermediate positions using
  buffered server snapshots.

Their performance is compared through repeatable experiments.

## Features

- Real-time multiplayer gameplay.
- Configurable minimum of two, three or four players.
- Four-player minimum by default.
- Eight-player default server capacity.
- Configurable capacity for scalability experiments.
- Authoritative movement and collision handling.
- Binary UDP application-layer protocol.
- Sequence-number wraparound handling.
- Duplicate and stale packet rejection.
- Redundant movement input transmission.
- Snapshot interpolation.
- Bounded extrapolation during missing updates.
- Holding behaviour during prolonged interruptions.
- Smooth recovery blending.
- Client inactivity detection.
- Match timer, scoring, leaderboard, and replay readiness.
- Network latency and snapshot loss indicators.
- Configurable network impairment proxy.
- Automated headless players.
- CSV telemetry and automated statistical analysis.
- Wireshark packet capture evidence.

## Architecture

The system follows an authoritative client-server architecture.

```mermaid
flowchart LR
    C1[Client 1]
    C2[Client 2]
    C3[Client 3]
    C4[Client 4]
    P[Optional UDP Impairment Proxy]
    S[Authoritative UDP Server]
    G[Game Simulation]
    T[CSV Telemetry]
    A[Experiment Analysis]

    C1 <-->|UDP| P
    C2 <-->|UDP| P
    C3 <-->|UDP| P
    C4 <-->|UDP| P
    P <-->|UDP| S
    S <--> G
    S --> T
    T --> A
```

Clients can connect directly to the server when network impairment
is not required.

The server is the single source of truth for gameplay state.

## System Configuration

| Parameter | Value |
|---|---|
| Default server port | 5000 |
| Default proxy port | 5001 |
| Server simulation rate | 30 Hz |
| Snapshot transmission rate | 20 Hz |
| Client input rate | 30 Hz |
| Client rendering rate | 60 FPS |
| Arena dimensions | 800 x 600 pixels |
| Player movement speed | 180 pixels/second |
| Match duration | 120 seconds |
| Interpolation delay | 100 ms |
| Maximum extrapolation horizon | 250 ms |
| Recovery blending duration | 100 ms |
| Inactivity timeout | 3 seconds |
| JOIN retry interval | 500 ms |
| Maximum JOIN attempts | 5 |
| Input history capacity | 4 records |
| Sequence number size | 16 bits |

## Installation

### Prerequisites

- Python with pip and virtual environment support.
- Git.
- A graphical desktop environment for interactive gameplay.
- Wireshark and Npcap for optional packet inspection.

### Clone the Repository

```powershell
git clone https://github.com/muhammad-zubair17/Computer_Networks_Project.git
cd Computer_Networks_Project
```

### Create the Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Install Dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

The implementation uses pygame-ce, NumPy, pandas, Matplotlib,
pytest, and Python standard-library networking modules.

## Running the Game

### Start the Server

Open a terminal and execute:

```powershell
python server.py --host 0.0.0.0 --port 5000
```

### Start Four Local Players

Open four additional terminals and execute one command in each.

```powershell
python client.py --host 127.0.0.1 --port 5000 --name Player1
```

```powershell
python client.py --host 127.0.0.1 --port 5000 --name Player2
```

```powershell
python client.py --host 127.0.0.1 --port 5000 --name Player3
```

```powershell
python client.py --host 127.0.0.1 --port 5000 --name Player4
```

The match starts automatically when four players are connected
under the default server configuration.

### Configurable Minimum Players

The server supports configurable match-start and replay thresholds.

```powershell
# Two-player minimum
python server.py --min-players 2

# Three-player minimum
python server.py --min-players 3

# Default four-player minimum
python server.py --min-players 4

# Restrict the server to exactly two players
python server.py --min-players 2 --max-players 2
```

The default maximum capacity remains eight players.
The minimum must be two, three or four, and the maximum
must not be smaller than the configured minimum.

The server controls match-start and replay eligibility.
Clients display the connected player count and authoritative
match state. No UDP protocol changes are required.

Two-player and three-player modes passed automated tests
and nine manual localhost acceptance checks.

### Gameplay

- Move using WASD or arrow keys.
- Collect coins to increase your score.
- The highest score at the end of the match wins.
- Press R after the match to indicate readiness for another round.
- Press Escape to exit.

### Connecting Across a LAN

Connect all computers to the same local network.

On the server computer, determine its IPv4 address:

```powershell
ipconfig
```

On each client computer, replace SERVER_IP with the server's
actual LAN IPv4 address:

```powershell
python client.py --host SERVER_IP --port 5000 --name Player1
```

The server firewall must permit inbound UDP traffic on port 5000.

Physical multi-device LAN verification was completed successfully
on 18 December 2026 using two laptops connected to eduroam.

Four concurrent players were distributed across both laptops,
with two clients running on each device.

All 14 functional acceptance checks passed, including movement
and score synchronization, match completion, replay, abrupt
remote-client disconnection and continued server operation.

See [Physical LAN Verification](docs/PHYSICAL_LAN_VERIFICATION.md)
for the complete verification record.

Controlled performance experiments use genuine UDP sockets
over localhost with reproducible network impairment.

## Rendering Modes

### Direct Rendering

```powershell
python client.py --host 127.0.0.1 --port 5000 --name DirectPlayer --mode direct
```

### Snapshot Interpolation

```powershell
python client.py --host 127.0.0.1 --port 5000 --name SmoothPlayer --mode interpolation
```

Interpolation is the default rendering mode.

## Network Impairment

The UDP proxy introduces configurable delay, jitter, and random
packet loss independently of the game implementation.

Start the game server, then execute:

```powershell
python proxy.py --listen-port 5001 --server-host 127.0.0.1 --server-port 5000 --delay 100 --jitter 20 --loss 5 --seed 42
```

Connect clients to proxy port 5001:

```powershell
python client.py --host 127.0.0.1 --port 5001 --name ImpairedPlayer
```

The example introduces:

- 100 ms one-way delay.
- Uniform jitter of approximately +/-20 ms.
- 5% configured random packet loss.
- Seeded random impairment generation.

Actual packet loss and measured RTT may differ from configured
values because of random sampling and application scheduling.

## Automated Players

Start four headless players:

```powershell
python bot.py --host 127.0.0.1 --port 5000 --count 4 --duration 120 --seed 42 --mode interpolation
```

For twelve-player scalability testing, start the server with:

```powershell
python server.py --max-players 12
```

Then execute:

```powershell
python bot.py --host 127.0.0.1 --port 5000 --count 12 --duration 30 --seed 42
```

Automated players use the same UDP client protocol and rendering
state logic as interactive clients.

## Application-Layer Protocol

All messages use a binary UDP payload with a five-byte common header.

| Field | Size |
|---|---|
| Magic bytes (LG) | 2 bytes |
| Packet type | 1 byte |
| Packet sequence | 2 bytes |

Multi-byte integer fields use network byte order.

| Type | ID | Purpose |
|---|---|---|
| JOIN | 1 | Request a player session |
| WELCOME | 2 | Return player ID and server configuration |
| INPUT | 3 | Transmit movement input history |
| SNAPSHOT | 4 | Transmit authoritative game state |
| LEAVE | 5 | Request graceful disconnection |
| FULL | 6 | Reject connection when capacity is reached |
| READY | 7 | Indicate readiness for another match |

Sequence numbers wrap modulo 65536. Duplicate and stale updates
are rejected using modular sequence comparison.

UDP does not guarantee delivery or ordering. The application
handles these limitations using sequence numbers, JOIN retries,
redundant inputs, full-state snapshots, and recovery logic.

## Automated Testing

Run the complete regression suite:

```powershell
python -m pytest -q
```

Latest verified result:

```text
144 passed
```

The tests cover protocol encoding and decoding, sequence handling,
game simulation, server behaviour, interpolation, replay readiness,
network impairment, automated players, and statistical utilities.

## Experimental Methodology

The evaluation includes 85 performance trials and 20 failure
or input-validation trial runs.

Each scenario is repeated five times using seeds 42 through 46.

| Scenario | Configuration | Trials |
|---|---|---:|
| S1 | Normal operation with four players | 5 |
| S2 | Delay: 0, 50, 100, 200 ms; jitter: 0, 20 ms | 40 |
| S3 | Loss: 0, 5, 10, 20%; delay: 50 ms | 20 |
| S4 | Scalability with 4, 8, and 12 players | 15 |
| Combined | 100 ms delay, 20 ms jitter, 5% loss | 5 |
| S5 | Abrupt termination and network outages | 15 |
| S6 | Invalid, stale, spoofed, and excessive inputs | 5 |
| Total | | 105 |

Normal-operation trials run for 125 seconds. Other performance
trials run for 30 seconds. Failure experiments use scenario-specific
durations.

Direct and interpolation clients are evaluated concurrently in
comparative scenarios. Scalability scenarios use interpolation.

### Reproduce Performance Experiments

```powershell
python experiments/run_experiments.py --suite normal --duration 125 --repeats 5 --seed 42 --output results/experiments
python experiments/run_experiments.py --suite delay --duration 30 --repeats 5 --seed 42 --output results/experiments
python experiments/run_experiments.py --suite loss --duration 30 --repeats 5 --seed 42 --output results/experiments
python experiments/run_experiments.py --suite load --duration 30 --repeats 5 --seed 42 --output results/experiments
python experiments/run_experiments.py --suite combined --duration 30 --repeats 5 --seed 42 --output results/experiments
```

### Reproduce Failure Experiments

```powershell
python experiments/test_failures.py --repeats 5 --seed 42 --output results/failures
```

### Generate Statistical Summaries and Graphs

```powershell
python experiments/analyze_results.py --input results/experiments --output results/analysis
python experiments/plot_results.py --input results/analysis/scenario_summary.csv --output results/graphs
python experiments/plot_failures.py --input results/failures --output results/graphs
```

The complete experimental suite takes approximately one hour,
depending on hardware and scheduling conditions.

## Experimental Results

### Performance Targets

| Metric | Target | Measured | Status |
|---|---|---|---|
| Mean correction reduction under combined impairment | >=50% | 60.18% | PASS |
| Four-player downstream bandwidth per client | <30 kbit/s | 12.96 kbit/s | PASS |
| Twelve-player mean simulation tick duration | <5 ms | 0.0362 ms | PASS |
| Twelve-player tick overrun rate | <1% | 0% | PASS |
| Short-outage recovery | <500 ms | Maximum 135.48 ms | PASS |

### Synchronization Comparison

Under 100 ms delay, 20 ms jitter, and 5% configured packet loss:

| Metric | Direct | Interpolation |
|---|---:|---:|
| Mean correction magnitude | 6.852 px | 2.729 px |
| Mean per-trial 95th-percentile correction | 12.728 px | 8.291 px |
| Mean same-tick position error | 0.287 px | 0.356 px |
| Mean measured RTT | 242.746 ms | 242.418 ms |

Interpolation reduced mean correction magnitude by 60.18%
under the combined impairment scenario.

Across all fourteen comparative scenarios, mean correction
reduction ranged from 56.34% to 76.34%.

![Correction comparison](results/graphs/combined_correction.png)

![Correction versus delay](results/graphs/correction_vs_delay_jitter20.png)

![Correction versus packet loss](results/graphs/correction_vs_loss.png)

### Scalability

| Players | Aggregate Downstream (kbit/s) | Per Client (kbit/s) | Mean Tick (ms) |
|---:|---:|---:|---:|
| 4 | 51.8228 | 12.9557 | 0.0309 |
| 8 | 134.3392 | 16.7924 | 0.0339 |
| 12 | 247.5980 | 20.6332 | 0.0362 |

No simulation tick overruns were recorded in these scalability
experiments.

![Bandwidth versus player count](results/graphs/bandwidth_vs_players.png)

![Simulation tick duration](results/graphs/tick_duration_vs_players.png)

### Network Failure Handling

| Scenario | Successful Trials | Result |
|---|---:|---|
| Abrupt client termination | 5/5 | Mean timeout: 2.999 s |
| One-second outage | 5/5 | Mean recovery: 128.632 ms |
| Five-second outage | 5/5 | Mean timeout: 2.999 s |

The short-outage experiments demonstrated extrapolation,
holding, and recovery without session disconnection.

![Outage recovery](results/graphs/outage_recovery_timeline.png)

![Disconnection timeline](results/graphs/disconnect_timeline.png)

### Input Validation

All 25 input-validation checks passed.

- Invalid movement directions were rejected.
- Spoofed player IDs were rejected.
- Duplicate and stale inputs were ignored.
- Movement did not occur without a simulation tick.
- Sending 1,000 inputs resulted in a maximum movement of
  six pixels during one simulation tick.

Together, the network failure and input-validation experiments
passed all 40 checks.

## Wireshark Evidence

Three verified packet captures are provided in the captures directory.

| Capture | Packets | Duration |
|---|---:|---:|
| normal_operation.pcapng | 4,016 | 20.018 s |
| impaired_network.pcapng | 7,922 | 20.955 s |
| network_failure.pcapng | 5,292 | 26.458 s |
| Total | 17,230 | 67.431 s |

All retained packets were classified using the custom protocol's
magic bytes and packet-type field.

| Packet Type | Total |
|---|---:|
| JOIN | 31 |
| WELCOME | 33 |
| INPUT | 10,207 |
| SNAPSHOT | 6,934 |
| LEAVE | 25 |

FULL and READY packets were not exercised in these capture sessions.

Useful Wireshark display filters:

```text
udp.port == 5000
udp.port == 5001
udp.payload[0:2] == 4c:47
udp.payload[0:3] == 4c:47:03
udp.payload[0:3] == 4c:47:04
```

Capture metadata, UDP conversation statistics, and packet-type
counts are also included.

Proxy captures contain both original and forwarded datagrams.
Their aggregate captured traffic must not be interpreted as
server-only bandwidth.

## Repository Structure

```text
Computer_Networks_Project/
|-- server.py
|-- client.py
|-- game.py
|-- protocol.py
|-- config.py
|-- interpolation.py
|-- proxy.py
|-- bot.py
|-- telemetry.py
|-- metrics.py
|-- requirements.txt
|-- README.md
|-- tests/
|-- experiments/
|   |-- run_experiments.py
|   |-- analyze_results.py
|   |-- plot_results.py
|   |-- test_failures.py
|   `-- plot_failures.py
|-- results/
|   |-- analysis/
|   |-- failures/
|   `-- graphs/
|-- captures/
`-- docs/
```

## Experimental Data

The repository contains statistical summaries, failure experiment
records, sixteen generated graphs, and packet capture evidence.

The complete raw experimental dataset contains 732 files and
occupies approximately 690.60 MB before compression.

It is distributed separately in the submission package as:

```text
results/raw_experimental_data.zip
```

The verified compressed archive is approximately 84.44 MB.
Raw performance CSV files are intentionally excluded from Git
history to avoid unnecessary repository growth.

To analyze the supplied raw data, extract the archive into the
results directory.

## Experimental Environment

The experiments and packet captures were performed using:

- Windows 11, version 25H2.
- Intel Core i5-13420H processor.
- Python 3.14.7.
- pygame-ce 2.5.8.
- SDL 2.32.10.
- Wireshark 4.6.8.
- Npcap loopback capture interface for controlled experiments.
- Physical Wi-Fi capture interface for multi-device verification.

These are recorded experimental environment versions, not mandatory
installation version pins.


## Physical LAN Packet Capture
The physical Wi-Fi capture contains traffic exchanged between
the server and two remote clients during four-player operation.
| Metric | Verified result |
|---|---:|
| Physical laptops | 2 |
| Concurrent players | 4 |
| Functional acceptance checks | 14/14 |
| Capture duration | 29.78 seconds |
| Total UDP packets | 2981 |
| INPUT packets | 1789 |
| SNAPSHOT packets | 1192 |
| Unclassified packets | 0 |
| UDP conversations | 2 |
| Average packet rate | 100 packets/s |
| Captured traffic rate | 61 kbps |
Evidence files:
- captures/physical_lan.pcapng
- captures/physical_lan_metadata.txt
- captures/physical_lan_conversations.txt
- results/physical_lan_evidence.zip
The telemetry archive contains four client CSV files and
is distributed separately with the submission package.

The physical capture includes both traffic directions and
Ethernet headers. Its bandwidth figure is not directly
comparable to the downstream-only IPv4/UDP bandwidth
reported in the controlled scalability experiments.
## Supporting Documentation

- [UDP Protocol Specification](docs/PROTOCOL.md)
- [System Architecture](docs/ARCHITECTURE.md)

- [Physical LAN Verification](docs/PHYSICAL_LAN_VERIFICATION.md)
## Verification Summary
| Verification category | Result |
|---|---:|
| Original automated tests | 117/117 |
| Configurable minimum player tests | 27/27 |
| Total automated tests | 144/144 |
| Controlled performance trials | 85 |
| Network failure trials | 15 |
| Input validation trials | 5 |
| Total experimental trials | 105 |
| Failure and validation checks | 40/40 |
| Physical LAN acceptance checks | 14/14 |
| Configurable player manual checks | 9/9 |
The controlled experiments and physical LAN tests were
conducted before the configurable minimum player enhancement.
The original four-player default configuration was preserved,
and all existing automated tests passed after the enhancement.

## Limitations

- Physical LAN verification covered two laptops on one campus
Wi-Fi network.
- Physical LAN server telemetry files were empty and excluded
  from quantitative analysis.
- Two-player and three-player modes were manually verified
  over localhost rather than separate physical devices.
- Controlled localhost impairment does not reproduce every
  characteristic of a physical wireless network.
- Interpolation introduces intentional rendering latency.
- Interpolation reduces correction magnitude but can increase
  same-tick position error under packet loss.
- Simulation tick duration excludes network processing,
  snapshot transmission, and CSV logging.
- Full-state snapshots increase aggregate bandwidth as player
  count grows.
- Sequence-gap measurements may include reordered updates.
- Client-side prediction and reconciliation are not implemented.
- The application does not provide encrypted transport or
  cryptographic player authentication.
- Failure timeline graphs illustrate one repetition, while
  aggregate failure statistics use all five repetitions.
- Seeded experiments improve reproducibility but operating-system
  scheduling can cause variations between runs.

## References

1. J. Postel, User Datagram Protocol, RFC 768.
   https://www.rfc-editor.org/rfc/rfc768

2. W. Eddy, Transmission Control Protocol, RFC 9293.
   https://www.rfc-editor.org/rfc/rfc9293

3. Gabriel Gambetta, Fast-Paced Multiplayer.
   https://www.gabrielgambetta.com/client-server-game-architecture.html

4. Glenn Fiedler, Snapshot Interpolation.
   https://gafferongames.com/post/snapshot_interpolation/

5. Valve Developer Community, Source Multiplayer Networking.
   https://developer.valvesoftware.com/wiki/Source_Multiplayer_Networking

6. Python Socket Documentation.
   https://docs.python.org/3/library/socket.html

7. Pygame Community Edition Documentation.
   https://pyga.me/docs/

8. Wireshark User Guide.
   https://www.wireshark.org/docs/wsug_html_chunked/

## Academic Purpose

Developed as a Computer Networks semester project at NUST SEECS
to demonstrate real-time network communication, synchronization,
transport-layer trade-offs, and experimental performance analysis.
