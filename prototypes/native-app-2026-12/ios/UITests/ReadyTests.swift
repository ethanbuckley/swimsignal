import XCTest

/// What has to hold before the app is tried on a person's own phone.
final class ReadyTests: XCTestCase {
    private let app = XCUIApplication()

    override func setUp() { continueAfterFailure = false }

    private func start(_ arguments: String..., frozen: Bool = true, fresh: Bool = true) {
        app.launchArguments =
            (frozen ? ["-frozen", "YES"] : []) + ["-kept", "test"] + (fresh ? ["-fresh", "YES"] : []) + arguments
        app.launch()
    }
    private func has(_ text: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
    }
    private func button(_ start: String) -> XCUIElement {
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", start)).firstMatch
    }
    private func onScreen(_ e: XCUIElement, file: StaticString = #filePath, line: UInt = #line) {
        XCTAssertTrue(e.waitForExistence(timeout: 5), file: file, line: line)
        let f = e.frame
        let w = app.windows.firstMatch.frame
        // The last 34 points belong to the bar at the bottom of the phone.
        XCTAssertTrue(e.isHittable, file: file, line: line)
        XCTAssertGreaterThanOrEqual(f.minY, 0, file: file, line: line)
        XCTAssertLessThanOrEqual(
            f.maxY, w.maxY - 34, "\(e.label) ends at \(f.maxY) of \(w.maxY)", file: file, line: line)
    }

    func testNoPermissionIsAskedFor() {
        let system = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        func none(_ at: String) {
            XCTAssertFalse(system.alerts.firstMatch.waitForExistence(timeout: 2), at)
            XCTAssertFalse(app.alerts.firstMatch.exists, at)
        }
        start()
        XCTAssertTrue(has("Next five days").waitForExistence(timeout: 10))
        none("launch")
        app.tabBars.buttons["Map"].tap()
        none("Map")
        app.tabBars.buttons["Plan"].tap()
        none("Plan")
    }

