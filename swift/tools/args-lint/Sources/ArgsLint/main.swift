import Foundation
import SwiftParser
import SwiftSyntax

// Also: a `try?` needs a comment saying why its failure is safe to ignore (`error-handling.md`), on the
// lines above its statement or at the end of its line.
//
// Usage: args-lint [--fix] <Swift files or folders>…
// Prints `path:line: rule: message` for each finding and exits 1 when there is any. `--fix` puts each
// argument and ternary branch on its own line instead; run `swiftformat` after it for the indentation.
// A data table turns the check off between `// args-lint:off` and `// args-lint:on`, and says why. Only its
// rows: a `func`, `init`, type or extension inside the region is reported, so logic can't hide there.

/// Calls the rule lets stay on one line (`code-style.md → Formatting → Exceptions`).
let exemptCalls: Set<String> = [
  "min",
  "max",
  "GridItem",
  "ForEach",
  "environment",
  "toolbar",
  "padding"
]

struct Finding {
  let line: Int
  let rule: String
  let message: String
  /// The text edits that fix it: byte ranges of the file and what replaces them.
  let edits: [(Range<Int>, String)]
}

final class Checker: SyntaxVisitor {
  let converter: SourceLocationConverter
  let offLines: Set<Int>
  var findings: [Finding] = []

  init(
    tree _: SourceFileSyntax,
    converter: SourceLocationConverter,
    offLines: Set<Int>
  ) {
    self.converter = converter
    self.offLines = offLines
    super.init(viewMode: .sourceAccurate)
  }

  private func line(_ node: some SyntaxProtocol) -> Int {
    node.startLocation(converter: converter).line
  }

  private func report(
    _ node: some SyntaxProtocol,
    rule: String,
    _ message: String,
    edits: [(Range<Int>, String)]
  ) {
    let line = line(node)
    guard !offLines.contains(line) else { return }
    findings.append(
      Finding(
        line: line,
        rule: rule,
        message: message,
        edits: edits
      )
    )
  }

  /// A line break before `node`, replacing the spaces in front of it.
  private func breakBefore(_ node: some SyntaxProtocol) -> (Range<Int>, String) {
    let start = node.positionAfterSkippingLeadingTrivia.utf8Offset
    var trimmed = start
    if let token = node.previousToken(viewMode: .sourceAccurate),
       token.trailingTrivia.allSatisfy(\.isSpaceOrTab) {
      trimmed = token.endPositionBeforeTrailingTrivia.utf8Offset
    }
    return (trimmed..<start, "\n")
  }

  /// Every item on its own line, the first one below the opening bracket.
  private func checkOnePerLine(
    open: TokenSyntax,
    items: [Syntax],
    what: String,
    at node: some SyntaxProtocol
  ) {
    guard items.count >= 2 else { return }
    var previous = line(open)
    for item in items {
      let current = line(item)
      if current == previous {
        var edits = items.filter(startsOnTheLineBefore).map { breakBefore($0) }
        if let last = items.last?.lastToken(viewMode: .sourceAccurate),
           let close = last.nextToken(viewMode: .sourceAccurate),
           line(close) == line(last) {
          edits.append(breakBefore(close))
        }
        report(
          node,
          rule: "one_argument_per_line",
          "\(items.count) \(what) go one per line",
          edits: edits
        )
        return
      }
      previous = current
    }
  }

  /// The item shares its line with whatever comes before it (the bracket or the previous item).
  private func startsOnTheLineBefore(_ item: Syntax) -> Bool {
    guard let previous = item.previousToken(viewMode: .sourceAccurate) else { return false }
    return line(item) == line(previous)
  }

  private func calledName(_ expression: ExprSyntax) -> String? {
    if let reference = expression.as(DeclReferenceExprSyntax.self) {
      return reference.baseName.text
    }
    if let member = expression.as(MemberAccessExprSyntax.self) {
      return member.declName.baseName.text
    }
    return nil
  }

  private func isInPattern(_ node: some SyntaxProtocol) -> Bool {
    var parent = node.parent
    while let current = parent {
      if current.is(ExpressionPatternSyntax.self) || current.is(MatchingPatternConditionSyntax.self) {
        return true
      }
      if current.is(CodeBlockItemSyntax.self) {
        return false
      }
      parent = current.parent
    }
    return false
  }

