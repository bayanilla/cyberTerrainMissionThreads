# Cyber Terrain Mission Threads

Find the systems your missions depend on, and what you don't know about them.

[Cyber Terrain Scout](https://github.com/bayanilla/CyberTerrainScout) ranks vulnerabilities. This companion ranks the systems themselves. You list what each step of a mission needs; it checks that list against a finished Scout run and shows which systems have no fallback, which were never scanned, and which needs never appeared in traffic.

It only reads the Scout output folder. It does not contact any host. Python 3.10 or newer, no packages to install.

## Try the sample

The sample is synthetic: part of Scout's example output, with two invented missions.

```sh
python -m missionthreads sample/scout_run sample/mission_threads.csv
```

This writes `mission-out/mission_terrain.md` to read and `mission_terrain.json` for scripts. The DNS server ranks first: both missions need it, it has no declared fallback, and it was never scanned.

## Use your own run

```sh
python -m missionthreads path/to/scout-output my_threads.csv -o results
```

Scout must have written its full copies (`normalized/flows.csv`), so leave "Skip full copies" off.

## The thread file

```csv
mission,priority,step,purpose,asset,service,group
Customer portal,1,1,Receive request,10.10.1.10,443/tcp,
Order handling,2,1,Take order,10.10.2.30,8080/tcp,order-app
Order handling,2,1,Take order,10.10.2.31,8080/tcp,order-app
```

One row is one need. A step can have several.

| Column | Meaning |
| --- | --- |
| `priority` | The mission's importance; 1 is highest |
| `asset` | An IP address, as Scout reports it |
| `service` | Optional. Port and protocol; empty means any service on the host |
| `group` | Optional. Rows of one step with the same group can stand in for each other |

> **Keep real thread files out of this repository.** They list critical systems and single points of failure. `.gitignore` skips every CSV outside `sample/`.

## How assets are ranked

By these comparisons, in order:

1. The most important mission the asset supports
2. No declared fallback in that mission, before one with a fallback
3. More mission steps supported
4. Blind spots, before assets with full evidence
5. Scout's worst finding priority, P1 first

There is no score. Each asset comes with a sentence saying why it ranks where it does. Scout's own priorities are shown and never changed.

## What it cannot tell you

- Whether a declared fallback works, or whether the thread file is complete.
- That a need is false. "Not observed" means these sensors did not record it.
- Which earlier step made the traffic. Sessions are counted from any host except Scout's vulnerability scanner, so an attacker's completed sessions count too.

## Tests

```sh
python -m unittest
```
