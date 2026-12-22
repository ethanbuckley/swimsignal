// What Share sends. Foundation only, so the unit tests can read it without the app.
import Foundation

enum SwimLink {
    /// A place on the website. The site reads `day` and `hour` from the address (its preview/model.js). The day of the
    /// forecast in hand needs neither.
    static func place(_ id: String, day: String? = nil, hour: String? = nil) -> URL {
        var c = URLComponents()
        c.scheme = "https"
        c.host = "swimsignal.co.uk"
        c.path = "/spot/\(id)/"
        let q = [day.map { URLQueryItem(name: "day", value: $0) }, hour.map { URLQueryItem(name: "hour", value: $0) }]
            .compactMap { $0 }
        if !q.isEmpty { c.queryItems = q }
        return c.url!
    }
    /// Official advice is said before the level.
    static func words(
        place: String, day: String, level: String?, advice: Bool, issued: String, savedCopy: Bool, link: URL
    ) -> String {
        let risk = level.map { "\($0) risk from sewage spills" } ?? "no forecast was made"
        return [
            advice
                ? "\(place): official advice is in place, read it first. SwimSignal's forecast for \(day): \(risk)."
                : "\(place), \(day): \(risk).",
            "Forecast issued \(issued).", savedCopy ? "This is from a saved copy, not for deciding on a swim." : nil,
            link.absoluteString,
        ].compactMap { $0 }.joined(separator: " ")
    }
}
