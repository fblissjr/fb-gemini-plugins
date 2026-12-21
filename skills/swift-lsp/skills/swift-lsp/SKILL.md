---
name: swift-lsp
description: >-
  SourceKit-LSP MCP bridge, macOS/iOS 27.2+ .swiftinterface/.h SDK inspector,
  and Xcode 27 Agent Skills search (scripts/sourcekit_mcp.py) for Swift 6.4+.
  Use for "swift lsp", "sourcekit-lsp", "swift diagnostics", "lookup
  swiftinterface", "macos/ios 27.2 api", or Swift 6.4/SwiftUI/AppKit/CoreAI/SwiftPM code.
---

# Swift LSP & macOS / iOS 27.2+ SDK Inspector (`swift-lsp`)

Use `swift-lsp-sourcekit` MCP tools (or CLI `scripts/sourcekit_mcp.py`) to verify **Swift 6.4** / **macOS 27.2+ ("Golden Gate")** / **iOS 27.2+** code against the compiler and installed Xcode `.swiftinterface`, C/ObjC `.h`, and bundled Apple Agent Skills/docs before cold `swift build` loops.

## Operational Rules

1. **macOS 27.2+ / iOS 27.2+ / Swift 6.4 baseline:** Unless `Package.swift`/`.xcodeproj` pins lower, use `@available(anyAppleOS 27.0, *)` (or `27.2`) instead of verbose lists, and `@Observable` + `@State` instead of `ObservableObject`/`@Published`/`@StateObject`.
   - **`@State` is a macro in SDK 27:** mark `@State private var` for inline `@Observable` init; never mix a declaration-site default with an `init` assignment (remove the default).
   - **`@ContentBuilder`:** use trailing-closure `.overlay { ... }` / `.background { ... }` for views so the `ShapeStyle` overload isn't picked.
   - **Approachable Concurrency (`SE-0461`/`0466`/`0470`):** `sourcekit_mcp.py` extracts per-target `swiftSettings` (e.g., `-default-isolation MainActor`) and passes `-disable-sandbox` to `swiftc` so macros expand inside sandboxes.
2. **Symbol-anchored LSP queries:** Never guess 0-indexed UTF-16 columns. Pass `file` + 1-based `line` + `symbol` (plus `workspace` or an absolute `file` path on the first call). `sourcekit_mcp.py` searches `line ± 3` and computes exact UTF-16 offsets.
3. **Ground-truth SDK & Apple skill lookup:** Before guessing 27.2+ signatures, call `swift_sdk_interface` (scans `.swiftinterface` and C/ObjC `.h` headers). Use `include_guides: true` or virtual modules `"XcodeSkills"`, `"XcodeDocs"`, `"SwiftDiagnostics"` to search bundled Xcode 27 skills, `AdditionalDocumentation`, and Swift 6.4 diagnostics. Pass `full_content: true` (`max_results: 3`) or `read_file` on the returned path when you need the full guide.
4. **Dual-platform diagnostics:** Default `swift build` only compiles macOS (`arm64-apple-macosx27.2`). After editing `.swift` files, call `swift_diagnostics` with `platform: "both"` to check `#if os(iOS)` and platform-exclusive SwiftUI modifiers.

## Tool Matrix

| Task | MCP Tool | CLI (`sourcekit_mcp.py`) | Key Args |
|---|---|---|---|
| Probe Xcode, LSP, IndexStore, 27.2+ SDKs & skills | `swift_toolchain_probe` | `probe` | `workspace?`, `min_version="27.2"` |
| Dual-platform macro-capable diagnostics | `swift_diagnostics` | `diagnostics` | `files: [...]`, `platform: "macos"\|"ios"\|"both"` |
| Inferred type / isolation / docstring | `swift_hover` | `hover` | `file`, `line`, `symbol` |
| Jump to declaration / type / witness | `swift_definition` | `definition` | `file`, `line`, `symbol`, `kind` |
| Semantic callers across workspace | `swift_references` | `references` | `file`, `line`, `symbol`, `include_declaration` |
| File outline or workspace symbol search | `swift_symbols` | `symbols` | `file?`, `query?` |
| `.swiftinterface`, `.h`, or Apple skills/docs | `swift_sdk_interface` | `sdk` | `module`, `symbol?`, `platform`, `include_guides?`, `full_content?` |
| Diff Xcode beta against baseline | *(CLI)* | `audit-xcode` | `--compare?`, `--available?` |

## 4-Step Loop

1. **Probe once** (`swift_toolchain_probe`) with `workspace` set.
2. **Navigate & ground** (`swift_symbols`, `swift_definition`, `swift_references`, `swift_sdk_interface`).
3. **Edit & diagnose** (`swift_diagnostics` with `platform: "both"`; `swift_hover` on isolation/type errors).
4. **Final verify** with `swift test` or `xcodebuild` only once `error_count: 0`.

## Standalone CLI Fallback

```bash
SWIFT_LSP_PY="<HOME>/.gemini/config/plugins/swift-lsp/skills/swift-lsp/scripts/sourcekit_mcp.py"
python3 "$SWIFT_LSP_PY" probe --workspace .
python3 "$SWIFT_LSP_PY" diagnostics Sources/App/ContentView.swift --platform both --min-version 27.2
python3 "$SWIFT_LSP_PY" hover Sources/App/ContentView.swift --line 42 --symbol fetchModels
python3 "$SWIFT_LSP_PY" sdk SwiftUI --symbol glassEffect --platform macos --guides
python3 "$SWIFT_LSP_PY" sdk XcodeSkills --symbol "State macro" --full-content --max-results 2
python3 "$SWIFT_LSP_PY" audit-xcode --compare /Applications/Xcode.app
```

## References (Load on Demand)

- [`references/sourcekit-lsp-and-indexing.md`](references/sourcekit-lsp-and-indexing.md): `Package.swift` vs `buildServer.json`, `IndexStoreDB`, Xcode 27 linker/module rules, `xcrun mcpbridge`.
- [`references/dual-sdk-macos-ios-27.md`](references/dual-sdk-macos-ios-27.md): macOS/iOS 27.x architecture, Liquid Glass, `@State` macro, `@ContentBuilder`, async `Document`, AppKit 27.0, `FoundationModels`/`CoreAI`/`SwiftData`.
- [`references/swift6-concurrency-diagnostics.md`](references/swift6-concurrency-diagnostics.md): Approachable Concurrency, `~Sendable`, `await` in `defer`, `withTaskCancellationShield`, `withContinuousObservation`, `InlineArray`/`Span`/`UniqueArray`.
