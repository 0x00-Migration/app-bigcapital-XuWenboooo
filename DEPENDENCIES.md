# Bigcapital packaging inputs

This package contains the original accounting application with private local services for Dopame. The corresponding Bigcapital source archive and dependency source archives are separate handoff files.

| Component | Source and notices |
| --- | --- |
| Bigcapital | Upstream commit `1194abf28bbbff2acd9350c666598681e7674f62`. Root AGPL license, exact corresponding source receipt and adaptation sources accompany the package. |
| MySQL 8.0.46 | Pinned Oracle MySQL binaries and runtime closure obtained from Ubuntu packages. Package notices accompany the standalone ELF loader. The Ubuntu sources and original patches for the recorded version are in the distribution source directory. |
| Redis 7.0.15 | Ubuntu package revision `5:7.0.15-1ubuntu0.24.04.5`. The recorded binary and source versions, SHA-256 values, and copyright of each staged dynamic library are in `component-licenses/Redis-runtime/COMPONENTS.json`. |
| Garage v1.3.1 | Upstream Linux x86_64-musl binary and original AGPL license. Corresponding source at `8fb052651d8185b3ed33d8f7bf934042e070343a` is in `garage-v1.3.1-source-8fb0526.tar.gz`, SHA-256 `491e34bb5026dd03da9e6b0bc89db2eea3705011ee4b1193400bcb2f1f4e24d0`. |
| Gotenberg, Chromium, LibreOffice | The portable v2 renderer has Chromium credits, Go module notices and Ubuntu component notices. Its identified archive SHA-256 is `8a2e6a9eac72b4ca70e38f65df9db6a1e94feb5af2ee84e99cb145f656b75751`. The Ubuntu documentation supplement has SHA-256 `856eaf4e6a556455ab6b1d56569c57fff4ff70db221aacaffe76a058ef2a2df5` and supplies the original targets of eleven relative documentation links. |
| Flexboxgrid 6.3.1 | Official npm release, SHA-512 integrity verified. Apache 2.0 text accompanies the bundled stylesheet. |

The target deployment starts its own loopback MySQL, Redis, Garage and PDF service, then uses the actual upstream Nest migrations and web build. Local package content and native resources have independent SHA-256 manifests.

