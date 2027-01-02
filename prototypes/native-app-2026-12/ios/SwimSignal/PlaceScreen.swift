import SwiftUI

struct PlaceScreen: View {
    let target: Target, phone: ColorScheme
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var dismiss
    @State private var at = 0
    @State private var scrolled = false
    @Environment(\.dynamicTypeSize) private var type
    @State private var place: Place?
    /// The place's own file is not on the phone and could not be fetched.
    @State private var missing = false
    @State private var hours: [Hour] = []
    /// The day chosen when there are no hours to choose it with.
    @State private var tapped: Int?
    /// Low enough for the day's level to stand on the first screen of the smallest phone.
    private let tall: CGFloat = 220
    private var h: Hour? { hours.indices.contains(at) ? hours[at] : nil }
    private func day(_ p: Place) -> Int {
        h.flatMap { x in p.days.firstIndex { $0.date == x.day } } ?? min(tapped ?? target.day, p.days.count - 1)
    }
    var body: some View {
        ZStack(alignment: .top) {
            Color.deeper.ignoresSafeArea()
            if let p = place {
                content(p)
            } else if missing {
                VStack(spacing: 14) {
                    Text("This place's forecast could not be fetched.").font(.fig(19, .bold))
                    Text("Check your signal and open it again. This is not a sign that the water is fine.")
                    Button("Back") { dismiss() }.buttonStyle(.bordered).controlSize(.large)
                }.multilineTextAlignment(.center).foregroundStyle(Color.foam).padding(30).frame(maxHeight: .infinity)
            }
        }
        // White words in the status bar while the photograph is under them.
        .environment(\.colorScheme, phone).preferredColorScheme(scrolled ? phone : .dark)
        .task {
            guard place == nil else { return }
            await store.bring(target.id)
            guard let p = Feed.shared.place(target.id) else {
                missing = true
                return
            }
            hours = Feed.shared.hours(p)
            if target.day > 0 || target.hour != nil {
                let d = p.days[min(target.day, p.days.count - 1)].date
                at = hours.firstIndex { $0.day == d && Int($0.hh) == target.hour ?? 12 } ?? 0
            }
            place = p
        }
    }

