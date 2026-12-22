import XCTest

/// Walks the app by touch. Each screen must open, and the day's level may change only when the day does.
final class JourneyTests: XCTestCase {
    private let app = XCUIApplication()

    override func setUp() {
        continueAfterFailure = false
        app.launch()
    }

    private func has(_ text: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
    }

    private func keep(_ name: String) {
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = name
        shot.lifetime = .keepAlways
        add(shot)
    }

    /// The hour control's value, such as "Today 14:00. Rain none, wind 13 ...".
    private func hourValue(_ dial: XCUIElement) -> String { dial.value as? String ?? "" }

    func testTodayPagesAndBuoy() {
        XCTAssertTrue(has("Good ").waitForExistence(timeout: 10))
        app.swipeLeft()
        let buoy = app.descendants(matching: .any)["Hour"].firstMatch
        XCTAssertTrue(buoy.waitForExistence(timeout: 5))
        let level = app.staticTexts.matching(NSPredicate(format: "label CONTAINS 'from sewage spills, all '"))
            .firstMatch
        XCTAssertTrue(level.waitForExistence(timeout: 5))
        XCTAssertTrue(level.label.contains("all today"))
        let first = level.label
        let start = hourValue(buoy)

        // Inside today: the hour moves, the level does not.
        let from = buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.15, dy: 0.5))
        from.press(forDuration: 0.1, thenDragTo: buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.3, dy: 0.5)))
        XCTAssertNotEqual(hourValue(buoy), start)
        XCTAssertEqual(level.label, first)

        // Past midnight: the level is now for another day.
        let here = buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.3, dy: 0.5))
        here.press(forDuration: 0.1, thenDragTo: buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.8, dy: 0.5)))
        XCTAssertFalse(level.label.contains("all today"))
        keep("today-buoy-tomorrow")

        // The date gives way when the level scrolls up to it.
        let date = app.staticTexts["Tuesday 22 December"]
        XCTAssertTrue(date.exists)
        app.swipeUp()
        XCTAssertTrue(date.waitForNonExistence(timeout: 3))
        keep("today-lower")
        app.swipeDown()
        XCTAssertTrue(date.waitForExistence(timeout: 3))
        app.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.25)).press(
            forDuration: 0.05, thenDragTo: app.coordinate(withNormalizedOffset: CGVector(dx: 0.1, dy: 0.25)))
        XCTAssertTrue(app.staticTexts["Millerground Landing"].firstMatch.waitForExistence(timeout: 5))
    }

    func testPlaceDial() {
        app.terminate()
        app.launchArguments = ["-place", "wharfe-burnsall"]
        app.launch()
        let dial = app.descendants(matching: .any)["Hour"].firstMatch
        XCTAssertTrue(dial.waitForExistence(timeout: 10))
        let scope = app.staticTexts.matching(NSPredicate(format: "label CONTAINS 'from sewage spills'")).firstMatch
        XCTAssertTrue(scope.waitForExistence(timeout: 5))
        XCTAssertTrue(scope.label.hasPrefix("all today"))
        let start = hourValue(dial)

        // Three hours on is still today.
        let mid = dial.coordinate(withNormalizedOffset: CGVector(dx: 0.7, dy: 0.4))
        mid.press(
            forDuration: 0.05, thenDragTo: mid.withOffset(CGVector(dx: -55, dy: 0)), withVelocity: .slow,
            thenHoldForDuration: 0.3)
        XCTAssertNotEqual(hourValue(dial), start)
        XCTAssertTrue(hourValue(dial).hasPrefix("Today"))
        XCTAssertTrue(scope.label.hasPrefix("all today"))

        // A day tab moves the hour and the level together.
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Fri'")).firstMatch.tap()
        let friday = NSPredicate(format: "label BEGINSWITH 'all Friday'")
        expectation(for: friday, evaluatedWith: scope)
        waitForExpectations(timeout: 5)
        XCTAssertTrue(hourValue(dial).hasPrefix("Friday 12:00"), hourValue(dial))
        keep("place-friday")
        for i in 1...4 {
            app.swipeUp()
            keep("place-lower-\(i)")
        }
        app.buttons["Back"].tap()
        XCTAssertTrue(has("Good ").waitForExistence(timeout: 5))
    }

    func testExploreWindAndPlan() {
        app.tabBars.buttons["Explore"].tap()
        XCTAssertTrue(has("sewage spill risk").waitForExistence(timeout: 5))
        let a = app.coordinate(withNormalizedOffset: CGVector(dx: 0.6, dy: 0.55))
        a.press(forDuration: 0.05, thenDragTo: app.coordinate(withNormalizedOffset: CGVector(dx: 0.4, dy: 0.4)))
        app.pinch(withScale: 2, velocity: 2)
        keep("explore-pinched")
        app.buttons["Wind"].tap()
        XCTAssertTrue(
            app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Now, '")).firstMatch.waitForExistence(
                timeout: 5))
        app.sliders["Hour"].adjust(toNormalizedSliderPosition: 0.5)
        XCTAssertFalse(app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Now, '")).firstMatch.exists)
        keep("explore-wind-later")

        app.tabBars.buttons["Plan"].tap()
        XCTAssertTrue(app.staticTexts["Wednesday, 10:00"].waitForExistence(timeout: 5))
        app.sliders["Hour"].adjust(toNormalizedSliderPosition: 0.7)
        XCTAssertFalse(app.staticTexts["Wednesday, 10:00"].exists)
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Wednesday, '")).firstMatch.exists)
        app.tabBars.buttons["My Waters"].tap()
        XCTAssertTrue(app.staticTexts["Swims you are watching"].waitForExistence(timeout: 5))
        app.tabBars.buttons["Journal"].tap()
        XCTAssertTrue(app.buttons["Log a swim"].waitForExistence(timeout: 5))
    }

    /// One pass through the app without stops, for the recording.
    func testWalkthrough() {
        func at(_ x: Double, _ y: Double) -> XCUICoordinate {
            app.coordinate(withNormalizedOffset: CGVector(dx: x, dy: y))
        }
        XCTAssertTrue(has("Good ").waitForExistence(timeout: 10))
        app.swipeLeft()
        let buoy = app.descendants(matching: .any)["Hour"].firstMatch
        XCTAssertTrue(buoy.waitForExistence(timeout: 5))
        buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.15, dy: 0.5)).press(
            forDuration: 0.05, thenDragTo: buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.8, dy: 0.5)),
            withVelocity: 180, thenHoldForDuration: 0.3)
        at(0.5, 0.25).tap()
        let dial = app.buttons["Back"]
        XCTAssertTrue(dial.waitForExistence(timeout: 5))
        at(0.8, 0.7).press(
            forDuration: 0.05, thenDragTo: at(0.1, 0.7), withVelocity: 300, thenHoldForDuration: 0.2)
        dial.tap()
        app.tabBars.buttons["Explore"].tap()
        at(0.6, 0.55).press(forDuration: 0.05, thenDragTo: at(0.4, 0.45))
        app.pinch(withScale: 1.7, velocity: 1.5)
        app.buttons["Wind"].tap()
        app.sliders["Hour"].adjust(toNormalizedSliderPosition: 0.5)
        app.tabBars.buttons["Plan"].tap()
        app.sliders["Hour"].adjust(toNormalizedSliderPosition: 0.7)
        XCTAssertFalse(app.staticTexts["Wednesday, 10:00"].exists)
    }
}
