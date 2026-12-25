// The swim being watched: where, when, and what is forecast for its hour. Shared with the widget faces.
import SwiftUI

/// One hour at one place, from the map's small file. Wind is kept in km/h, as in the feed.
struct HourAt: Hashable { let wind, gust, rain, air: Double }

extension Feed {
    func hour(_ id: String, day: String, _ hour: Int) -> HourAt? {
        guard let h = hours.places[id], let d = When.ymd.date(from: day) else { return nil }
        let i = Int(d.addingTimeInterval(Double(hour) * 3600).timeIntervalSince(When.date(hours.start)) / 3600)
        guard i >= 0, i < h.wind.count, let w = h.wind[i], let g = h.gust[i], let r = h.rain[i], let a = h.air[i] else {
            return nil
        }
        return HourAt(wind: w, gust: g, rain: r, air: a)
    }
}

struct NextSwim: Identifiable, Hashable {
    let head: Head
    let day: Int
    let hour: Int
    /// The level when the swim was first watched.
    let was: String
    let example: Bool
    var id: String { "\(head.id) \(day)" }
    private var date: String { head.days[day].date }
    var clock: String { String(format: "%02d:00", hour) }
    var at: Date { (When.ymd.date(from: date) ?? .distantPast).addingTimeInterval(Double(hour) * 3600) }
    var when: String {
        "\(day == 0 ? "Today" : day == 1 ? "Tomorrow" : Feed.shared.name(date, long: true)) at \(clock)"
    }
    var toGo: String {
        let m = Int((at.timeIntervalSince(Feed.shared.now) / 60).rounded())
        if m <= 0 { return "now" }
        if m < 90 { return "in \(m) min" }
        if m < 600 { return "in \(m / 60) h \(String(format: "%02d", m % 60)) min" }
        return m < 2160 ? "in \((Double(m) / 60).whole) hours" : "in \((Double(m) / 1440).whole) days"
    }
    var weather: HourAt? { Feed.shared.hour(head.id, day: date, hour) }
    var light: String? {
        guard let l = Feed.shared.place(head.id)?.hourly?.light.first(where: { $0.date == date }) else { return nil }
        let t = Double(hour * 60)
        let span = { (m: Double) in "\(Int(m) / 60) h \(String(format: "%02d", Int(m) % 60)) min" }
        if t < When.mins(l.sunrise) { return "Sunrise \(l.sunrise), \(span(When.mins(l.sunrise) - t)) after you start" }
        if t > When.mins(l.sunset) { return "The sun set at \(l.sunset)" }
        return "Sunset \(l.sunset), \(span(When.mins(l.sunset) - t)) after you start"
    }
    var moved: String {
        let now = head.days[day].level?.rawValue ?? "none"
        return now == was
            ? "No change in the risk level since you began watching."
            : "The risk level was \(was == "none" ? "not made" : was) when you began watching."
    }
}

struct NextFace: View {
    let swim: NextSwim
    var body: some View {
        VStack(alignment: .leading, spacing: 1) {
            Text("Next swim").font(.fig(12)).foregroundStyle(Color.foamDim)
            Text(swim.head.title).font(.fig(18, .bold)).lineLimit(1).minimumScaleFactor(0.7)
            Text(swim.when).font(.fig(12.5)).lineLimit(1).minimumScaleFactor(0.8)
            Spacer(minLength: 4)
            Text(swim.head.phrase(swim.day)).font(.fig(20, .bold)).lineLimit(1).minimumScaleFactor(0.7)
                .foregroundStyle(swim.head.ink(swim.day, true))
            if swim.head.official != nil {
                Text("Read it first.").font(.fig(12)).foregroundStyle(Color.foamDim)
            } else if let c = Feed.shared.copyLine {
                Text(c).font(.fig(11)).foregroundStyle(Color.foamDim).lineLimit(2)
            } else if let w = swim.weather {
                Text("\(w.air.whole)°, wind \(w.wind.mph) mph").font(.fig(12)).foregroundStyle(Color.foamDim)
            }
        }.foregroundStyle(Color.foam).padding(14).frame(
            maxWidth: .infinity, maxHeight: .infinity, alignment: .leading
        ).background(LinearGradient(colors: [.deep, .deeper], startPoint: .top, endPoint: .bottom))
    }
}