    private func content(_ p: Place) -> some View {
        let d = day(p)
        let today = p.days[d]
        let n = p.head
        return ScrollView {
            VStack(spacing: 0) {
                GeometryReader { g in
                    let y = g.frame(in: .scrollView).minY
                    Hero(id: p.id, hour: h, light: p.hourly?.light ?? []).frame(height: tall + max(0, y)).offset(
                        y: y > 0 ? -y : -y * 0.35)
                }.frame(height: tall)
                VStack(alignment: .leading, spacing: 0) {
                    VStack(alignment: .leading, spacing: 1) {
                        Text(n.title).font(.fig(30, .bold)).tracking(-0.6)
                        Text([n.sub, n.area == n.sub ? nil : n.area].compactMap { $0 }.joined(separator: ", "))
                            .foregroundStyle(Color.dim)
                        Text("Forecast issued \(Feed.shared.issuedAt)").font(.fig(13)).foregroundStyle(Color.dim)
                    }.padding(.horizontal, 20).padding(.top, 12)
                    if let o = p.official {
                        VStack(alignment: .leading, spacing: 9) {
                            Text(o.title).font(.fig(18, .bold))
                            Text(o.first)
                            ForEach(o.items, id: \.line) { i in
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(i.line).font(.fig(16, .semibold))
                                    Text(i.checked).font(.fig(13))
                                    if let u = URL(string: i.link) {
                                        Link(destination: u) {
                                            Text("Read it at the source").font(.fig(15, .semibold)).underline().frame(
                                                minHeight: 44
                                            ).contentShape(.rect)
                                        }
                                    }
                                }
                            }
                        }.foregroundStyle(Color(hex: 0x3a2a05)).tint(Color(hex: 0x3a2a05)).padding(15).padding(
                            .leading, 5
                        ).background(Color(hex: 0xfff4dc)).overlay(alignment: .leading) {
                            Color(hex: 0xc2302f).frame(width: 5)
                        }.clipShape(.rect(cornerRadius: 12)).padding(.horizontal, 20).padding(.top, 14)
                    }
                    Notice().padding(.horizontal, 20).padding(.top, 14)
                    if hours.isEmpty {
                        DayTabs(days: p.days.map(\.date), on: d) { i in withAnimation(.snappy) { tapped = i } }
                        Text("The hourly weather has not arrived. The daily levels below are complete without it.")
                            .foregroundStyle(Color.dim).padding(20)
                    } else {
                        DayTabs(days: p.days.map(\.date), on: d) { i in
                            withAnimation(.snappy) {
                                at = i == 0 ? 0 : hours.firstIndex { $0.day == p.days[i].date && $0.hh == "12" } ?? at
                            }
                        }
                        now
                        Dial(hours: hours, days: n.days, light: p.hourly?.light ?? [], at: $at)
                    }
                }.foregroundStyle(Color.ink).background(Color.bank)
                VStack(alignment: .leading, spacing: 26) {
                    VStack(alignment: .leading, spacing: 8) {
                        VStack(alignment: .leading, spacing: 0) {
                            Text(
                                n.every_day != nil
                                    ? "No daily level" : today.level.map { "\($0.word) risk" } ?? "No forecast"
                            ).font(.fig(29, .bold)).tracking(-0.5).foregroundStyle(today.level?.ink(true) ?? .foamDim)
                            Text(
                                n.every_day != nil || today.level != nil
                                    ? n.every_day
                                        ?? "for all of \(d == 0 ? "today" : Feed.shared.name(today.date, long: true))\(p.official != nil ? ". The official advice above comes first." : "")"
                                    : "No level was made for this day."
                            ).font(.fig(14)).foregroundStyle(Color.foamDim)
                        }
                        ForEach(today.why, id: \.self) { Text($0) }
                        if let c = today.clears { Text(c) }
                        Text(today.act)
                    }
                    Beside(spacing: 10) {
                        let w = Store.Watch(
                            id: p.id, day: today.date, hh: h?.hh ?? "12", was: today.level?.rawValue ?? "none")
                        let on = store.watched.contains { $0.id == w.id && $0.day == w.day }
                        Button {
                            if on {
                                store.watched.removeAll { $0.id == w.id && $0.day == w.day }
                            } else {
                                store.watched.append(w)
                            }
                        } label: {
                            Label(on ? "Watching" : "Watch this swim", systemImage: on ? "eye.fill" : "eye").font(
                                .fig(16, .semibold)
                            ).frame(maxWidth: .infinity, minHeight: 50)
                        }.foregroundStyle(Color.deeper).background(Color.foam, in: .rect(cornerRadius: 12))
                            .sensoryFeedback(.success, trigger: on)
                        ShareLink(item: words(p, d)) {
                            Label("Share", systemImage: "square.and.arrow.up").font(.fig(16, .semibold)).frame(
                                maxWidth: type.isAccessibilitySize ? .infinity : 120, minHeight: 50)
                        }.foregroundStyle(Color.foam).background(Color.foam.opacity(0.13), in: .rect(cornerRadius: 12))
                    }.buttonStyle(.plain)
                    part("Right now") { VStack(spacing: 0) { ForEach(p.briefing) { SentenceRow(s: $0) } } }
                    if let g = p.gauge, g.series != nil {
                        part("\(g.water == "lake" ? "Lake" : "River") level at \(g.station)") {
                            Text(String(format: "%.2f m", g.m))
                            Level7(g: g).frame(height: 160)
                            foot(
                                "measured",
                                "hourly to \((g.stale ? When.stampF : When.hm).string(from: When.date(g.at))), \(String(format: "%.1f", g.km)) km from here.\(g.ahead?.isEmpty == false ? " Open circles are a forecast." : "")"
                            )
                        }
                    }
                    if let u = p.upstream {
                        part("Overflows upstream") {
                            VStack(spacing: 0) {
                                ForEach(Array(u.prefix(6).enumerated()), id: \.offset) { _, x in
                                    HStack {
                                        Circle().fill(x.mark == "spilling" ? Level.high.fill(true) : .clear).stroke(
                                            x.mark == "spilling" ? Level.high.fill(true) : .foamDim, lineWidth: 2
                                        ).frame(width: 11)
                                        VStack(alignment: .leading) {
                                            Text(
                                                (x.name ?? "Unnamed overflow").capitalized.replacingOccurrences(
                                                    of: "Stw", with: "STW"
                                                ).replacingOccurrences(
                                                    of: #"\bCso\b"#, with: "CSO", options: .regularExpression)
                                            ).font(.fig(16, .semibold))
                                            Text(
                                                "\(x.company). \(x.status.prefix(1).uppercased() + x.status.dropFirst())"
                                            ).font(.fig(13)).foregroundStyle(Color.foamDim)
                                        }
                                        Spacer()
                                        Text(String(format: "%.1f km", x.km)).font(.fig(14)).foregroundStyle(
                                            Color.foamDim)
                                    }.frame(minHeight: 54).overlay(alignment: .top) {
                                        Color.foam.opacity(0.2).frame(height: 1)
                                    }
                                }
                            }
                            foot(
                                "reported",
                                "by the water companies' own monitors. A monitor times a spill. It does not measure how much came out or what was in it."
                            )
                        }
                    }
                    if let a = p.about { part("About the place") { Text(a) } }
                    part("Cold water") { Text(p.cold) }
                    if let c = p.photo {
                        Text(
                            "Photo: \(c.title), \(c.credit), \(c.licence). The app darkens it at night and draws rain on it when rain is forecast."
                        ).font(.fig(13)).foregroundStyle(Color.foamDim)
                    }
                }.font(.fig(16.5)).foregroundStyle(Color.foam).environment(\.colorScheme, .dark).padding(
                    .horizontal, 20
                ).padding(.top, 14).padding(.bottom, 60).frame(maxWidth: .infinity, alignment: .leading).background(
                    LinearGradient(colors: [Color(hex: 0x0a3c45), .deeper], startPoint: .top, endPoint: .bottom))
            }.font(.fig(16.5))
        }.scrollIndicators(.hidden).ignoresSafeArea(edges: .top).onScrollGeometryChange(for: Bool.self) {
            $0.contentOffset.y > 160
        } action: { _, v in
            withAnimation { scrolled = v }
        }
        .overlay(alignment: .top) {
            HStack {
                round("chevron.left", "Back") { dismiss() }
                Spacer()
                if scrolled { Text(n.title).font(.fig(17, .bold)).lineLimit(1) }
                Spacer()
                let on = store.saved.contains(p.id)
                round(on ? "bookmark.fill" : "bookmark", on ? "Remove from My Waters" : "Save to My Waters") {
                    store.toggle(p.id)
                }.sensoryFeedback(.success, trigger: on)
            }.padding(.horizontal, 14).padding(.bottom, 8).background {
                if scrolled { Rectangle().fill(.bar).ignoresSafeArea() }
            }
        }
        .background(GeometryReader { g in Color.clear })
    }
    /// Words and a link to the same day and hour on the website. "Now" needs neither.
    private func words(_ p: Place, _ d: Int) -> String {
        let f = Feed.shared
        let day = p.days[d]
        let later = at > 0 || d > 0
        return SwimLink.words(
            place: p.head.full, day: "\(d == 0 ? "today, " : "")\(When.full.string(from: When.noon(day.date)))",
            level: day.level?.rawValue, advice: p.official != nil, issued: f.issuedAt, savedCopy: f.savedCopy,
            link: SwimLink.place(p.id, day: later ? day.date : nil, hour: at > 0 ? h?.hh : nil))
    }
    private var now: some View {
        let x = h
        return LazyVGrid(
            columns: Array(
                repeating: GridItem(.flexible(), spacing: 8, alignment: .leading),
                count: type.isAccessibilitySize ? 2 : 4), alignment: .leading, spacing: 10
        ) {
            ForEach(
                [
                    (
                        "Rain", (x?.rain ?? 0) < 0.05 ? "None" : String(format: "%.1f", x!.rain!),
                        (x?.rain ?? 0) < 0.05 ? "" : "mm"
                    ), ("Wind", x?.wind?.mph ?? "–", "mph"), ("Gusts", x?.gust?.mph ?? "–", "mph"),
                    ("Air", "\(x?.air?.whole ?? "–")°", ""),
                ], id: \.0
            ) { a in
                VStack(alignment: .leading, spacing: 0) {
                    HStack(alignment: .firstTextBaseline, spacing: 3) {
                        Text(a.1).font(.fig(22, .semibold)).monospacedDigit()
                        Text(a.2).font(.fig(13, .medium))
                    }
                    Text(a.0).font(.fig(13)).foregroundStyle(Color.dim)
                }.frame(maxWidth: .infinity, alignment: .leading)
            }
        }.padding(.horizontal, 20).padding(.vertical, 12).accessibilityElement(children: .combine)
    }
    private func part<C: View>(_ t: String, @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(t).font(.fig(19, .bold))
            c()
        }
    }
    private func foot(_ k: String, _ t: String) -> some View {
        Beside(spacing: 7) {
            KindTag(kind: k)
            Text(t).font(.fig(13)).foregroundStyle(Color.foamDim)
        }
    }
    private func round(_ i: String, _ l: String, _ f: @escaping () -> Void) -> some View {
        Button(action: f) {
            Image(systemName: i).font(.system(size: 17, weight: .semibold)).frame(width: 44, height: 44).background(
                .ultraThinMaterial, in: Circle())
        }.buttonStyle(.plain).accessibilityLabel(l).environment(\.colorScheme, scrolled ? phone : .dark)
    }
}

