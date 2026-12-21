# CORE-01 · x86-64 `int3` kernel panic

**21 December 2026. Probable cause: a race in QEMU's multi-threaded x86 emulation, not a ZunoOS fault.** This needs an independent reviewer before CORE-01 closes.

## The two retained crashes

| Record | Location |
|---|---|
| `android-cold-launch-r9/amd64/control-1` | `__schedule+0x45c` |
| `android-registration-1315-r1/amd64/fresh-1` | `ttwu_do_activate+0x112` |

Both are `Oops: int3`, one byte into a kernel patch site. In both, the dumped bytes already show the **finished** instruction (`e9`, `eb`), not a breakpoint. More than one CPU hit the same site. Both used QEMU's x86 emulation with four CPUs while Android was starting.

Linux patches these sites by writing a temporary breakpoint, synchronizing every CPU, then writing the final byte. Executing the breakpoint afterwards means a CPU ran stale code.

## Mechanism

In QEMU's `notdirty_write()`, a store to code first discards old translations, returns, and only then writes the byte. Another CPU can translate the old byte in between. That translation is never discarded.

## Experiment

ZunoOS kernel 7.3.4-zuno-m12, four CPUs, QEMU 8.2.2. The lab patch adds a 300 microsecond delay in that gap and, optionally, a second discard after the store.

| Emulator | Panics |
|---|---:|
| Gap widened, original order | **3 of 3** |
| Gap widened, second discard added | 0 of 3 |
| Gap widened, one emulation thread | 0 of 1 |
| Unmodified | 0 in 3,000 switch flips |

The reproduced panic has the same signature. See `evidence/r6-boot-records-r1/int3-reproduced.txt`. Other projects reported the same fault and mechanism in October 2026:
[tctiSH/qemu #5](https://github.com/tctiSH/qemu/pull/5), [kromych/badc #1484](https://github.com/kromych/badc/issues/1484), [tamnd/rucc-kernel #88](https://github.com/tamnd/rucc-kernel/pull/88).

## What this does and does not show

It shows that this race alone produces the panic on this exact kernel, and that closing it stops the panic. It cannot prove that the two past crashes had this cause. The original QEMU was 11.1.2, whose source was not checked.

## Proposed closure

1. Check `notdirty_write()` in QEMU 11.1.2 and repeat the experiment there.
2. Run the Android load test on an x86-64 machine with KVM, where this emulator code is not used. This is the strongest remaining test.
3. Tell x86-64 testers on Apple Silicon that rare emulator panics are possible.
4. Independent review.
