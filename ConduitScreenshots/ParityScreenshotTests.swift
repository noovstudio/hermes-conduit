//
//  ParityScreenshotTests.swift
//  ConduitScreenshots
//
//  Takes the screens named in scripts/parity/shots.json, each from a fresh
//  launch, so the Android app can be compared with this one state by state.
//  The steps are read at run time: changing them needs no new build.
//  .github/workflows/noov-parity.yml opens AppStoreScreenshotTests' helpers
//  to this subclass before it builds.
//

import XCTest

final class ParityScreenshotTests: AppStoreScreenshotTests {
    private struct Shot: Decodable {
        let name: String
        let steps: [[Step]]?
        let ios: [[Step]]?
        let text: String?
        let lang: String?
        let args: [String]?
    }

    private enum Step: Decodable {
        case text(String), number(Double)
        init(from decoder: Decoder) throws {
            let value = try decoder.singleValueContainer()
            if let number = try? value.decode(Double.self) { self = .number(number) } else { self = .text(try value.decode(String.self)) }
        }
        var string: String { if case .text(let value) = self { return value } else { return "" } }
        var double: Double { if case .number(let value) = self { return value } else { return 1 } }
    }

    /// What one shot picks is saved and would still be picked in the next one. A
    /// launch argument wins over the saved value, and over a tap too: a shot that
    /// picks a filter or opens Projects lists its own in "args".
    private static let fresh = ["-conduit.v2.sessionFilter", "all", "-conduit.sessionPresentation", "sessions"]
    private static let loading = ["Loading", "Opening conversation", "Synchronizing", "Checking agent activity", "Memuat", "Membuka percakapan"]

    func testParity() throws {
        let environment = ProcessInfo.processInfo.environment
        guard let path = environment["PARITY_SHOTS"], let out = environment["PARITY_OUT"] else {
            throw XCTSkip("PARITY_SHOTS is not set")
        }
        let only = environment["PARITY_ONLY"] ?? ""
        let shots = try JSONDecoder().decode([Shot].self, from: Data(contentsOf: URL(fileURLWithPath: path)))
        signInIfNeeded()
        openSessions()
        dismissFinishSetupCard()
        for shot in shots where only.isEmpty || only.split(separator: ",").contains(where: { shot.name.hasPrefix($0) }) {
            app.terminate()
            app.launchArguments = (shot.text == "large" ? ["-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryXXXL"] : [])
                + (shot.lang.map { ["-AppleLanguages", "(\($0))", "-AppleLocale", "id_ID"] } ?? [])
                + (shot.args ?? Self.fresh) + ["-conduit.v2.allProfilesChats.v1", "none"]
            app.launch()
            // An unsigned build can't use the keychain, so each launch starts signed out.
            signInIfNeeded()
            if shot.lang == nil { openSessions() }
            dismissFinishSetupCard()
            _ = loaded()
            var missed = ""
            for step in shot.ios ?? shot.steps ?? [] where missed.isEmpty {
                if !run(step) { missed = step.map(\.string).joined(separator: " ") }
            }
            if !loaded(), missed.isEmpty { missed = "still loading" }
            settle(1.5)
            let base = URL(fileURLWithPath: out).appendingPathComponent(shot.name + (missed.isEmpty ? "" : "-MISSED"))
            try XCUIScreen.main.screenshot().pngRepresentation.write(to: base.appendingPathExtension("png"))
            try (missed + "\n" + app.debugDescription).write(to: base.appendingPathExtension("txt"), atomically: true, encoding: .utf8)
            print("PARITY \(shot.name) \(missed.isEmpty ? "ok" : "missed: " + missed)")
        }
    }

    private func run(_ step: [Step]) -> Bool {
        let target = step.count > 1 ? step[1].string : ""
        switch step[0].string {
        case "sleep": settle(step[1].double)
        case "tap": return act(target) { $0.tap() }
        case "tapstart": return act(target, starts: true) { $0.tap() }
        case "taptext": return act(target, contains: true) { $0.tap() }
        case "hold": return act(target) { $0.press(forDuration: 1.2) }
        case "holdtext": return act(target, contains: true) { $0.press(forDuration: 1.2) }
        case "see": return act(target, contains: true) { _ in }
        case "wait": return find(target, starts: false, contains: true, timeout: 60) != nil
        case "scrollto":
            for _ in 0..<5 {
                if find(target, starts: true, contains: false, timeout: 3) != nil { return true }
                app.swipeUp()
            }
            return false
        case "swipe":
            if target == "up" { app.swipeUp() } else { app.swipeDown() }
            settle(1)
        case "dismiss":
            app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.95)).tap()
            settle(1)
        case "field":
            guard let field = (app.textViews.allElementsBoundByIndex + app.textFields.allElementsBoundByIndex).first(where: \.isHittable) else { return false }
            field.tap()
        case "type":
            guard app.keyboards.firstMatch.waitForExistence(timeout: 15) else { return false }
            app.typeText(target)
        default: return false
        }
        return true
    }

    /// Waits for what is on screen to finish loading; false when it hasn't after a minute.
    private func loaded() -> Bool {
        let words = Self.loading.map { NSPredicate(format: "label BEGINSWITH %@ OR value BEGINSWITH %@", $0, $0) }
        let query = app.descendants(matching: .any).matching(NSCompoundPredicate(orPredicateWithSubpredicates: words))
        let deadline = Date().addingTimeInterval(60)
        while query.allElementsBoundByIndex.contains(where: { $0.exists && $0.isHittable }) {
            if Date() > deadline { return false }
            Thread.sleep(forTimeInterval: 1)
        }
        return true
    }

    private func act(_ target: String, starts: Bool = false, contains: Bool = false, _ body: (XCUIElement) -> Void) -> Bool {
        // A chat's row is named by its whole title; the steps may hold its start.
        guard let element = find(target, starts: starts, contains: contains, timeout: 8)
            ?? find(target, starts: true, contains: false, timeout: 1) else { return false }
        body(element)
        settle(1)
        return true
    }

    private func find(_ target: String, starts: Bool, contains: Bool, timeout: TimeInterval) -> XCUIElement? {
        let format = contains ? "label CONTAINS[c] %@ OR value CONTAINS[c] %@"
            : starts ? "identifier == %@ OR label BEGINSWITH %@" : "identifier == %@ OR label == %@"
        let query = app.descendants(matching: .any).matching(NSPredicate(format: format, target, target))
        let deadline = Date().addingTimeInterval(timeout)
        repeat {
            if let hit = query.allElementsBoundByIndex.first(where: { $0.exists && $0.isHittable }) { return hit }
            Thread.sleep(forTimeInterval: 0.5)
        } while Date() < deadline
        return nil
    }
}