struct DayTabs: View {
    let days: [String], on: Int, tap: (Int) -> Void
    @Environment(\.dynamicTypeSize) private var type
    var body: some View {
        if type.isAccessibilitySize {
            ScrollViewReader { r in
                ScrollView(.horizontal) { tabs.fixedSize(horizontal: true, vertical: false) }.scrollIndicators(.hidden)
                    .onChange(of: on, initial: true) { _, i in withAnimation { r.scrollTo(i, anchor: .center) } }
            }
        } else {
            tabs
        }
    }
    private var tabs: some View {
        HStack(spacing: 0) {
            ForEach(Array(days.enumerated()), id: \.offset) { i, d in
                Button {
                    tap(i)
                } label: {
                    Text(i == 0 ? "Today" : "\(Feed.shared.name(d)) \(Int(d.suffix(2)) ?? 0)").font(
                        .fig(15, on == i ? .bold : .medium)
                    ).foregroundStyle(on == i ? Color.ink : .dim).lineLimit(1).padding(
                        .horizontal, type.isAccessibilitySize ? 14 : 0
                    ).frame(maxWidth: .infinity, minHeight: 44).overlay(
                        alignment: .bottom
                    ) { if on == i { Color.ink.frame(height: 2) } }.contentShape(.rect)
                }.id(i).buttonStyle(.plain).accessibilityAddTraits(on == i ? .isSelected : [])
            }
        }.padding(.horizontal, 14).padding(.top, 10)
    }
}

