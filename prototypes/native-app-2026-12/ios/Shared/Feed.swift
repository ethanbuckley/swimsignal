// The app feed (feed/FEED.md), decoded as it is. Nothing here decides a level or writes a sentence about the water.
import SwiftUI

struct FeedIndex: Decodable {
    let schema, version, issued_at, read_at: String
    var dates: [String]
    var places: [Head]
}
struct DayLevel: Decodable, Hashable {
    let date: String
    let level: Level?
}
enum Level: String, Decodable, CaseIterable {
    case low, moderate, high
    case veryHigh = "very high"
    var word: String { rawValue.prefix(1).uppercased() + rawValue.dropFirst() }
    var short: String { self == .veryHigh ? "V. high" : self == .moderate ? "Mod." : word }
    private var n: Int { Level.allCases.firstIndex(of: self)! }
    var depth: Double {
        let d: [Double] = [0.24, 0.48, 0.74, 1]
        return d[n]
    }
    /// One explanation, word for word, wherever a level needs one.
    static let said =
        "Each level is for a whole day. It comes from the sewage spill forecast. A water’s rating, algae, a recent test or a spill reported today can raise it."
    /// On water, and on the bank at night, the light set; on a pale bank the dark set.
    func ink(_ onDark: Bool) -> Color {
        let c: [UInt32] = onDark ? [0x8be3ac, 0xffd166, 0xffab84, 0xffa09c] : [0x1b6c3c, 0x7a5200, 0xa53f0f, 0xa12322]
        return Color(hex: c[n])
    }
    func fill(_ onDark: Bool) -> Color {
        let c: [UInt32] = onDark ? [0x4fcb82, 0xf2bb37, 0xf58352, 0xef5f5b] : [0x2f9e5f, 0xd8980a, 0xe2622b, 0xc2302f]
        return Color(hex: c[n])
    }
}
struct WaterTemp: Decodable, Hashable {
    let c: Double
    let kind: String
    let at: String?
    let within: Double?
}
struct River: Decodable, Hashable {
    let m: Double
    let change_24h_mm: Double?
    let band: String?
}
struct Official: Decodable, Hashable {
    let restricts: Bool?
    let brief: String?
}
struct Head: Decodable, Identifiable, Hashable {
    let id, title, full, water_kind: String
    let sub, area, every_day, photo: String?
    let lat, lon: Double
    let official: Official?
    var was: String?
    var days: [DayLevel]
    var water: WaterTemp?
    var river: River?
    var discharging: Int?
    /// Official advice comes before SwimSignal's level wherever one phrase stands for a place.
    func phrase(_ i: Int) -> String {
        official != nil
            ? "Official advice"
            : every_day != nil ? "No daily level" : days[i].level.map { "\($0.word) risk" } ?? "No forecast"
    }
    func ink(_ i: Int, _ onDark: Bool) -> Color {
        official != nil
            ? Level.veryHigh.ink(onDark)
            : days[i].level?.ink(onDark) ?? (onDark ? Color(hex: 0xb9d1d3) : Color(hex: 0x4a5a61))
    }
}
struct Evidence: Decodable {
    let source: String
    let at, what: String?
}
struct Sentence: Decodable, Identifiable {
    let id, text, relation: String
    let evidence: Evidence
}
struct PlaceDay: Decodable {
    let date, head, act: String
    let level: Level?
    var why: [String]
    let clears: String?
    let water: WaterTemp?
}
struct Gauge: Decodable {
    struct Ahead: Decodable {
        let day: String
        let m: Double
    }
    struct Series: Decodable {
        let end: String
        let mm: [Double?]
    }
    let station, at, water: String
    let m, km: Double
    var stale: Bool
    let ahead: [Ahead]?
    let series: Series?
    let change_24h_mm: Double?
}
struct Hourly: Decodable {
    struct Light: Decodable { let date, sunrise, sunset, first, last: String }
    let start: String
    let light: [Light]
    let wind, gust, from, rain, air, cloud: [Double?]
}
struct RainDay: Decodable {
    let date: String
    let fallen, ahead: Double?
}
struct Rain: Decodable { let days: [RainDay] }
struct Overflow: Decodable {
    let name: String?
    let company: String
    let km: Double
    let status, mark: String
}
struct Advice: Decodable {
    struct Item: Decodable { let line, publisher, link, checked: String }
    let title, first: String
    let items: [Item]
}
struct PhotoCredit: Decodable { let credit, title, licence, source: String }
struct Place: Decodable, Identifiable {
    let id, issued_at, cold: String
    var head: Head
    var days: [PlaceDay]
    var gauge: Gauge?
    let rain: Rain?
    var hourly: Hourly?
    var upstream: [Overflow]?
    var briefing: [Sentence]
    let about: String?
    let photo: PhotoCredit?
    let official: Advice?
}
struct MapHours: Decodable {
    struct H: Decodable { let wind, gust, from, rain, air: [Double?] }
    let start: String
    var places: [String: H]
}

