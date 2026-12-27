// swift-tools-version: 6.2

import PackageDescription

/// `/sk:review`'s check of "2+ arguments, parameters, cases or ternary branches → one per line"
/// (`code-style.md → Formatting`), on the syntax tree, so nested calls and strings can't hide a line.
let package = Package(
  name: "args-lint",
  platforms: [.macOS(.v15)],
  dependencies: [
    // swift-syntax is approved for compile-time and tooling use (`KitMacros`, this check).
    .package(
      url: "https://github.com/swiftlang/swift-syntax",
      "602.0.0"..<"603.0.0"
    )
  ],
  targets: [
    .executableTarget(
      name: "ArgsLint",
      dependencies: [
        .product(
          name: "SwiftParser",
          package: "swift-syntax"
        ),
        .product(
          name: "SwiftSyntax",
          package: "swift-syntax"
        )
      ]
    )
  ]
)
