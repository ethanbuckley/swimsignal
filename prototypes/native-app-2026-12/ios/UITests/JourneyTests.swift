import XCTest

/// Walks the app by touch. Each screen must open, and the day's level may change only when the day does.
final class JourneyTests: XCTestCase {
    private let app = XCUIApplication()

    override func setUp() {
        continueAfterFailure = false
    }

    private func start(_ arguments: String...) {
        app.launchArguments = ["-frozen", "YES", "-kept", "test", "-fresh", "YES"] + arguments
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

    /// Words that can be touched where they are. The screens underneath stay in the tree, and the next swim card there
    /// gives tomorrow's level, which is high.
    private func inView(_ text: String) -> Bool {
        app.staticTexts.matching(identifier: text).allElementsBoundByIndex.contains { $0.isHittable }
    }

    /// The table of changes and watched swims, from the front page of My waters.
    private func openTable() {
        app.tabBars.buttons["My waters"].tap()
        let b = app.buttons["Changes and watched swims"]
        XCTAssertTrue(b.waitForExistence(timeout: 5))
        for _ in 0..<8 where !b.isHittable { app.swipeUp() }
        b.tap()
        XCTAssertTrue(app.staticTexts["Swims you are watching"].waitForExistence(timeout: 5))
    }

    /// The hour control's value, such as "Today 14:00. Rain none, wind 13 ...".
    private func hourValue(_ dial: XCUIElement) -> String { dial.value as? String ?? "" }

    func testTodayPagesAndBuoy() {
        start()
        XCTAssertTrue(has("Next five days").waitForExistence(timeout: 10))
        app.swipeLeft()
        let buoy = app.descendants(matching: .any)["Hour"].firstMatch
        XCTAssertTrue(buoy.waitForExistence(timeout: 5))
        let level = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'for all of '"))
            .firstMatch
        XCTAssertTrue(level.waitForExistence(timeout: 5))
        XCTAssertTrue(level.label.contains("today"))
        let first = level.label
        let start = hourValue(buoy)

        // Inside today, which has three hours left: the hour moves, the level does not.
        let from = buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.15, dy: 0.5))
        from.press(forDuration: 0.1, thenDragTo: buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.23, dy: 0.5)))
        XCTAssertNotEqual(hourValue(buoy), start)
        XCTAssertEqual(level.label, first)

        // Past midnight: the level is now for another day.
        let here = buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.23, dy: 0.5))
        here.press(forDuration: 0.1, thenDragTo: buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.8, dy: 0.5)))
        XCTAssertFalse(level.label.contains("today"))
        keep("today-buoy-tomorrow")

        // The date gives way when the level scrolls up to it.
        let date = app.staticTexts["Friday 25 December"]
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
        start("-place", "wharfe-burnsall")
        let dial = app.descendants(matching: .any)["Hour"].firstMatch
        XCTAssertTrue(dial.waitForExistence(timeout: 10))
        let scope = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'for all of '")).firstMatch
        XCTAssertTrue(scope.waitForExistence(timeout: 5))
        XCTAssertTrue(scope.label.hasPrefix("for all of today"))
        let start = hourValue(dial)

        // Two hours on is still today.
        let mid = dial.coordinate(withNormalizedOffset: CGVector(dx: 0.7, dy: 0.4))
        mid.press(
            forDuration: 0.05, thenDragTo: mid.withOffset(CGVector(dx: -32, dy: 0)), withVelocity: .slow,
            thenHoldForDuration: 0.3)
        XCTAssertNotEqual(hourValue(dial), start)
        XCTAssertTrue(hourValue(dial).hasPrefix("Today"))
        XCTAssertTrue(scope.label.hasPrefix("for all of today"))

        // A day tab moves the hour and the level together.
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Mon'")).firstMatch.tap()
        let monday = NSPredicate(format: "label BEGINSWITH 'for all of Monday'")
        expectation(for: monday, evaluatedWith: scope)
        waitForExpectations(timeout: 5)
        XCTAssertTrue(hourValue(dial).hasPrefix("Monday 12:00"), hourValue(dial))
        keep("place-monday")
        for i in 1...4 {
            app.swipeUp()
            keep("place-lower-\(i)")
        }
        app.buttons["Back"].tap()
        XCTAssertTrue(has("Next five days").waitForExistence(timeout: 5))
    }

    func testExploreWindAndPlan() {
        start()
        app.tabBars.buttons["Map"].tap()
        XCTAssertTrue(has("risk level").waitForExistence(timeout: 5))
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
        XCTAssertTrue(app.staticTexts["Saturday, 10:00"].waitForExistence(timeout: 5))
        app.sliders["Hour"].adjust(toNormalizedSliderPosition: 0.7)
        XCTAssertFalse(app.staticTexts["Saturday, 10:00"].exists)
        XCTAssertTrue(app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Saturday, '")).firstMatch.exists)
        app.tabBars.buttons["Journal"].tap()
        XCTAssertTrue(app.buttons["Log a swim"].waitForExistence(timeout: 5))
        openTable()
        keep("changes-and-watched")
    }

    /// One pass through the app without stops, for the recording.
    func testWalkthrough() {
        func at(_ x: Double, _ y: Double) -> XCUICoordinate {
            app.coordinate(withNormalizedOffset: CGVector(dx: x, dy: y))
        }
        start()
        XCTAssertTrue(has("Next five days").waitForExistence(timeout: 10))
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
        app.tabBars.buttons["Map"].tap()
        at(0.6, 0.55).press(forDuration: 0.05, thenDragTo: at(0.4, 0.45))
        app.pinch(withScale: 1.7, velocity: 1.5)
        app.buttons["Wind"].tap()
        app.sliders["Hour"].adjust(toNormalizedSliderPosition: 0.5)
        app.tabBars.buttons["Plan"].tap()
        app.sliders["Hour"].adjust(toNormalizedSliderPosition: 0.7)
        XCTAssertFalse(app.staticTexts["Saturday, 10:00"].exists)
    }

    /// A place opens at the day and hour the buoy was left on, from the photograph and from the button.
    func testPlaceOpensAtTheChosenHour() {
        start("-water", "wharfe-burnsall")
        let buoy = app.descendants(matching: .any)["Hour"].firstMatch
        XCTAssertTrue(buoy.waitForExistence(timeout: 10))
        buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.15, dy: 0.5)).press(
            forDuration: 0.1, thenDragTo: buoy.coordinate(withNormalizedOffset: CGVector(dx: 0.78, dy: 0.5)))
        let hour = hourValue(buoy)
        XCTAssertTrue(has("for all of Saturday").exists)

        app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.25)).tap()
        XCTAssertTrue(app.buttons["Back"].waitForExistence(timeout: 5))
        let dial = app.descendants(matching: .any).matching(
            NSPredicate(format: "label == 'Hour' AND value BEGINSWITH %@", "Saturday \(hour)")
        ).firstMatch
        XCTAssertTrue(dial.waitForExistence(timeout: 3), "the photograph lost \(hour)")
        keep("place-from-buoy")
        app.buttons["Back"].tap()
        let button = app.buttons["Hour by hour at Burnsall"]
        for _ in 0..<4 where !button.isHittable { app.swipeUp() }
        button.tap()
        XCTAssertTrue(app.buttons["Back"].waitForExistence(timeout: 5))
        XCTAssertTrue(dial.waitForExistence(timeout: 3), "the button lost \(hour)")
    }

    // MARK: Situations

    /// Official advice stands above the level on the water's page, in My waters and on the place.
    func testWarning() {
        start("-scene", "warning")
        let line = has("Waverley Borough Council notice (blue green algae). Read it first.")
        XCTAssertTrue(line.waitForExistence(timeout: 10))
        let level = has("SwimSignal's own level: low risk")
        XCTAssertTrue(level.exists)
        XCTAssertTrue(level.label.hasPrefix("Official advice"), level.label)
        XCTAssertLessThan(line.frame.minY, level.frame.minY)
        app.swipeRight()
        XCTAssertTrue(
            has("Frensham Great Pond: official advice is in place. Read it first.").waitForExistence(timeout: 5))

        openTable()
        let row = has("Frensham Great Pond: official advice is in place. Read it first.")
        XCTAssertTrue(row.waitForExistence(timeout: 5))
        let low = app.descendants(matching: .any)["Today, low"].firstMatch
        XCTAssertTrue(low.exists)
        XCTAssertLessThan(row.frame.minY, low.frame.minY)
        row.tap()
        let advice = has("Follow this advice first.")
        XCTAssertTrue(advice.waitForExistence(timeout: 5))
        let risk = app.staticTexts["Low risk"].firstMatch
        XCTAssertTrue(risk.exists)
        XCTAssertLessThan(advice.frame.minY, risk.frame.minY)
        keep("warning-place")
    }

    /// A day without a level says so. It is never filled in, and never low.
    func testMissing() {
        start("-scene", "missing")
        XCTAssertTrue(has("The hourly weather forecast has not arrived.").waitForExistence(timeout: 10))
        XCTAssertTrue(has("The river gauge has sent no reading since 03:15 today.").exists)
        app.swipeRight()
        openTable()
        for day in ["Sunday", "Monday", "Tuesday"] {
            // The table's own cells. The next page of My waters waits off screen behind it, with a day button of the same words.
            XCTAssertEqual(app.otherElements.matching(identifier: "\(day), no forecast").count, 1, day)
        }
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Burnsall'")).firstMatch.tap()
        XCTAssertTrue(app.buttons["Back"].waitForExistence(timeout: 5))
        for day in ["Sun", "Mon", "Tue"] {
            app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", day + " ")).firstMatch.tap()
            XCTAssertTrue(app.staticTexts["No forecast"].waitForExistence(timeout: 3), day)
            XCTAssertTrue(app.staticTexts["No level was made for this day."].exists, day)
            XCTAssertTrue(has("did not arrive, so no level was made.").exists, day)
            XCTAssertFalse(inView("High risk"), day)
        }
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Sat '")).firstMatch.tap()
        XCTAssertTrue(app.staticTexts["High risk"].waitForExistence(timeout: 3))
        XCTAssertTrue(inView("High risk"))
    }

    /// Chosen from the menu. Every screen says how old the forecast is, and the days that have passed are gone.
    func testStaleFromTheMenu() {
        start("-tab", "waters")
        XCTAssertTrue(app.buttons["Developer settings"].waitForExistence(timeout: 10))
        XCTAssertFalse(has("hours old").exists)
        app.buttons["Developer settings"].tap()
        let choice = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Old information'")).firstMatch
        XCTAssertTrue(choice.waitForExistence(timeout: 5))
        keep("developer-menu")
        choice.tap()
        let old = has("This forecast is 31 hours old. Nothing newer has reached the phone.")
        XCTAssertTrue(old.waitForExistence(timeout: 5))
        XCTAssertTrue(app.staticTexts["Sunday 27 December"].exists)
        XCTAssertFalse(has("same time yesterday").exists)
        XCTAssertFalse(has("reported discharging").exists)
        for tab in ["Map", "Plan", "Journal", "My waters"] {
            app.tabBars.buttons[tab].tap()
            XCTAssertTrue(old.waitForExistence(timeout: 5), tab)
        }
        openTable()
        XCTAssertFalse(app.staticTexts["25"].exists)
        XCTAssertTrue(app.staticTexts["28"].exists)
        XCTAssertTrue(app.staticTexts["Not known. No newer forecast has arrived to compare with."].exists)
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Burnsall'")).firstMatch.tap()
        XCTAssertTrue(app.buttons["Back"].waitForExistence(timeout: 5))
        XCTAssertTrue(old.exists)
        XCTAssertFalse(app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Fri'")).firstMatch.exists)
        XCTAssertTrue(has("are more than a day old, so they are not described as now.").exists)
        app.buttons["Back"].tap()

        // Back to the reading as it is.
        openTable()
        app.buttons["Developer settings"].tap()
        // The table goes and the menu rises in its place, so wait for the menu as above.
        let back = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Today as it is'")).firstMatch
        XCTAssertTrue(back.waitForExistence(timeout: 5))
        back.tap()
        XCTAssertTrue(app.staticTexts["Friday 25 December"].waitForExistence(timeout: 5))
        XCTAssertFalse(old.exists)
    }

    /// Saved waters open. Another place says why it cannot.
    func testOffline() {
        start("-scene", "offline", "-tab", "explore")
        let none = has("No signal. Showing the forecast issued 20:31, Fri 25 Dec.")
        XCTAssertTrue(none.waitForExistence(timeout: 10))
        let field = app.textFields.firstMatch
        field.tap()
        field.typeText("Dovedale")
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Dovedale'")).firstMatch.tap()
        let card = app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Dovedale'")).firstMatch
        XCTAssertTrue(card.waitForExistence(timeout: 5))
        card.tap()
        let alert = app.alerts["No signal"]
        XCTAssertTrue(alert.waitForExistence(timeout: 5))
        XCTAssertTrue(has("This place was not saved for use offline.").exists)
        keep("offline-refused")
        alert.buttons["OK"].tap()
        XCTAssertFalse(app.buttons["Back"].exists)
        openTable()
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Burnsall'")).firstMatch.tap()
        XCTAssertTrue(app.buttons["Back"].waitForExistence(timeout: 5))
        XCTAssertTrue(has("for all of today").exists)
        XCTAssertTrue(none.exists)
    }
}
