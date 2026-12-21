# ZunoOS

A compact desktop operating system on minimal Debian, for x86-64 and ARM64, that runs Linux, Windows and Android apps.

**Status:** Managed Alpha 1.3.16 is public for offline virtual machines only. Version 1.4.0 is in development. See the [roadmap](docs/Roadmap.md).

- First-party code: C++ for the desktop, Rust for system services.
- Signed A/B updates with automatic rollback and per-slot boot records.
- Encrypted user storage with a recovery key.
- Optional Wine, FEX and Android runtime packs.

## Read next

- [Roadmap](docs/Roadmap.md)
- [Working guide](AGENTS.md)
- [Builder setup](docs/builder.md) and [storage](docs/storage.md)
- [Boot integrity design](docs/Boot-Update-Design.md) and [results](docs/R6-Boot-Records-Results.md)
- [Public tester guide](docs/ZunoOS-1.3.16-QEMU-Test-Guide.md)

Earlier milestone reports, scripts and prototypes are in Git history under the tag `before-compact`.

Do not write any ZunoOS image to a physical disk.
