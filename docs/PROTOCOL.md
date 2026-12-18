# UDP Application Protocol

## Transport

The application uses UDP sockets with an authoritative server.
The default server port is 5000. All multibyte integer fields
use network byte order (big-endian).

## Common Header

| Field | Size |
|---|---:|
| Magic identifier (LG) | 2 bytes |
| Packet type | 1 byte |
| Packet sequence | 2 bytes |
| Total | 5 bytes |

## Packet Types

| ID | Type | Direction | Payload size including header |
|---:|---|---|---|
| 1 | JOIN | Client to server | 6-21 bytes |
| 2 | WELCOME | Server to client | 11 bytes |
| 3 | INPUT | Client to server | 14-23 bytes |
| 4 | SNAPSHOT | Server to client | Variable |
| 5 | LEAVE | Client to server | 6 bytes |
| 6 | FULL | Server to client | 5 bytes |
| 7 | READY | Client to server | 6 bytes |

## Packet Bodies

### JOIN

UTF-8 player name containing 1-16 encoded bytes.

### WELCOME

| Field | Bytes |
|---|---:|
| Player ID | 1 |
| Server tick rate | 1 |
| Arena width | 2 |
| Arena height | 2 |

### INPUT

| Field | Bytes |
|---|---:|
| Player ID | 1 |
| Client timestamp in milliseconds | 4 |
| Input record count | 1 |
| Input sequence per record | 2 |
| Direction mask per record | 1 |

Each packet contains one to four input records.
Recent inputs are repeated to mitigate packet loss.

Direction bits:

| Direction | Value |
|---|---:|
| Up | 1 |
| Down | 2 |
| Left | 4 |
| Right | 8 |

The server calculates movement itself rather than accepting
client-supplied positions.

### SNAPSHOT

| Field | Bytes |
|---|---:|
| Snapshot ID | 2 |
| Server tick | 4 |
| Last processed input sequence | 2 |
| Echoed client timestamp | 4 |
| Player count | 1 |
| Player records | 6 per player |
| Coin coordinates | 4 |
| Match-state extension | 7 |

Each player record contains a one-byte player ID,
two-byte X coordinate, two-byte Y coordinate and
one-byte score.

The match-state extension contains:

| Field | Bytes |
|---|---:|
| Match phase | 1 |
| Round ID | 2 |
| Remaining match ticks | 2 |
| Ready player count | 2 |

Match phases are 0 (waiting), 1 (active) and 2 (finished).

The decoder supports snapshots without the match-state
extension. The current server includes the extension.

Snapshot size with the extension is 29 + 6N bytes,
where N is the number of players.

| Players | UDP payload | IPv4/UDP size |
|---:|---:|---:|
| 2 | 41 | 69 |
| 3 | 47 | 75 |
| 4 | 53 | 81 |
| 8 | 77 | 105 |
| 12 | 101 | 129 |

IPv4/UDP sizes assume a standard 20-byte IPv4 header
and an 8-byte UDP header. Ethernet overhead is excluded.

### LEAVE and READY

Each contains a one-byte player ID.

LEAVE requests graceful disconnection.
READY indicates readiness for another match.

### FULL

Contains only the common header and indicates that
the server has reached its configured capacity.

## Sequence Numbers

Packet and input sequences use unsigned 16-bit values.

A sequence is newer when:

    0 < (new - previous) mod 65536 < 32768

This handles sequence wraparound and supports detection
of stale, duplicate and missing updates.

## Connection Lifecycle

1. Client sends JOIN.
2. Server validates capacity and assigns a player ID.
3. Server returns WELCOME or FULL.
4. Client transmits input messages at 30 Hz.
5. Server transmits authoritative snapshots at 20 Hz.
6. Client sends LEAVE when exiting gracefully.
7. Inactive sessions expire after three seconds.

JOIN retries occur every 500 milliseconds, with a
maximum of five attempts.

Repeated JOIN requests from an existing endpoint
reuse its assigned player ID.

## Reliability and Validation

- Sequence-based stale and duplicate rejection.
- Redundant input records.
- Full-state snapshots.
- Bounded extrapolation and recovery blending.
- Endpoint and player-ID validation.
- Packet length and direction-mask validation.
- Server-controlled movement and scoring.
- Inactivity timeout.

UDP delivery is not guaranteed. Input redundancy
mitigates loss but does not guarantee delivery.

The protocol does not provide encryption or
cryptographic authentication.

## Implementation

The packet encoder and decoder are implemented in
protocol.py. Server-side processing is implemented
in server.py, and client-side processing in client.py.

Configurable minimum player counts do not modify
the packet format.