/// Hours slide under a buoy that stays in the middle, with a tick for each one.
struct Dial: View {
    let hours: [Hour], days: [DayLevel], light: [Hourly.Light]
    @Binding var at: Int
    @State private var pos = ScrollPosition()
    @State private var ready = false
    /// The hour the dial last scrolled to, and the hour it is on its way to after a tap on a day.
    @State private var seen = -1
    @State private var aim: Int?
    private let px: CGFloat = 15, up: CGFloat = 172, dn: CGFloat = 74
    var body: some View {
        GeometryReader { g in
            let half = g.size.width / 2
            ScrollView(.horizontal) {
                Waterline(hours: hours, days: days, light: light, px: px, up: up, dn: dn).padding(.horizontal, half)
            }.scrollIndicators(.hidden).scrollPosition($pos)
                .onScrollGeometryChange(for: Int.self) {
                    min(hours.count - 1, max(0, Int($0.contentOffset.x / px)))
                } action: { _, i in
                    guard ready else { return }
                    if let a = aim {
                        if a == i { aim = nil }
                    } else if i != at {
                        seen = i
                        at = i
                    }
                }
                .onScrollPhaseChange { _, phase in
                    if phase == .interacting { aim = nil }
                }
                .onAppear {
                    seen = at
                    pos.scrollTo(x: (CGFloat(at) + 0.5) * px)
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) { ready = true }
                }
                .onChange(of: at) { _, i in
                    if i != seen {
                        seen = i
                        aim = i
                        withAnimation(.snappy) { pos.scrollTo(x: (CGFloat(i) + 0.5) * px) }
                    }
                }
                .overlay(alignment: .top) {
                    Color.ink.opacity(0.35).frame(width: 1, height: up - 28).padding(.top, 12).allowsHitTesting(false)
                }
                .overlay(alignment: .top) {
                    Buoy { Text(at == 0 ? "Now" : "\(Feed.shared.name(hours[at].day)) \(hours[at].hh):00") }.offset(
                        y: up - 15
                    ).allowsHitTesting(false)
                }
            // Its own words stay small enough for their columns. The figures above it and the spoken value grow.
        }.frame(height: up + dn).dynamicTypeSize(...DynamicTypeSize.xLarge).background {
            VStack(spacing: 0) {
                Color.bank.frame(height: up)
                Color.deep
            }
        }.sensoryFeedback(.selection, trigger: at)
            .accessibilityElement().accessibilityLabel("Hour").accessibilityValue(say).accessibilityAdjustableAction {
                d in
                at = min(hours.count - 1, max(0, at + (d == .increment ? 1 : -1)))
            }
    }
    private var say: String {
        let h = hours[at]
        let l = days.first { $0.date == h.day }?.level?.rawValue
        return
            "\(Feed.shared.name(h.day, long: true)) \(h.hh):00. Rain \((h.rain ?? 0) < 0.05 ? "none" : String(format: "%.1f millimetres", h.rain!)), wind \(h.wind?.mph ?? "not known"), gusts \(h.gust?.mph ?? "not known") miles an hour, air \(h.air?.whole ?? "not known") degrees. \(l.map { "\($0) risk for the day" } ?? "No level for the day")."
    }
}

