# System Architecture

## Architecture Overview

The application follows an authoritative client-server
architecture. Clients transmit input commands, while
the server owns the canonical game state.

    Client 1 ---- UDP ----+
    Client 2 ---- UDP ----+---- Authoritative Server
    Client 3 ---- UDP ----+       |
    Client 4 ---- UDP ----+       +-- Game Simulation
                                  +-- Session Management
                                  +-- Snapshot Generation
                                  +-- Server Telemetry

An optional UDP impairment proxy is placed between
clients and the server during controlled experiments.

## Module Responsibilities

| Module | Responsibility |
|---|---|
| config.py | Shared configuration and timing constants |
| protocol.py | Binary packet serialization and validation |
| game.py | Authoritative simulation, movement, coins and match lifecycle |
| server.py | UDP networking, sessions, simulation scheduling and snapshots |
| client.py | Input handling, rendering and snapshot processing |
| interpolation.py | Interpolation, extrapolation and recovery blending |
| proxy.py | Controlled delay, jitter and packet loss |
| bot.py | Automated headless clients |
| telemetry.py | Client-side measurement recording |
| metrics.py | Statistical and numerical measurement utilities |
| experiments/ | Experiment execution, analysis and graph generation |
| tests/ | Automated verification |
| results/ | Experimental measurements and graphs |
| captures/ | Wireshark packet evidence |

## Timing Configuration

| Parameter | Value |
|---|---|
| Server simulation | 30 Hz |
| Snapshot transmission | 20 Hz |
| Client input transmission | 30 Hz |
| Client rendering target | 60 FPS |
| Interpolation delay | 100 ms |
| Maximum extrapolation | 250 ms |
| Recovery blending | 100 ms |
| Inactivity timeout | 3 seconds |
| Match duration | 120 seconds |
| Arena dimensions | 800 x 600 |
| Player movement speed | 180 pixels/s |
| Default minimum players | 4 |
| Configurable minimum players | 2, 3 or 4 |
| Default maximum players | 8 |
| Tested scalability capacity | 12 |

## Authoritative Simulation

The server advances the game using fixed simulation ticks.

Clients provide directional input rather than positions.
The server normalizes diagonal movement, applies speed
constraints and enforces arena boundaries.

Coin collection, score updates, match timing and winner
determination are calculated exclusively by the server.

## Match Lifecycle

    WAITING
       |
       | Configured minimum reached
       v
    ACTIVE
       |
       | Match duration elapsed
       v
    FINISHED
       |
       | Minimum satisfied and all connected players ready
       v
    Reset and start another round

The default minimum is four players. Optional server
configuration permits two-player and three-player matches.

An active match can continue after a player disconnects.
The minimum threshold controls match start and replay
eligibility rather than terminating an active match.

## Client Synchronization

The client accepts authoritative snapshots and rejects
stale or duplicate updates.

Two rendering modes are available:

- Direct: render the latest accepted authoritative state.
- Interpolation: render a delayed state using buffered snapshots.

Interpolation estimates positions between known snapshots.

When the target rendering time exceeds the latest
available snapshot, bounded extrapolation is used.
After the extrapolation limit, positions are held.

When sufficient snapshots become available again,
recovery blending reduces abrupt visual corrections.

Interpolation introduces intentional rendering latency
in exchange for smoother visual movement.

## Network Impairment

The optional proxy introduces configurable one-way delay,
jitter and independent packet loss in both directions.

Separate upstream sockets preserve individual client
identities at the authoritative server.

Seeded random impairment supports repeatable experiments,
although operating-system scheduling introduces variation.

## Experimental Architecture

Headless bots generate reproducible gameplay input.

The experiment runner starts the server, optional proxy
and clients, then records server and client telemetry.

Analysis scripts calculate bandwidth, simulation tick
duration, correction magnitude, position error, RTT
and other synchronization metrics.

Direct rendering is the baseline for comparison with
interpolation.

## Verification

- 144 automated tests passed.
- 85 controlled performance trials completed.
- 15 network failure trials completed.
- 5 input validation trials completed.
- 40 failure and validation checks passed.
- 14 physical LAN acceptance checks passed.
- 9 configurable player manual checks passed.

Physical LAN testing used four clients distributed
across two laptops connected to eduroam.

The configurable minimum player enhancement was added
after the original experimental and physical LAN trials.
The default four-player behavior was retained and all
original automated tests passed.

## Limitations

- Centralized server is a single point of failure.
- UDP does not guarantee delivery or ordering.
- Interpolation adds intentional rendering delay.
- Extrapolation may temporarily introduce position error.
- Full-state snapshots increase bandwidth with player count.
- Controlled localhost impairment cannot reproduce every
  characteristic of a physical wireless network.
- Physical LAN server telemetry was unavailable for analysis.
- No cryptographic authentication or encryption is implemented.
