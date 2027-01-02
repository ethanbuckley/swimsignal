// The front page of My waters: the next swim, five days of every saved water, and what is worth knowing now.
import SwiftUI

extension Store {
    /// Watched swims still to come, soonest first. With none, an example shows what watching is for.
    var ahead: [NextSwim] {
        let f = Feed.shared
        let own = watched.compactMap { w -> NextSwim? in
            guard let p = f.by[w.id], let d = p.days.firstIndex(where: { $0.date == w.day }), let h = Int(w.hh) else {
                return nil
            }
            return NextSwim(head: p, day: d, hour: h, was: w.was, example: false)
        }.filter { $0.at > f.now.addingTimeInterval(-3600) }.sorted { $0.at < $1.at }
        if !own.isEmpty || !watched.isEmpty { return own }
        guard Self.demo, let p = heads.first, p.days.count > 1 else { return [] }
        return [NextSwim(head: p, day: 1, hour: 11, was: p.days[1].level?.rawValue ?? "none", example: true)]
    }
}

struct BriefPage: View {
    let go: (String) -> Void, open: (Target) -> Void, more: () -> Void
    @Environment(Store.self) private var store
    /// Three at most, each resting on a figure in the feed.
    private var lines: [String] {
        let ps = store.heads
        var out: [String] = []
        if let p = ps.first(where: { ($0.discharging ?? 0) > 0 }), let n = p.discharging {
            out.append("\(n) overflow\(n == 1 ? " is" : "s are") reported discharging upstream of \(p.title).")
        }
        if let p = ps.filter({ abs($0.river?.change_24h_mm ?? 0) >= 50 }).max(by: {
            abs($0.river!.change_24h_mm!) < abs($1.river!.change_24h_mm!)
        }), let c = p.river?.change_24h_mm {
            out.append(
                "The \(p.water_kind) at \(p.title) is \(abs(c / 10).whole) cm \(c > 0 ? "higher" : "lower") than at the same time yesterday."
            )
        }
        if let p = ps.first(where: { $0.was != nil }), let w = p.was, let l = p.days[0].level {
            out.append("\(p.title) was forecast \(w) risk for today. It is now \(l.rawValue).")
        }
        return out
    }
    var body: some View {
        let ps = store.heads
        let next = store.ahead.first
        ScrollView {
            VStack(spacing: 0) {
                if let id = next?.head.id ?? ps.first?.id {
                    Hero(id: id, hour: nil, light: []).frame(height: 280)
                } else {
                    Color.deep.frame(height: 200)
                }
                VStack(alignment: .leading, spacing: 14) {
                    Text("My waters").font(.fig(32, .bold)).tracking(-0.6).accessibilityAddTraits(.isHeader)
                    Notice(dark: true)
                    if let n = next {
                        Button {
                            open(Target(id: n.head.id, day: n.day, hour: n.hour))
                        } label: {
                            NextCard(swim: n)
                        }.buttonStyle(.plain)
                    } else {
                        Text(
                            "No swim ahead. Open a water, move to an hour and choose Watch this swim. It will be the first thing here."
                        ).foregroundStyle(Color.foamDim)
                    }
                    Text("Next five days").font(.fig(19, .bold)).padding(.top, 12).accessibilityAddTraits(.isHeader)
                    if ps.isEmpty {
                        Text("You have no saved waters. Save one and the app opens on it every time.").foregroundStyle(
                            Color.foamDim)
                    }
                    VStack(spacing: 0) {
                        ForEach(ps) { p in
                            WeekRow(head: p, go: { go(p.id) }, read: { open(Target(id: p.id)) })
                            Color.foam.opacity(0.16).frame(height: 1)
                        }
                    }
                    if !lines.isEmpty {
                        Text("Worth knowing now").font(.fig(19, .bold)).padding(.top, 12).accessibilityAddTraits(
                            .isHeader)
                        ForEach(lines, id: \.self) { Text($0).fixedSize(horizontal: false, vertical: true) }
                    }
                    Button(action: more) {
                        Text("Changes and watched swims").font(.fig(17, .semibold)).frame(
                            maxWidth: .infinity, minHeight: 50)
                    }.buttonStyle(.plain).background(Color.foam.opacity(0.13), in: .rect(cornerRadius: 12))
                    Text("Forecast issued \(Feed.shared.issuedAt). \(Level.said)").font(.fig(13)).foregroundStyle(
                        Color.foamDim)
                }.font(.fig(17)).foregroundStyle(Color.foam).padding(.horizontal, 20).padding(.top, 10).padding(
                    .bottom, 120
                ).frame(maxWidth: .infinity, alignment: .leading).background(
                    LinearGradient(colors: [.deep, .deeper], startPoint: .top, endPoint: .bottom)
                ).background(alignment: .top) { Wave().fill(Color.deep).frame(height: 24).offset(y: -22) }
            }
        }.scrollIndicators(.hidden)
    }
}