  override func visit(_ node: FunctionCallExprSyntax) -> SyntaxVisitorContinueKind {
    guard let open = node.leftParen, !isInPattern(node) else { return .visitChildren }
    if let name = calledName(node.calledExpression), exemptCalls.contains(name) {
      return .visitChildren
    }
    checkOnePerLine(
      open: open,
      items: node.arguments.map { Syntax($0) },
      what: "arguments",
      at: node
    )
    return .visitChildren
  }

  override func visit(_ node: MacroExpansionExprSyntax) -> SyntaxVisitorContinueKind {
    if let open = node.leftParen {
      checkOnePerLine(
        open: open,
        items: node.arguments.map { Syntax($0) },
        what: "arguments",
        at: node
      )
    }
    return .visitChildren
  }

  override func visit(_ node: FunctionParameterClauseSyntax) -> SyntaxVisitorContinueKind {
    checkOnePerLine(
      open: node.leftParen,
      items: node.parameters.map { Syntax($0) },
      what: "parameters",
      at: node
    )
    return .visitChildren
  }

  override func visit(_ node: EnumCaseParameterClauseSyntax) -> SyntaxVisitorContinueKind {
    checkOnePerLine(
      open: node.leftParen,
      items: node.parameters.map { Syntax($0) },
      what: "associated values",
      at: node
    )
    return .visitChildren
  }

  override func visit(_ node: TryExprSyntax) -> SyntaxVisitorContinueKind {
    guard node.questionOrExclamationMark?.tokenKind == .postfixQuestionMark else { return .visitChildren }
    var statement = Syntax(node)
    while let parent = statement.parent, !parent.is(CodeBlockItemSyntax.self), !parent.is(MemberBlockItemSyntax.self) {
      statement = parent
    }
    let before = statement.firstToken(viewMode: .sourceAccurate)?.leadingTrivia ?? []
    var lineEnd = node.lastToken(viewMode: .sourceAccurate)
    while let next = lineEnd?.nextToken(viewMode: .sourceAccurate), line(next) == line(node) {
      lineEnd = next
    }
    let after = lineEnd?.trailingTrivia ?? []
    let hasComment = (Array(before) + Array(after)).contains { piece in
      switch piece {
      case .blockComment,
           .lineComment:
        true
      default:
        false
      }
    }
    if !hasComment {
      report(
        node,
        rule: "try_optional_needs_reason",
        "say in a comment why ignoring this failure is safe",
        edits: []
      )
    }
    return .visitChildren
  }

  /// Outside an argument, a ternary's `?` and `:` each start their own line.
  override func visit(_ node: UnresolvedTernaryExprSyntax) -> SyntaxVisitorContinueKind {
    guard let sequence = node.parent?.parent?.as(SequenceExprSyntax.self) else { return .visitChildren }
    let start = line(sequence)
    let question = line(node.questionMark)
    let colon = line(node.colon)
    guard question == start || colon == question else { return .visitChildren }
    if isArgument(sequence), sequence.endLocation(converter: converter).line == start {
      return .visitChildren
    }
    report(
      node,
      rule: "ternary_one_branch_per_line",
      "a ternary's branches go on their own lines outside an argument",
      edits: [
        breakBefore(node.questionMark),
        breakBefore(node.colon)
      ]
    )
    return .visitChildren
  }

  /// An argument, an array element or an interpolated value — before any statement or closure.
  private func isArgument(_ node: some SyntaxProtocol) -> Bool {
    var parent = node.parent
    while let current = parent {
      if current.is(LabeledExprSyntax.self) || current.is(ArrayElementSyntax.self) {
        return true
      }
      if current.is(CodeBlockItemSyntax.self) || current.is(ClosureExprSyntax.self)
        || current.is(PatternBindingSyntax.self) || current.is(ReturnStmtSyntax.self) {
        return false
      }
      parent = current.parent
    }
    return false
  }
}

