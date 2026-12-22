import XCTest

/// The words and the address that Share sends. No app is opened.
final class LinkTests: XCTestCase {
    func testAddress() {
        XCTAssertEqual(
            SwimLink.place("wharfe-burnsall").absoluteString, "https://swimsignal.co.uk/spot/wharfe-burnsall/")
        XCTAssertEqual(
            SwimLink.place("wharfe-burnsall", day: "2026-12-23").absoluteString,
            "https://swimsignal.co.uk/spot/wharfe-burnsall/?day=2026-12-23")
        XCTAssertEqual(
            SwimLink.place("bw-ukj2310-11945", day: "2026-12-23", hour: "09").absoluteString,
            "https://swimsignal.co.uk/spot/bw-ukj2310-11945/?day=2026-12-23&hour=09")
    }

    private func words(level: String?, advice: Bool, copy: Bool = false) -> String {
        SwimLink.words(
            place: "Frensham Great Pond", day: "Wednesday 23 December", level: level, advice: advice,
            issued: "14:07, Tue 22 Dec", savedCopy: copy, link: SwimLink.place("bw-ukj2310-11945"))
    }

    func testAdviceIsSaidBeforeTheLevel() throws {
        let s = words(level: "low", advice: true)
        let a = try XCTUnwrap(s.range(of: "official advice is in place, read it first"))
        let l = try XCTUnwrap(s.range(of: "low risk from sewage spills"))
        XCTAssertLessThan(a.lowerBound, l.lowerBound)
        XCTAssertTrue(s.contains("Forecast issued 14:07, Tue 22 Dec."))
        XCTAssertTrue(s.hasSuffix("https://swimsignal.co.uk/spot/bw-ukj2310-11945/"))
    }

    func testNoForecastIsNeverNoRisk() {
        let s = words(level: nil, advice: false, copy: true)
        XCTAssertTrue(s.contains("no forecast was made"))
        XCTAssertFalse(s.contains("risk"))
        XCTAssertTrue(s.contains("not for deciding on a swim"))
    }
}