/// One hour of weather. The level is not in it: a level belongs to a day.
struct Hour: Identifiable {
    let id: Int
    let t: Date
    let day, hh: String
    let wind, gust, from, rain, air, cloud: Double?
}

enum When {
    static let zone = TimeZone(identifier: "Europe/London")!
    static var cal: Calendar = {
        var c = Calendar(identifier: .gregorian)
        c.timeZone = zone
        return c
    }()
    static func fmt(_ f: String) -> DateFormatter {
        let d = DateFormatter()
        d.locale = Locale(identifier: "en_GB")
        d.timeZone = zone
        d.dateFormat = f
        return d
    }
    static let ymd = fmt("yyyy-MM-dd"), hh = fmt("HH"), hm = fmt("HH:mm"), short = fmt("EEE"), long = fmt("EEEE"),
        full = fmt("EEEE d MMMM"), stampF = fmt("HH:mm, EEE d MMM")
    private static let seconds = ISO8601DateFormatter()
    private static let fraction = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return f
    }()
    private static let minutes = {
        let f = fmt("yyyy-MM-dd'T'HH:mm'Z'")
        f.timeZone = TimeZone(identifier: "UTC")
        return f
    }()
    /// The feed writes a time four ways. Its shape says which, so one formatter is tried and none is made twice.
    static func date(_ s: String) -> Date {
        if s.count == 10 { return ymd.date(from: s) ?? .distantPast }
        if s.contains(".") {  // the feed has microseconds
            let cut = s.replacingOccurrences(of: #"(\.\d{3})\d+"#, with: "$1", options: .regularExpression)
            return fraction.date(from: cut) ?? .distantPast
        }
        return seconds.date(from: s) ?? minutes.date(from: s) ?? .distantPast
    }
    static func noon(_ d: String) -> Date { (ymd.date(from: d) ?? .now).addingTimeInterval(43200) }
    static func mins(_ s: String) -> Double {
        let p = s.split(separator: ":")
        return (Double(p[0]) ?? 0) * 60 + (Double(p[1]) ?? 0)
    }
}