/// Lines between `// args-lint:off` and `// args-lint:on`.
func offLines(_ text: String) -> Set<Int> {
  var lines = Set<Int>()
  var isOff = false
  for (index, line) in text.components(separatedBy: "\n").enumerated() {
    let trimmed = line.trimmingCharacters(in: .whitespaces)
    if trimmed.hasPrefix("// args-lint:off") {
      isOff = true
    } else if trimmed.hasPrefix("// args-lint:on") {
      isOff = false
    }
    if isOff {
      lines.insert(index + 1)
    }
  }
  return lines
}

/// Declarations of logic inside an off region: it holds a table's rows only.
func logicInOffRegions(_ text: String) -> [Finding] {
  let declaration = #/
    ^ (?: (?: public | internal | private | fileprivate | static | mutating | nonisolated ) \s+ )*
    (?: func | init | struct | class | enum | actor | extension ) \b
  /#
  var findings = [Finding]()
  var isOff = false
  for (index, line) in text.components(separatedBy: "\n").enumerated() {
    let trimmed = line.trimmingCharacters(in: .whitespaces)
    if trimmed.hasPrefix("// args-lint:off") {
      isOff = true
    } else if trimmed.hasPrefix("// args-lint:on") {
      isOff = false
    } else if isOff, trimmed.contains(declaration) {
      findings.append(
        Finding(
          line: index + 1,
          rule: "args_lint_off_rows_only",
          message: "an args-lint:off region holds a table's rows only, not a declaration",
          edits: []
        )
      )
    }
  }
  return findings
}

func swiftFiles(_ path: String) -> [String] {
  var isDirectory: ObjCBool = false
  guard FileManager.default.fileExists(
    atPath: path,
    isDirectory: &isDirectory
  ) else { return [] }
  guard isDirectory.boolValue else {
    return path.hasSuffix(".swift")
      ? [path]
      : []
  }
  let enumerator = FileManager.default.enumerator(atPath: path)
  var files = [String]()
  while let relative = enumerator?.nextObject() as? String {
    if relative.contains(".build/") || relative.hasPrefix(".build") {
      continue
    }
    if relative.hasSuffix(".swift") {
      files.append((path as NSString).appendingPathComponent(relative))
    }
  }
  return files.sorted()
}

func findings(
  in text: String,
  path: String
) -> [Finding] {
  let tree = Parser.parse(source: text)
  let checker = Checker(
    tree: tree,
    converter: SourceLocationConverter(
      fileName: path,
      tree: tree
    ),
    offLines: offLines(text)
  )
  checker.walk(tree)
  return checker.findings + logicInOffRegions(text)
}

/// Fixes one finding at a time and parses again, so nested calls never get overlapping edits.
func fixed(
  _ text: String,
  path: String
) -> String {
  var text = text
  for _ in 0..<500 {
    guard let finding = findings(
      in: text,
      path: path
    ).first(where: { !$0.edits.isEmpty }) else { break }
    var bytes = Array(text.utf8)
    for (range, replacement) in finding.edits.sorted(by: { $0.0.lowerBound > $1.0.lowerBound }) {
      bytes.replaceSubrange(
        range,
        with: Array(replacement.utf8)
      )
    }
    // The edits only move whitespace and add newlines between whole tokens: the text stays UTF-8.
    guard let edited = String(
      bytes: bytes,
      encoding: .utf8
    ) else { break }
    text = edited
  }
  return text
}

let arguments = CommandLine.arguments.dropFirst()
let isFixing = arguments.first == "--fix"
var total = 0
for path in arguments.filter({ $0 != "--fix" }).flatMap(swiftFiles) {
  // A file that can't be read as text isn't Swift this tool can check: it is skipped.
  guard let text = try? String(
    contentsOfFile: path,
    encoding: .utf8
  ) else { continue }
  if isFixing {
    let result = fixed(
      text,
      path: path
    )
    if result != text {
      do {
        try result.write(
          toFile: path,
          atomically: true,
          encoding: .utf8
        )
        print("fixed \(path)")
      } catch {
        print("\(path): cannot write the fix: \(error)")
        total += 1
      }
    }
    continue
  }
  for finding in findings(
    in: text,
    path: path
  ) {
    print("\(path):\(finding.line): \(finding.rule): \(finding.message)")
    total += 1
  }
}

exit(total == 0 ? 0 : 1)
