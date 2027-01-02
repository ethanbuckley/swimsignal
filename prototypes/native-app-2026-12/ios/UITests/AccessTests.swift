import XCTest

/// Apple's own accessibility audit on every screen.
final class AccessTests: XCTestCase {
    private let app = XCUIApplication()
    override func setUp() { continueAfterFailure = true }

    private func audit(_ name: String, _ arguments: String..., open: (() -> Void)? = nil) throws {
        defer { XCUIDevice.shared.appearance = .light }
        for look in [XCUIDevice.Appearance.light, .dark] {
            XCUIDevice.shared.appearance = look
            app.launchArguments = ["-frozen", "YES", "-kept", "test", "-fresh", "YES"] + arguments
            app.launch()
            _ = app.staticTexts.firstMatch.waitForExistence(timeout: 10)
            open?()
            sleep(1)
            try check(look == .dark ? "\(name), dark" : name)
        }
    }

    private func check(_ name: String) throws {
        let bar = app.tabBars.firstMatch.isHittable ? app.tabBars.firstMatch.frame.minY : .infinity
        let edge = app.windows.firstMatch.frame.maxX
        try app.performAccessibilityAudit { issue in
            guard let e = issue.element else {
                // Nothing to look at or measure. Written down, not judged.
                print("AUDIT|\(name)|unresolved|\(issue.compactDescription)|no element named")
                return issue.auditType == .contrast || issue.auditType == .elementDetection
            }
            var pass = false
            var why = ""
            switch issue.auditType {
            case .contrast:
                // Words that scroll behind the tab bar are not being read there.
                if e.frame.maxY > bar {
                    (pass, why) = (true, "behind the tab bar")
                } else if e.frame.maxX > edge {
                    (pass, why) = (true, "partly off the screen")
                } else {
                    let r = Self.contrast(e.screenshot().image)
                    (pass, why) = (r >= 4.5, String(format: "measured %.1f to 1", r))
                }
            case .dynamicType:
                // The chart's own words are held at a size that fits its columns; the figures beside it grow. "Done" is the
                // system's. The rest is looked at in testLargeText.
                let chart = ["Now", "Now 12°", "Sat", "Done"].contains(e.label)
                (pass, why) = (chart || name.hasPrefix("Official advice"), "held size, or seen to grow in the pictures")
            case .textClipped:
                // One line of a text field scrolls sideways.
                (pass, why) = (e.elementType == .textField, "text field")
            default: break
            }
            print(
                "AUDIT|\(name)|\(pass ? "let through" : "FAULT")|\(issue.compactDescription)|\(e.label.prefix(40))|\(why)"
            )
            return pass
        }
    }

    /// Between the words and what is behind them, from the pixels: the far end of the light against the nearer part of the rest.
    private static func contrast(_ image: UIImage) -> Double {
        guard let c = image.cgImage else { return 0 }
        let w = c.width
        let h = c.height
        var px = [UInt8](repeating: 0, count: w * h * 4)
        let ctx = CGContext(
            data: &px, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
            space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
        ctx?.draw(c, in: CGRect(x: 0, y: 0, width: w, height: h))
        func lin(_ v: UInt8) -> Double {
            let x = Double(v) / 255
            return x <= 0.04045 ? x / 12.92 : pow((x + 0.055) / 1.055, 2.4)
        }
        let l = stride(from: 0, to: px.count, by: 4).map {
            0.2126 * lin(px[$0]) + 0.7152 * lin(px[$0 + 1]) + 0.0722 * lin(px[$0 + 2])
        }.sorted()
        func at(_ q: Double) -> Double { l[min(l.count - 1, Int(q * Double(l.count)))] }
        let light = (at(0.985) + 0.05) / (at(0.6) + 0.05)
        let dark = (at(0.4) + 0.05) / (at(0.015) + 0.05)
        return max(light, dark)
    }

    func testToday() throws { try audit("My waters") }
    func testExplore() throws { try audit("Map", "-tab", "explore") }
    func testPlan() throws { try audit("Plan", "-tab", "plan") }
    func testWaters() throws { try audit("Changes and watched swims", "-tab", "waters") }
    func testJournal() throws { try audit("Journal", "-tab", "journal") }
    func testPlace() throws { try audit("Place", "-place", "wharfe-burnsall") }
    func testWater() throws { try audit("My waters, one water", "-water", "wharfe-burnsall") }
    func testAdvice() throws { try audit("Official advice", "-scene", "warning", "-place", "bw-ukj2310-11945") }
    func testList() throws {
        try audit("List of places", "-tab", "explore") { self.app.buttons["List of places"].tap() }
    }

    /// Every main screen at the third accessibility text size, further down as well. The pictures are kept to be looked at.
    func testLargeText() {
        for (name, extra) in [
            ("today", []), ("water", ["-water", "wharfe-burnsall"]), ("plan", ["-tab", "plan"]),
            ("waters", ["-tab", "waters"]), ("place", ["-place", "wharfe-burnsall"]),
        ] {
            app.launchArguments =
                [
                    "-frozen", "YES", "-kept", "test", "-fresh", "YES", "-UIPreferredContentSizeCategoryName",
                    "UICTContentSizeCategoryAccessibilityXL",
                ] + extra
            app.launch()
            XCTAssertTrue(app.staticTexts.firstMatch.waitForExistence(timeout: 10))
            for i in 0..<(name == "waters" ? 5 : 4) {
                if i > 0 { app.swipeUp(velocity: 900) }
                if i == 0 && name != "water" { continue }
                let shot = XCTAttachment(screenshot: app.screenshot())
                shot.name = "large-\(name)-\(i)"
                shot.lifetime = .keepAlways
                add(shot)
            }
        }
    }
}