final class Feed {
    static let shared = Feed()
    private var raw: (index: FeedIndex, hours: MapHours, read: Date)
    /// The reading came from the website and is kept on the phone, not the one inside the app.
    private var live = false
    private(set) var index: FeedIndex, hours: MapHours, by: [String: Head], now: Date
    private(set) var situation = Situation.live
    /// With no signal, the waters the phone had saved. Nil when it has a signal.
    private var kept: Set<String>?
    private(set) var past = false
    private var full: [String: Place] = [:]
    static func url(_ n: String, _ e: String) -> URL? { Bundle.main.url(forResource: n, withExtension: e) }
    static func read<T: Decodable>(_ n: String) -> T? {
        guard let u = url(n, "json"), let d = try? Data(contentsOf: u) else { return nil }
        do { return try JSONDecoder().decode(T.self, from: d) } catch {
            print("feed \(n):", error)
            return nil
        }
    }
    init() {
        let (i, h, l) = Feed.latest()
        (index, hours, live) = (i, h, l)
        by = Dictionary(uniqueKeysWithValues: i.places.map { ($0.id, $0) })
        now = When.date(i.read_at)
        raw = (i, h, now)
        set(.live, saved: [])
    }
    /// The newer of the reading kept from the website and the one the app was built with.
    private static func latest() -> (FeedIndex, MapHours, Bool) {
        let index: FeedIndex = read("index")!
        let hours: MapHours = read("hours")!
        if let i = Live.kept("index").flatMap({ try? JSONDecoder().decode(FeedIndex.self, from: $0) }),
            let h = Live.kept("hours").flatMap({ try? JSONDecoder().decode(MapHours.self, from: $0) }),
            When.date(i.issued_at) >= When.date(index.issued_at)
        {
            return (i, h, true)
        }
        return (index, hours, false)
    }
    /// After a newer reading has arrived. What is shown is worked out again from it.
    func reload(saved: [String]) {
        let (i, h, l) = Feed.latest()
        live = l
        raw = (i, h, When.date(i.read_at))
        set(situation, saved: saved)
    }
    var issuedRaw: String { raw.index.issued_at }
    /// The place's file has to be fetched and is not on the phone.
    func lacks(_ id: String) -> Bool { live && Live.kept(id) == nil }
    /// A place comes from the same reading as the list, or not at all.
    private func file(_ id: String) -> Place? {
        guard live else { return Feed.read(id) }
        return Live.kept(id).flatMap { try? JSONDecoder().decode(Place.self, from: $0) }
    }
    /// The files here are one reading, and nothing renews them. `-frozen YES` holds the clock at the time they were
    /// read, for the screenshots and the tests. A situation is staged from that time too.
    private static let frozen = UserDefaults.standard.bool(forKey: "frozen")
    private var issued: Date { When.date(raw.index.issued_at) }
    /// The phone's own time. `-hoursOn 60` moves it, to see what the app says then.
    private var clock: Date { .now.addingTimeInterval(UserDefaults.standard.double(forKey: "hoursOn") * 3600) }
    private var age: Double { Feed.frozen ? 0 : clock.timeIntervalSince(issued) / 3600 }
    /// Over a day old by the phone's own clock: said plainly, whatever else is shown.
    var savedCopy: Bool { age > 24 }
    /// The app shows the day the files were read because the phone's own day is not in them, or a situation is on.
    private(set) var held = false
    /// Changes when the hour does, or when the forecast becomes too old for the way it is shown.
    var moment: String { "\(raw.index.issued_at) \(When.ymd.string(from: clock)) \(When.hh.string(from: clock)) \(age > 6) \(savedCopy)" }
    /// Every view that shows the feed is made again after this.
    func set(_ s: Situation, saved: [String]) {
        situation = s
        let real = max(raw.read, clock)
        held = Feed.frozen || s != .live || When.ymd.string(from: real) > raw.index.dates.last!
        now = held ? raw.read.addingTimeInterval(s == .stale ? 31 * 3600 : 0) : real
        past = now.timeIntervalSince(issued) > 6 * 3600
        index = s.index(raw.index, today: When.ymd.string(from: now), past: past)
        hours = s.hours(raw.hours)
        by = Dictionary(uniqueKeysWithValues: index.places.map { ($0.id, $0) })
        full = [:]
        kept = s == .offline ? Set(saved) : nil
    }
    func canOpen(_ id: String) -> Bool { kept?.contains(id) ?? true }
    /// Said on every screen while it is true.
    var notice: String? {
        let old = now.timeIntervalSince(issued) / 3600
        let copy =
            savedCopy
            ? "This is a saved copy from \(issuedAt). It is not for deciding on a swim."
                + (held ? " In it, today means \(When.full.string(from: now))." : "") : nil
        let state =
            past && (situation == .stale || !savedCopy)
            ? "This forecast is \(old.whole) hours old. Nothing newer has reached the phone."
            : kept != nil ? "No signal. Showing the forecast issued \(issuedAt)." : nil
        let all = [copy, state].compactMap { $0 }
        return all.isEmpty ? nil : all.joined(separator: " ")
    }
    /// The same for a widget, which has less room.
    var copyLine: String? { savedCopy ? "Saved copy, \(issuedAt). Not for deciding on a swim." : nil }
    var issuedAt: String { When.stampF.string(from: issued) }
    var today: String { index.dates[0] }
    func place(_ id: String) -> Place? {
        if let p = full[id] { return p }
        guard canOpen(id), let r = file(id) else { return nil }
        let p = situation.place(
            r, head: by[id] ?? r.head, today: today,
            issued: When.ymd.string(from: issued), past: past, readAt: index.read_at)
        full[id] = p
        return p
    }
    func name(_ d: String, long: Bool = false) -> String {
        d == today ? "Today" : (long ? When.long : When.short).string(from: When.noon(d))
    }
    func hours(_ p: Place, max n: Int = 200) -> [Hour] {
        guard let h = p.hourly else { return [] }
        let t0 = When.date(h.start)
        let first = Swift.max(0, Int(now.timeIntervalSince(t0) / 3600))
        var out: [Hour] = []
        for i in first..<h.wind.count {
            let t = t0.addingTimeInterval(Double(i) * 3600)
            let d = When.ymd.string(from: t)
            if d > index.dates.last! || out.count >= n { break }
            out.append(
                Hour(
                    id: out.count, t: t, day: d, hh: When.hh.string(from: t), wind: h.wind[i], gust: h.gust[i],
                    from: h.from[i], rain: h.rain[i], air: h.air[i], cloud: h.cloud[i]))
        }
        return out
    }
    private static let images = NSCache<NSString, UIImage>()
    static func image(_ id: String) -> UIImage? {
        if let i = images.object(forKey: id as NSString) { return i }
        for e in ["webp", "jpg"] {
            if let u = url("photo-\(id)", e), let i = UIImage(contentsOfFile: u.path) {
                images.setObject(i, forKey: id as NSString)
                return i
            }
        }
        return nil
    }
}