struct Level7: View {
    let g: Gauge
    var body: some View {
        Canvas { c, s in
            guard let r = g.series else { return }
            let mm = r.mm
            let end = When.date(r.end)
            let ah = (g.ahead ?? []).map { (When.noon($0.day), $0.m * 1000) }
            let t0 = end.addingTimeInterval(-Double(mm.count - 1) * 3600)
            let t1 = (ah.last?.0 ?? end).addingTimeInterval(8 * 3600)
            let v = mm.compactMap { $0 } + ah.map(\.1)
            let lo = (v.min() ?? 0) - 20
            let hi = (v.max() ?? 1) + 20
            let X = { (t: Date) in t.timeIntervalSince(t0) / t1.timeIntervalSince(t0) * s.width }
            let Y = { (x: Double) in 8 + (1 - (x - lo) / (hi - lo)) * (s.height - 32) }
            let line = Color(hex: 0xa9e6e5)
            var p = Path()
            var on = false
            var last = CGPoint.zero
            for (i, x) in mm.enumerated() {
                guard let x else {
                    on = false
                    continue
                }
                let q = CGPoint(x: X(t0.addingTimeInterval(Double(i) * 3600)), y: Y(x))
                if on { p.addLine(to: q) } else { p.move(to: q) }
                on = true
                last = q
            }
            c.stroke(p, with: .color(line), style: StrokeStyle(lineWidth: 2, lineJoin: .round))
            var f = Path()
            f.move(to: last)
            for a in ah { f.addLine(to: CGPoint(x: X(a.0), y: Y(a.1))) }
            c.stroke(f, with: .color(line), style: StrokeStyle(lineWidth: 1.6, dash: [3, 4]))
            for a in ah {
                let e = Path(ellipseIn: CGRect(x: X(a.0) - 3.5, y: Y(a.1) - 3.5, width: 7, height: 7))
                c.fill(e, with: .color(.deeper))
                c.stroke(e, with: .color(line), lineWidth: 1.6)
            }
            c.fill(Path(ellipseIn: CGRect(x: last.x - 4.5, y: last.y - 4.5, width: 9, height: 9)), with: .color(.white))
            var t = When.cal.startOfDay(for: t0).addingTimeInterval(129600)
            var k = 0
            while t < t1 {
                if k % 2 == 0 {
                    c.draw(
                        Text(When.short.string(from: t)).font(.fig(11)).foregroundStyle(Color.foamDim),
                        at: CGPoint(x: X(t), y: s.height - 7))
                }
                t.addTimeInterval(86400)
                k += 1
            }
        }.accessibilityElement().accessibilityLabel(
            "Seven days of level, \(String(format: "%.2f", g.m)) metres \(g.stale ? "at the last reading" : "now")")
    }
}
