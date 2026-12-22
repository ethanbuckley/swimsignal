import SwiftUI

struct Today: View {
    let open: (Target) -> Void
    @Environment(Store.self) private var store
    @Environment(\.dynamicTypeSize) private var type
    @State private var page: String? =
        Feed.shared.situation.first ?? UserDefaults.standard.string(forKey: "water") ?? "brief"
    /// Pages scrolled up far enough for their words to reach the date.
    @State private var lifted: Set<String> = []
    private func lift(_ id: String) -> (Bool) -> Void {
        { up in
            withAnimation(.easeOut(duration: 0.2)) { if up { lifted.insert(id) } else { lifted.remove(id) } }
        }
    }
    var body: some View {
        ScrollView(.horizontal) {
            LazyHStack(spacing: 0) {
                BriefPage(go: { p in withAnimation(.snappy) { page = p } }, open: open).onLift(lift("brief"))
                    .containerRelativeFrame(
                        .horizontal
                    ).id("brief")
                ForEach(store.heads) {
                    WaterPage(head: $0, open: open).onLift(lift($0.id)).containerRelativeFrame(.horizontal).id($0.id)
                }
            }.scrollTargetLayout()
        }
        .scrollTargetBehavior(.paging).scrollPosition(id: $page).scrollIndicators(.hidden).background(Color.deeper)
        .ignoresSafeArea()
        .overlay(alignment: .top) {
            // Under the clock, so words that scroll up there do not run into it.
            Color.deep.opacity(lifted.contains(page ?? "") ? 0.96 : 0).frame(height: 0).background(
                Color.deep.opacity(lifted.contains(page ?? "") ? 0.96 : 0), ignoresSafeAreaEdges: .top
            ).allowsHitTesting(false)
        }
        .overlay(alignment: .topLeading) {
            if !lifted.contains(page ?? "") {
                VStack(alignment: .leading, spacing: 9) {
                    VStack(alignment: .leading, spacing: 1) {
                        Text(When.full.string(from: Feed.shared.now)).font(.fig(17, .semibold))
                        Text("Forecast issued \(Feed.shared.issuedAt)").font(.fig(13, .medium))
                    }
                    HStack(spacing: 6) {
                        ForEach(["brief"] + store.saved, id: \.self) {
                            Capsule().frame(width: page == $0 ? 16 : 6, height: 6).opacity(page == $0 ? 1 : 0.4)
                        }
                    }.accessibilityHidden(true)
                }.foregroundStyle(.white).shadow(color: .deeper.opacity(0.5), radius: 5).padding(.horizontal, 20)
                    .padding(
                        .top, 4
                    ).padding(.bottom, 14).frame(maxWidth: .infinity, alignment: .leading).background {
                        // Large words reach over the map's own marks. Small ones have to read on a pale sky, but must not dull the map's colours.
                        if type.isAccessibilitySize {
                            Color.deeper.opacity(0.88).ignoresSafeArea(edges: .top)
                        } else if page != "brief" {
                            LinearGradient(
                                stops: [
                                    .init(color: .deeper.opacity(0.8), location: 0),
                                    .init(color: .deeper.opacity(0.62), location: 0.7),
                                    .init(color: .clear, location: 1),
                                ], startPoint: .top, endPoint: .bottom
                            ).ignoresSafeArea(edges: .top)
                        }
                    }.allowsHitTesting(false).transition(.opacity)
            }
        }
        .sensoryFeedback(.impact(weight: .light), trigger: page).environment(\.colorScheme, .dark)
    }
}

extension View {
    func onLift(_ f: @escaping (Bool) -> Void) -> some View {
        onScrollGeometryChange(for: Bool.self) {
            $0.contentOffset.y > 60
        } action: { _, up in
            f(up)
        }
    }
}

