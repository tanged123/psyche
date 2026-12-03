---
name: embedded
description: "Rules for embedded and flight software (FSW) in Ada/SPARK, C, C++ and Rust: hard real-time, safety-critical, flight computers, RTOS tasks, drivers, cFS or F Prime components, fault management. Use when writing, reviewing or verifying code that runs on target hardware or must meet safety or certification standards."
---

# Embedded and flight software

Safety-critical code trades convenience for predictability. Follow the
project's coding standard first (NASA Power of 10, JPL C, MISRA C/C++, AUTOSAR,
JSF AV C++, SPARK/Ravenscar profile) and its certification process (DO-178C,
NPR 7150.2, ECSS). These are the defaults when nothing stricter applies.

## Predictability (Power of 10 baseline)

- Simple control flow: no recursion, no `goto`, no `setjmp`/`longjmp`.
- Every loop has a static upper bound that a tool or reviewer can verify.
- No dynamic allocation after initialization. Pools, fixed buffers, static
  task stacks with measured high-water marks.
- Functions short enough to verify (about one screen); at least two assertions
  or contracts per function on non-trivial logic; every return value checked.
- Smallest possible scope for data; no hidden globals; restricted pointer use
  (single dereference, no function pointers outside a dispatch table).
- Zero compiler warnings at the strictest level, plus static analysis
  (CodeSonar, Polyspace, cppcheck/MISRA checkers, clippy, GNATprove) in CI.

## Ada and SPARK

- Prefer SPARK for flight logic: prove absence of runtime errors (no overflow,
  range or index failures), then functional contracts where they pay off.
- Strong typing as the main tool: distinct types and subtypes with ranges for
  every physical quantity, ID and mode; no `Unchecked_Conversion` outside a
  blessed hardware-interface package.
- `Pre`/`Post`/`Type_Invariant` contracts on public subprograms; `Global` and
  `Depends` aspects to make data flow explicit.
- Ravenscar or Jorvik profile for tasking: static tasks, protected objects,
  no dynamic task creation, no `abort`.
- Runtime checks stay enabled unless SPARK proof shows them redundant;
  suppressing a check requires the proof.

## C, C++ and Rust on target

- C/C++: fixed-width integer types, explicit volatile and memory barriers for
  hardware registers and ISR-shared data, no exceptions or RTTI in flight code,
  no undefined behavior (sanitizers and UBSan on host builds).
- Rust: `no_std`, no panics on target paths (`panic = "abort"` plus lints
  against `unwrap`/indexing), `unsafe` confined to HAL/PAC modules.

## Timing and concurrency

- Rate-monotonic or table-driven scheduling with documented rates, deadlines
  and priorities. Measure worst-case execution time on target, not averages.
- ISRs do minimal work and hand off to tasks. Bounded queues with defined
  overflow behavior; no priority inversion (priority inheritance or ceiling).
- Time from a monotonic source with explicit units and rollover handling.

## Fault management

- Every failure mode has a defined response (FDIR): detect, isolate, recover
  or safe the vehicle. Watchdogs serviced only from healthy control paths.
- Commands are validated (range, mode, authority) before execution; telemetry
  reports what was rejected and why.
- Persistent state survives resets with integrity checks (CRC, redundancy).

## Verification

- Requirements trace to code and tests. Structural coverage to the level the
  standard demands (statement, decision, MC/DC).
- Software-in-the-loop on host, processor-in-the-loop, then hardware-in-the-
  loop with fault injection. Flight builds are reproducible and the binary
  that was tested is the binary that flies.
- Simulation models behind the FSW follow the `sim` skill.
