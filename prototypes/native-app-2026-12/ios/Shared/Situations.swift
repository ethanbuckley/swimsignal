// Situations a release has to handle, made from the same real reading and worded as in ../app/scenes.js. The files are
// never altered: a situation edits a copy in memory. Chosen with `-scene stale`, or from the developer menu in My Waters.
import Foundation

enum Situation: String, CaseIterable, Identifiable {
    case live, warning, missing, stale, offline
    var id: String { rawValue }
    var title: String {
        switch self {
        case .live: "Today as it is"
        case .warning: "Official warning"
        case .missing: "Missing forecast"
        case .stale: "Old information"
        case .offline: "No signal"
        }
    }
    var says: String {
        switch self {
        case .live: "The forecast issued at 14:07 on 22 December."
        case .warning:
            "Frensham Great Pond, which has real council and Environment Agency advice, is your first water."
        case .missing: "Made up: Burnsall has no level from Thursday, no hourly weather and no gauge reading."
        case .stale: "Made up: 31 hours have passed and nothing newer has arrived."
        case .offline: "Made up: only what the phone has kept can be opened."
        }
    }
    static let warned = "bw-ukj2310-11945", gone = "wharfe-burnsall"
    /// The water a situation is about. It goes first in My Waters, and Today opens on it.
    var first: String? { self == .warning ? Self.warned : self == .missing ? Self.gone : nil }

    /// `past` is true when the forecast is hours old: here by the situation, or by the phone's own clock.
    func index(_ raw: FeedIndex, today: String, past: Bool) -> FeedIndex {
        var x = raw
        if past {
            x.dates = raw.dates.filter { $0 >= today }
            x.places = raw.places.map { old($0, today) }
        }
        if self == .missing {
            x.places = raw.places.map {
                guard $0.id == Self.gone else { return $0 }
                var p = $0
                p.days = p.days.enumerated().map { i, d in i < 2 ? d : DayLevel(date: d.date, level: nil) }
                p.river = nil
                p.was = nil
                return p
            }
        }
        return x
    }
    /// What was measured or reported more than a day ago is not carried over as now.
    private func old(_ h: Head, _ today: String) -> Head {
        var p = h
        p.days = p.days.filter { $0.date >= today }
        p.discharging = nil
        p.was = nil
        p.river = nil
        if p.water?.kind == "measured" { p.water = nil }
        return p
    }
    func hours(_ raw: MapHours) -> MapHours {
        guard self == .missing else { return raw }
        var h = raw
        h.places[Self.gone] = nil
        return h
    }

    func place(_ raw: Place, head: Head, today: String, issued: String, past: Bool, readAt: String) -> Place {
        var p = raw
        p.head = head
        if self == .missing && p.id == Self.gone {
            p.days = p.days.enumerated().map { i, d in
                i < 2
                    ? d
                    : PlaceDay(
                        date: d.date, head: "No forecast",
                        act: "Check again later, and look at the water before you get in.", level: nil,
                        why: ["The rain forecast for this day did not arrive, so no level was made."], clears: nil,
                        water: d.water)
            }
            p.hourly = nil
            p.gauge = nil
            p.briefing =
                p.briefing.filter { !["level", "level-past", "gust"].contains($0.id) } + [
                    Sentence(
                        id: "gap-level", text: "The river gauge has sent no reading since 03:15 today.",
                        relation: "unknown",
                        evidence: Evidence(source: "River level gauge", at: nil, what: "Made up for this example")),
                    Sentence(
                        id: "gap-wx", text: "The hourly weather forecast has not arrived.", relation: "unknown",
                        evidence: Evidence(
                            source: "Met Office 2 km forecast, from Open-Meteo", at: nil,
                            what: "Made up for this example")),
                ]
        }
        if past {
            // The feed wrote "tomorrow" on the day it was issued. When that day comes it is today.
            p.days = p.days.filter { $0.date >= today }.map {
                var d = $0
                if today > issued && d.date == today {
                    d.why = d.why.map { $0.replacingOccurrences(of: "tomorrow", with: "today") }
                }
                return d
            }
            p.gauge?.stale = true
            p.upstream = p.upstream?.map {
                Overflow(name: $0.name, company: $0.company, km: $0.km, status: "no current feed", mark: "unknown")
            }
            p.briefing =
                [
                    Sentence(
                        id: "old",
                        text:
                            "The gauge and overflow readings on this phone are \(today > issued ? "more than a day" : "hours") old, so they are not described as now.",
                        relation: "unknown",
                        evidence: Evidence(source: "This phone", at: readAt, what: "Last update received"))
                ] + p.briefing.filter { $0.id == "rain" }
        }
        return p
    }
}