/// Every saved water at once, in four sentences at most. Each sentence rests on a figure in the feed.
struct BriefPage: View {
    let go: (String) -> Void, open: (Target) -> Void
    @Environment(Store.self) private var store
    private var lines: [String] {
        let f = Feed.shared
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
        _ = f
        return out
    }
    var body: some View {
        let ps = store.heads
        let up = ps.filter { ($0.days[0].level?.depth ?? 0) > 0.3 }.count
        let n = NumberFormatter()
        let _ = {
            n.numberStyle = .spellOut
            n.locale = Locale(identifier: "en_GB")
        }()
        let say = { (i: Int) in n.string(from: i as NSNumber) ?? "\(i)" }
        let h = When.cal.component(.hour, from: Feed.shared.now)
        ScrollView {
            VStack(spacing: 0) {
                StillMap(points: ps).frame(height: 330)
                VStack(alignment: .leading, spacing: 12) {
                    if let a = ps.first(where: { $0.official != nil }) {
                        Button {
                            open(Target(id: a.id))
                        } label: {
                            AdviceLine(head: a, named: true)
                        }.buttonStyle(.plain)
                    }
                    Notice(dark: true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Good \(h < 12 ? "morning" : h < 18 ? "afternoon" : "evening")").font(.fig(16, .medium))
                            .foregroundStyle(Color.foamDim)
                        Text(
                            ps.isEmpty
                                ? "Save a water to start your briefing."
                                : "\(up == 0 ? "None" : say(up).capitalized) of your \(say(ps.count)) waters \(up == 1 ? "is" : "are") at moderate risk or higher today."
                        ).font(.fig(27, .bold)).tracking(-0.5).fixedSize(horizontal: false, vertical: true)
                    }
                    Text(lines.joined(separator: " ")).font(.fig(17)).lineSpacing(4).fixedSize(
                        horizontal: false, vertical: true)
                    VStack(spacing: 0) {
                        ForEach(Array(ps.enumerated()), id: \.element.id) { i, p in
                            if i > 0 { Color.foam.opacity(0.16).frame(height: 1) }
                            Button {
                                go(p.id)
                            } label: {
                                Beside {
                                    VStack(alignment: .leading) {
                                        Text(p.title).font(.fig(16.5, .semibold))
                                        Text(p.sub ?? p.area ?? "").font(.fig(13)).foregroundStyle(Color.foamDim)
                                    }.multilineTextAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading)
                                    Text(p.official != nil ? "Official advice" : p.days[0].level?.word ?? p.phrase(0))
                                        .font(.fig(15, .semibold)).foregroundStyle(p.ink(0, true))
                                    Marks(days: p.days, height: 18).frame(width: 74)
                                }.padding(.vertical, 8).frame(minHeight: 62).contentShape(.rect)
                            }.buttonStyle(.plain)
                        }
                    }.padding(.horizontal, 14).background(Color.foam.opacity(0.09), in: .rect(cornerRadius: 16))
                    Text(
                        "Each level is for a whole day and covers sewage spills only."
                    ).font(.fig(13)).foregroundStyle(Color.foamDim)
                }.foregroundStyle(Color.foam).padding(.horizontal, 20).padding(.top, 16).padding(.bottom, 120).frame(
                    maxWidth: .infinity, alignment: .leading
                ).background(LinearGradient(colors: [.deep, .deeper], startPoint: .top, endPoint: .bottom)).background(
                    alignment: .top
                ) { Wave().fill(Color.deep).frame(height: 24).offset(y: -22) }
            }
        }.scrollIndicators(.hidden)
    }
}