struct NextCard: View {
    let swim: NextSwim
    @Environment(\.dynamicTypeSize) private var type
    private func figure(_ v: String, _ n: String) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(v).font(.fig(20, .semibold)).foregroundStyle(Color(hex: 0x0c2a30))
            Text(n).font(.fig(13)).fixedSize(horizontal: false, vertical: true)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
    var body: some View {
        let dim = Color(hex: 0x48626a)
        VStack(alignment: .leading, spacing: 3) {
            Beside {
                Text(swim.example ? "Next swim, an example" : "Next swim")
                Spacer(minLength: 0)
                Text(swim.toGo)
            }.font(.fig(13.5, .semibold)).foregroundStyle(dim)
            Text(swim.head.title).font(.fig(24, .bold)).tracking(-0.4)
            Text(swim.when).font(.fig(17, .medium))
            Text(swim.head.phrase(swim.day)).font(.fig(26, .bold)).tracking(-0.5).foregroundStyle(
                swim.head.ink(swim.day, false)
            ).padding(.top, 6)
            if let w = swim.weather {
                // Not a lazy grid: that left the second row and the line below it short of room when the words grew.
                let all = [
                    ("\(w.air.whole)°", "air"), (w.wind.mph, "mph wind"), (w.gust.mph, "mph gusts"),
                    (w.rain < 0.05 ? "None" : String(format: "%.1f", w.rain), w.rain < 0.05 ? "rain" : "mm rain"),
                ]
                let across = type.isAccessibilitySize ? 2 : 4
                Grid(alignment: .leading, horizontalSpacing: 8, verticalSpacing: 8) {
                    ForEach(Array(stride(from: 0, to: all.count, by: across)), id: \.self) { i in
                        GridRow { ForEach(all[i..<min(i + across, all.count)], id: \.1) { figure($0.0, $0.1) } }
                    }
                }.padding(.vertical, 9)
            }
            if let l = swim.light { Text(l).font(.fig(14.5)) }
            Text(swim.moved).font(.fig(14.5)).fixedSize(horizontal: false, vertical: true)
        }.multilineTextAlignment(.leading).foregroundStyle(dim).padding(16).frame(
            maxWidth: .infinity, alignment: .leading
        ).background(Color.foam, in: .rect(cornerRadius: 18)).shadow(color: .black.opacity(0.22), radius: 12, y: 6)
            .contentShape(.rect).accessibilityElement(children: .combine).accessibilityAddTraits(.isButton)
    }
}

/// One water's five days, hanging from a line: the same blocks as the website's table. Large words get a row a day.
struct WeekRow: View {
    let head: Head, go: () -> Void, read: () -> Void
    @Environment(\.dynamicTypeSize) private var type
    private var under: String {
        let c = head.river?.change_24h_mm ?? 0
        let rose =
            abs(c) >= 50
            ? "\(head.water_kind == "lake" ? "Lake" : "River") \(abs(c / 10).whole) cm \(c > 0 ? "higher" : "lower") than yesterday"
            : head.sub ?? head.area ?? ""
        let water = head.water.map { "Water \($0.kind == "measured" ? "" : "about ")\($0.c.whole)°" }
        return [rose, water].compactMap { $0 }.joined(separator: ". ")
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if head.official != nil { Button(action: read) { AdviceLine(head: head, named: true) }.buttonStyle(.plain) }
            Button(action: go) {
                VStack(alignment: .leading, spacing: 6) {
                    VStack(alignment: .leading, spacing: 0) {
                        Text(head.title).font(.fig(17.5, .semibold))
                        Text(under).font(.fig(13)).foregroundStyle(Color.foamDim)
                    }.multilineTextAlignment(.leading)
                    if let none = head.every_day {
                        Text(none).font(.fig(13)).foregroundStyle(Color.foamDim).multilineTextAlignment(.leading)
                    } else if type.isAccessibilitySize {
                        ForEach(head.days, id: \.date) { d in
                            HStack {
                                Text(Feed.shared.name(d.date)).foregroundStyle(Color.foamDim)
                                Spacer()
                                Text(d.level?.word ?? "No forecast").font(.fig(16, .semibold)).foregroundStyle(
                                    d.level?.ink(true) ?? .foamDim)
                            }
                        }
                    } else {
                        HStack(alignment: .top, spacing: 4) {
                            ForEach(head.days, id: \.date) { d in
                                VStack(spacing: 3) {
                                    Text(Feed.shared.name(d.date)).font(.fig(12.5)).foregroundStyle(Color.foamDim)
                                    DayBlock(level: d.level)
                                }.frame(maxWidth: .infinity)
                            }
                        }
                    }
                }.frame(maxWidth: .infinity, alignment: .leading).contentShape(.rect)
            }.buttonStyle(.plain).accessibilityElement(children: .ignore).accessibilityLabel(
                "\(head.title). \(under). "
                    + (head.every_day
                        ?? head.days.map {
                            "\(Feed.shared.name($0.date, long: true)) \($0.level?.rawValue ?? "no forecast")"
                        }.joined(separator: ", "))
            ).accessibilityAddTraits(.isButton)
        }.padding(.vertical, 12)
    }
}

struct DayBlock: View {
    let level: Level?
    var body: some View {
        let h: [Level: CGFloat] = [.low: 21, .moderate: 26, .high: 31, .veryHigh: 37]
        let shape = UnevenRoundedRectangle(bottomLeadingRadius: 7, bottomTrailingRadius: 7)
        shape.fill(Color.foam.opacity(0.12)).frame(height: 37).overlay(alignment: .top) {
            Text(level?.word ?? "None yet").font(.fig(13, .semibold)).lineLimit(1).minimumScaleFactor(0.7).foregroundStyle(
                level == nil ? Color.foamDim : Color(hex: 0x062028)
            ).padding(.horizontal, 2).padding(.bottom, 2).frame(maxWidth: .infinity).frame(
                height: level.flatMap { h[$0] } ?? 37, alignment: .bottom
            ).background { if let l = level { shape.fill(l.fill(true)) } }
        }.overlay(alignment: .top) { Color.foam.frame(height: 1.5) }.dynamicTypeSize(...DynamicTypeSize.xLarge)
    }
}