    func testSearchThenLevelOnTheFirstScreen() {
        start("-tab", "explore")
        let field = app.textFields.firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 10))
        field.tap()
        field.typeText("Burnsall")
        XCTAssertTrue(button("Burnsall").waitForExistence(timeout: 5))
        button("Burnsall").tap()
        XCTAssertTrue(button("Burnsall").waitForExistence(timeout: 5))
        button("Burnsall").tap()
        XCTAssertTrue(app.buttons["Back"].waitForExistence(timeout: 5))
        onScreen(app.staticTexts["Moderate risk"].firstMatch)
        onScreen(app.staticTexts["for all of today"].firstMatch)
        onScreen(app.staticTexts["Forecast issued 20:31, Fri 25 Dec"].firstMatch)
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = "place-first-screen"
        shot.lifetime = .keepAlways
        add(shot)
    }

    func testTomorrowAtNine() {
        start("-place", "wharfe-burnsall")
        let dial = app.descendants(matching: .any)["Hour"].firstMatch
        XCTAssertTrue(dial.waitForExistence(timeout: 10))
        button("Sat 26").tap()
        XCTAssertTrue(has("for all of Saturday").waitForExistence(timeout: 5))
        // From noon back to nine: three hours of 15 points each, by touch, then to the exact hour if it ran on.
        let mid = dial.coordinate(withNormalizedOffset: CGVector(dx: 0.3, dy: 0.4))
        mid.press(
            forDuration: 0.05, thenDragTo: mid.withOffset(CGVector(dx: 55, dy: 0)), withVelocity: .slow,
            thenHoldForDuration: 0.3)
        func value() -> String { dial.value as? String ?? "" }
        for _ in 0..<8 where !value().hasPrefix("Saturday 09:00") {
            let now = Int(value().split(separator: " ")[1].prefix(2)) ?? 12
            let c = dial.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.4))
            let by = Double(now - 9) * 15 + (now > 9 ? 10 : -10)
            c.press(
                forDuration: 0.05, thenDragTo: c.withOffset(CGVector(dx: by, dy: 0)), withVelocity: .slow,
                thenHoldForDuration: 0.3)
        }
        XCTAssertTrue(value().hasPrefix("Saturday 09:00. Rain"), value())
        XCTAssertTrue(value().contains("high risk for the day"), value())
        XCTAssertTrue(has("for all of Saturday").exists)
    }

    func testKeptThroughARestart() {
        start("-place", "dove-dovedale")
        XCTAssertTrue(app.buttons["Save to My Waters"].waitForExistence(timeout: 10))
        app.buttons["Save to My Waters"].tap()
        XCTAssertTrue(app.buttons["Remove from My Waters"].waitForExistence(timeout: 3))
        for _ in 0..<4 where !app.buttons["Watch this swim"].isHittable { app.swipeUp() }
        app.buttons["Watch this swim"].tap()
        XCTAssertTrue(app.buttons["Watching"].waitForExistence(timeout: 3))
        app.buttons["Back"].tap()
        app.tabBars.buttons["Journal"].tap()
        XCTAssertTrue(has("These are example swims").exists)
        app.buttons["Log a swim"].tap()
        XCTAssertTrue(app.buttons["Save"].waitForExistence(timeout: 5))
        app.buttons["Save"].tap()
        XCTAssertTrue(has("These are example swims").waitForNonExistence(timeout: 5))
        XCUIDevice.shared.press(.home)
        app.terminate()

        start("-tab", "waters", fresh: false)
        XCTAssertTrue(button("Dovedale stepping stones").waitForExistence(timeout: 10))
        for _ in 0..<3 where !has("Today at 20:00").exists { app.swipeUp() }
        XCTAssertFalse(has("None yet. Open a place").exists)
        app.terminate()

        start("-tab", "journal", fresh: false)
        XCTAssertTrue(has("10 min").waitForExistence(timeout: 5))
        XCTAssertFalse(has("These are example swims").exists)
    }

    func testShareOpensAndCopies() {
        start("-place", "wharfe-burnsall", "-day", "1", "-hour", "9")
        XCTAssertTrue(app.buttons["Back"].waitForExistence(timeout: 10))
        for _ in 0..<4 where !app.buttons["Share"].isHittable { app.swipeUp() }
        app.buttons["Share"].tap()
        let copy = has("Copy")
        XCTAssertTrue(copy.waitForExistence(timeout: 8))
        copy.tap()
        XCTAssertTrue(copy.waitForNonExistence(timeout: 5))
    }

    /// With the clock running the copy is old one day after it was made, and every screen has to say so.
    func testSavedCopyIsSaidOnceItIsADayOld() throws {
        let issued = try XCTUnwrap(ISO8601DateFormatter().date(from: "2026-12-25T20:31:18Z"))
        let old = Date.now.timeIntervalSince(issued) > 24 * 3600
        start(frozen: false)
        let copy = has("This is a saved copy from 20:31, Fri 25 Dec. It is not for deciding on a swim.")
        XCTAssertTrue(has("Forecast issued 20:31, Fri 25 Dec").waitForExistence(timeout: 10))
        XCTAssertEqual(copy.exists, old)
        for tab in ["Map", "Plan", "My waters", "Journal"] {
            app.tabBars.buttons[tab].tap()
            XCTAssertEqual(copy.waitForExistence(timeout: 2), old, tab)
        }
        app.terminate()
        // The same with a clock set forward.
        start("-hoursOn", "60", frozen: false)
        XCTAssertTrue(copy.waitForExistence(timeout: 10))
        for tab in ["Map", "Plan", "My waters", "Journal"] {
            app.tabBars.buttons[tab].tap()
            XCTAssertTrue(copy.waitForExistence(timeout: 5), tab)
        }
        app.terminate()
        // After the last day of the forecast there is no day of its own left to show.
        start("-hoursOn", "400", "-place", "wharfe-burnsall", frozen: false)
        XCTAssertTrue(has("In it, today means Friday 25 December.").waitForExistence(timeout: 10))
    }

    func testAdviceComesFirst() {
        start("-scene", "warning", "-widgets", "YES")
        XCTAssertTrue(app.staticTexts["Official advice"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["Official advice is in place. Read it first."].exists)
        XCTAssertTrue(app.staticTexts["Official advice. Read it first."].exists)
        app.terminate()
        start("-tab", "explore")
        XCTAssertTrue(app.buttons["List of places"].waitForExistence(timeout: 10))
        // The map's own mark for it is in the legend beside the levels.
        XCTAssertTrue(app.staticTexts["No level"].exists)
        XCTAssertTrue(app.staticTexts["Official advice"].exists)
        app.buttons["List of places"].tap()
        let field = app.searchFields.firstMatch
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.tap()
        field.typeText("Frensham")
        let row = button("Frensham Great Pond")
        XCTAssertTrue(row.waitForExistence(timeout: 5))
        XCTAssertTrue(row.label.contains("Official advice"), row.label)
        XCTAssertFalse(row.label.contains("Low"), row.label)
    }

    func testFirstOpeningSaysWhatTheForecastIsNotAndLetsAWaterBeChosen() {
        start("-welcome", "YES")
        let said = app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'does not tell you that a swim is safe'"))
        XCTAssertTrue(said.firstMatch.waitForExistence(timeout: 10))
        app.buttons["Done"].tap()
        XCTAssertTrue(said.firstMatch.waitForNonExistence(timeout: 5))
    }
}