struct WaterPage: View {
    let head: Head, open: (Target) -> Void
    @State private var day = 0
    @State private var at = 0
    @State private var place: Place?
    @State private var hours: [Hour] = []
    /// The place at the day shown here, and at the buoy's hour while the buoy is on that day.
    private var chosen: Target {
        let h = at > 0 && hours.indices.contains(at) && hours[at].day == head.days[day].date ? hours[at] : nil
        return Target(id: head.id, day: day, hour: h.flatMap { Int($0.hh) })
    }
    var body: some View {
        ScrollView {
            VStack(spacing: 0) {
                Hero(id: head.id, hour: hours.indices.contains(at) ? hours[at] : nil, light: place?.hourly?.light ?? [])
                    .frame(height: 420).overlay(alignment: .bottom) {
                        // So that the name reads on pale sand too.
                        LinearGradient(colors: [.clear, .deeper.opacity(0.75)], startPoint: .top, endPoint: .bottom)
                            .frame(height: 220)
                    }.overlay(alignment: .bottomLeading) {
                        VStack(alignment: .leading, spacing: 0) {
                            Text(head.title).font(.fig(32, .bold)).tracking(-0.6)
                            Text(head.sub ?? head.area ?? "").font(.fig(17))
                        }.foregroundStyle(.white).shadow(color: .deeper.opacity(0.7), radius: 7).padding(20).padding(
                            .bottom, 44)
                    }.onTapGesture { open(chosen) }
                VStack(alignment: .leading, spacing: 14) {
                    if head.official != nil {
                        Button {
                            open(chosen)
                        } label: {
                            AdviceLine(head: head)
                        }.buttonStyle(.plain)
                    }
                    Notice(dark: true)
                    VStack(alignment: .leading, spacing: 0) {
                        Text(head.phrase(day)).font(.fig(42, .bold)).tracking(-1.2).foregroundStyle(head.ink(day, true))
                            .contentTransition(.opacity)
                        Text(
                            head.every_day
                                ?? (head.official != nil
                                    ? "The forecast covers sewage spills only: \(head.days[day].level.map { "\($0.rawValue) risk" } ?? "no forecast")"
                                    : head.days[day].level == nil
                                        ? "No level was made for this day."
                                        : "from sewage spills, all \(day == 0 ? "today" : Feed.shared.name(head.days[day].date, long: true))")
                        ).font(.fig(16)).foregroundStyle(Color.foamDim)
                    }.accessibilityElement(children: .combine)
                    if head.every_day == nil { FiveDays(days: head.days, on: $day) }
                    if let p = place {
                        Text(p.days[day].why.first ?? "").font(.fig(16.5)).fixedSize(horizontal: false, vertical: true)
                        Readings(place: p, hours: hours).padding(.horizontal, -20)
                        VStack(spacing: 0) { ForEach(p.briefing) { SentenceRow(s: $0) } }.font(.fig(16))
                    }
                    if place == nil && !Feed.shared.canOpen(head.id) {
                        Text("The readings for this water are not on the phone. They need a signal once.")
                            .foregroundStyle(Color.foamDim)
                    }
                    Button {
                        open(chosen)
                    } label: {
                        Text("Hour by hour at \(head.title)").font(.fig(17, .semibold)).frame(
                            maxWidth: .infinity, minHeight: 50)
                    }.buttonStyle(.plain).background(Color.foam.opacity(0.13), in: .rect(cornerRadius: 12))
                }.foregroundStyle(Color.foam).padding(.horizontal, 20).padding(.top, 26).padding(.bottom, 120).frame(
                    maxWidth: .infinity, alignment: .leading
                ).background(LinearGradient(colors: [.deep, .deeper], startPoint: .top, endPoint: .bottom))
                    .background(alignment: .top) { Wave().fill(Color.deep).frame(height: 24).offset(y: -22) }.overlay(
                        alignment: .top
                    ) { if hours.count > 1 { WaveBuoy(hours: Array(hours.prefix(25)), at: $at).offset(y: -26) } }
            }
        }.scrollIndicators(.hidden)
            .task {
                place = Feed.shared.place(head.id)
                if let p = place { hours = Feed.shared.hours(p) }
            }
            .onChange(of: at) { _, i in
                if hours.indices.contains(i), let d = head.days.firstIndex(where: { $0.date == hours[i].day }), d != day
                {
                    withAnimation(.snappy) { day = d }
                }
            }
    }
}

/// Slides over the next 24 hours on the wave itself. The hour moves the weather and the light, midnight moves the level.
struct WaveBuoy: View {
    let hours: [Hour]
    @Binding var at: Int
    @State private var held = false
    var body: some View {
        GeometryReader { g in
            let w = g.size.width - 116
            let n = max(1, hours.count - 1)
            let i = min(at, n)
            let h = hours[i]
            let x = 58 + w * CGFloat(i) / CGFloat(n)
            ZStack(alignment: .topLeading) {
                if let m = hours.firstIndex(where: { $0.day != hours[0].day }) {
                    VStack(spacing: 2) {
                        Text(When.short.string(from: hours[m].t)).font(.fig(11, .semibold))
                        Rectangle().frame(width: 1, height: 18).opacity(0.6)
                    }.foregroundStyle(.white).shadow(radius: 3).position(x: 58 + w * CGFloat(m) / CGFloat(n), y: 8)
                }
                Buoy {
                    Text(
                        i == 0
                            ? "Now \(h.air?.whole ?? "–")°"
                            : "\(h.hh):00  \(h.air?.whole ?? "–")°  \((h.rain ?? 0) >= 0.05 ? String(format: "%.1f mm", h.rain!) : "\(h.wind?.whole ?? "–") km/h")"
                    )
                }.scaleEffect(held ? 1.06 : 1).position(x: x, y: 24)
            }.contentShape(.rect).gesture(
                DragGesture(minimumDistance: 4).onChanged { v in
                    guard held || abs(v.translation.width) > abs(v.translation.height) else { return }
                    held = true
                    at = min(n, max(0, Int(((v.location.x - 58) / w * CGFloat(n)).rounded())))
                }.onEnded { _ in held = false })
        }.frame(height: 48).dynamicTypeSize(...DynamicTypeSize.xLarge).sensoryFeedback(.selection, trigger: at)
            .accessibilityElement().accessibilityLabel("Hour").accessibilityValue(
                "\(hours[min(at, hours.count - 1)].hh):00"
            ).accessibilityAdjustableAction { d in at = min(hours.count - 1, max(0, at + (d == .increment ? 1 : -1))) }
    }
}
struct FiveDays: View {
    let days: [DayLevel]
    @Binding var on: Int
    var body: some View {
        VStack(spacing: 5) {
            HStack(spacing: 0) {
                ForEach(Array(days.enumerated()), id: \.offset) { i, d in
                    Button {
                        withAnimation(.snappy) { on = i }
                    } label: {
                        Text(Feed.shared.name(d.date)).font(.fig(14.5, on == i ? .semibold : .regular)).foregroundStyle(
                            on == i ? Color.foam : .foamDim
                        ).lineLimit(1).minimumScaleFactor(0.5).frame(
                            maxWidth: .infinity, minHeight: 44, alignment: .leading
                        ).contentShape(.rect)
                    }.buttonStyle(.plain).accessibilityLabel(
                        "\(Feed.shared.name(d.date, long: true)), \(d.level?.rawValue ?? "no forecast")")
                }
            }
            Marks(days: days, selected: on)
        }.sensoryFeedback(.selection, trigger: on)
    }
}