extension Color {
    init(hex: UInt32) {
        self.init(
            .sRGB, red: Double(hex >> 16 & 255) / 255, green: Double(hex >> 8 & 255) / 255,
            blue: Double(hex & 255) / 255)
    }
    init(_ l: UInt32, _ d: UInt32) {
        self.init(uiColor: UIColor { $0.userInterfaceStyle == .dark ? UIColor(Color(hex: d)) : UIColor(Color(hex: l)) })
    }
    static let deep = Color(hex: 0x0b434b), deeper = Color(hex: 0x07303a), foam = Color(hex: 0xf2f9f8),
        foamDim = Color(hex: 0xa9cacc)
    static let bank = Color(0xedf4f3, 0x071d24), card = Color(0xffffff, 0x0e2c35), ink = Color(0x0c2a30, 0xeaf5f4),
        dim = Color(0x48626a, 0x9dbabd), rule = Color(0xcfdcdb, 0x1f434c), wash = Color(0xdfeae8, 0x143741),
        rain = Color(hex: 0x6aa3cc)
}
extension Font {
    static func fig(_ s: CGFloat, _ w: Font.Weight = .regular) -> Font {
        .custom(
            w == .bold
                ? "Figtree-Bold"
                : w == .semibold ? "Figtree-SemiBold" : w == .medium ? "Figtree-Medium" : "Figtree-Regular", size: s,
            relativeTo: s > 24 ? .largeTitle : s > 18 ? .title3 : s < 14 ? .footnote : .body)
    }
    static func register() {
        for n in ["Regular", "Medium", "SemiBold", "Bold"] {
            if let u = Feed.url("Figtree-\(n)", "ttf") { CTFontManagerRegisterFontsForURL(u as CFURL, .process, nil) }
        }
    }
}
extension Double {
    var whole: String { String(Int(rounded())) }
    /// Wind is kept in km/h and said in mph, as on the website.
    var mph: String { (self * 0.621371).whole }
}