struct Readings: View {
    let place: Place, hours: [Hour]
    @Environment(\.dynamicTypeSize) private var type
    private struct Card: Identifiable {
        let id, value, unit, note, kind: String
        let art: AnyView
    }
    private func spark(_ v: [Double?], lo: Double, hi: Double, dash: Bool = false) -> some View {
        Canvas { g, s in
            var p = Path()
            var on = false
            for (i, x) in v.enumerated() {
                guard let x else {
                    on = false
                    continue
                }
                let q = CGPoint(
                    x: Double(i) / Double(max(1, v.count - 1)) * s.width,
                    y: 3 + (1 - (x - lo) / max(0.001, hi - lo)) * (s.height - 6))
                if on { p.addLine(to: q) } else { p.move(to: q) }
                on = true
            }
            g.stroke(
                p, with: .color(dash ? .foam.opacity(0.7) : Color(hex: 0xa9e6e5)),
                style: StrokeStyle(lineWidth: dash ? 1.2 : 2, lineJoin: .round, dash: dash ? [1, 3] : []))
        }
    }
    private var cards: [Card] {
        var out: [Card] = []
        let h = place.head
        if let w = h.water {
            out.append(
                Card(
                    id: "Water", value: w.kind == "measured" ? String(format: "%.1f", w.c) : w.c.whole, unit: "°C",
                    note: w.within.map { "Typically within \($0.whole) °C" } ?? "", kind: w.kind,
                    art: AnyView(
                        GeometryReader { g in
                            ZStack(alignment: .leading) {
                                Capsule().fill(Color.foam.opacity(0.14))
                                Capsule().fill(Color.rain).frame(width: g.size.width * 0.6)
                                Circle().fill(.white).frame(width: 13).offset(
                                    x: g.size.width * min(1, max(0, w.c / 25)) - 6)
                            }.frame(height: 8).frame(maxHeight: .infinity)
                        })))
        }
        if let g = place.gauge {
            let v = g.series?.mm ?? []
            let k = v.compactMap { $0 }
            let c = g.change_24h_mm
            out.append(
                Card(
                    id: g.water == "lake" ? "Lake level" : "River level", value: String(format: "%.2f", g.m), unit: "m",
                    note: g.stale
                        ? "Last reading \(When.stampF.string(from: When.date(g.at)))"
                        : c.map {
                            abs($0) < 20
                                ? "Steady since yesterday"
                                : "\(abs($0 / 10).whole) cm \($0 > 0 ? "higher" : "lower") than yesterday"
                        } ?? "At \(When.hm.string(from: When.date(g.at)))", kind: "measured",
                    art: AnyView(spark(v, lo: k.min() ?? 0, hi: max((k.min() ?? 0) + 60, k.max() ?? 1)))))
        }
        if let now = hours.first {
            let d = Array(hours.prefix(24))
            let top = max(30, d.compactMap(\.gust).max() ?? 30)
            let b = d.max { ($0.gust ?? 0) < ($1.gust ?? 0) }!
            out.append(
                Card(
                    id: "Wind", value: now.wind?.whole ?? "–", unit: "km/h",
                    note: "Gusts to \(b.gust?.whole ?? "–") at \(b.hh):00", kind: "forecast",
                    art: AnyView(
                        ZStack {
                            spark(d.map(\.gust), lo: 0, hi: top, dash: true)
                            spark(d.map(\.wind), lo: 0, hi: top)
                        })))
        }
        if let r = place.rain {
            let d = Array(r.days.suffix(12))
            let top = max(4, d.map { $0.fallen ?? $0.ahead ?? 0 }.max() ?? 4)
            let sum = r.days.compactMap(\.fallen).suffix(3).reduce(0, +)
            out.append(
                Card(
                    id: "Rain, last 3 days", value: sum < 0.5 ? "Under 1" : sum.whole, unit: "mm",
                    note: "Fallen, then forecast", kind: "estimate",
                    art: AnyView(
                        HStack(alignment: .bottom, spacing: 3) {
                            ForEach(d, id: \.date) { x in
                                let v = max(1.5, (x.fallen ?? x.ahead ?? 0) / top * 38)
                                if x.fallen != nil {
                                    RoundedRectangle(cornerRadius: 1.5).fill(Color.rain).frame(height: v)
                                } else {
                                    RoundedRectangle(cornerRadius: 1.5).stroke(Color.rain).frame(height: v)
                                }
                            }
                        }.frame(maxHeight: .infinity, alignment: .bottom))))
        }
        if let l = place.hourly?.light.first(where: { $0.date == Feed.shared.today }) {
            let a = When.mins(l.sunrise)
            let b = When.mins(l.sunset)
            let n = Double(
                When.cal.component(.hour, from: Feed.shared.now) * 60
                    + When.cal.component(.minute, from: Feed.shared.now))
            out.append(
                Card(
                    id: "Daylight", value: l.sunset, unit: "",
                    note: n < a
                        ? "Sunrise \(l.sunrise)"
                        : n < b ? "Sunset in \(Int(b - n) / 60) h \(Int(b - n) % 60) min" : "The sun has set",
                    kind: "calculated",
                    art: AnyView(
                        Canvas { g, s in
                            let X = { (t: Double) in t / 1440 * s.width }
                            let f = (n - a) / (b - a)
                            g.stroke(
                                Path {
                                    $0.move(to: CGPoint(x: 0, y: 36))
                                    $0.addLine(to: CGPoint(x: s.width, y: 36))
                                }, with: .color(.foam))
                            g.stroke(
                                Path {
                                    $0.move(to: CGPoint(x: X(a), y: 36))
                                    $0.addQuadCurve(
                                        to: CGPoint(x: X(b), y: 36), control: CGPoint(x: X((a + b) / 2), y: -24))
                                }, with: .color(.foamDim), style: StrokeStyle(lineWidth: 1, dash: [2, 3]))
                            let y = f > 0 && f < 1 ? 36 - sin(.pi * f) * 30 : 40
                            g.fill(
                                Path(ellipseIn: CGRect(x: X(n) - 5, y: y - 5, width: 10, height: 10)),
                                with: .color(Color(hex: 0xffd98a)))
                        })))
        }
        if let u = place.upstream {
            let d = h.discharging
            out.append(
                Card(
                    id: "Upstream", value: d.map { $0 == 0 ? "None" : "\($0)" } ?? "Not known", unit: "",
                    note: d == nil ? "No current feed" : "discharging", kind: d == nil ? "unknown" : "reported",
                    art: AnyView(
                        LazyVGrid(columns: Array(repeating: GridItem(.fixed(10), spacing: 4), count: 9), spacing: 5) {
                            ForEach(Array(u.prefix(18).enumerated()), id: \.offset) { _, x in
                                if x.mark == "spilling" {
                                    Circle().fill(Level.high.fill(true))
                                } else {
                                    Circle().stroke(
                                        Color.foamDim,
                                        style: StrokeStyle(lineWidth: 1.5, dash: x.mark == "unknown" ? [2, 2] : []))
                                }
                            }
                        })))
        }
        return out
    }
    var body: some View {
        ScrollView(.horizontal) {
            HStack(spacing: 10) {
                ForEach(cards) { c in
                    VStack(alignment: .leading, spacing: 3) {
                        Text(c.id).font(.fig(13.5, .medium)).foregroundStyle(Color.foamDim)
                        HStack(alignment: .firstTextBaseline, spacing: 4) {
                            Text(c.value).font(.fig(26, .semibold)).tracking(-0.4)
                            Text(c.unit).font(.fig(14, .medium))
                        }
                        c.art.frame(height: 42)
                        Text(c.note).font(.fig(13)).lineLimit(type.isAccessibilitySize ? 4 : 2, reservesSpace: true)
                        KindTag(kind: c.kind)
                    }.padding(13).frame(width: type.isAccessibilitySize ? 290 : 160, alignment: .leading).background(
                        Color.foam.opacity(0.09), in: .rect(cornerRadius: 16)
                    ).accessibilityElement(children: .combine)
                }
            }.padding(.horizontal, 20).scrollTargetLayout()
        }.scrollTargetBehavior(.viewAligned).scrollIndicators(.hidden)
    }
}
