import SwiftUI

@main struct SwimSignalApp: App {
    @State private var store = Store()
    init() {
        // The map is read on another thread while the first screen is being set up.
        DispatchQueue.global(qos: .userInitiated).async { _ = Land.shared }
        Font.register()
    }
    var body: some Scene { WindowGroup { Root().environment(store).tint(Color(0x0b6e78, 0x8fdadb)) } }
}

/// What the phone keeps: saved waters, watched swims and the journal. No account, no health data, nothing sent.
@Observable final class Store {
    struct Swim: Codable, Identifiable {
        var id = UUID()
        let place: String
        let at: Date
        let minutes: Int
        let felt: Double?
        let note: String
        let photo: Data?
        let shown: String
    }
    struct Watch: Codable, Hashable {
        let id, day, hh: String
        let was: String
    }
    var saved: [String] { didSet { keep() } }
    var swims: [Swim] { didSet { keep() } }
    var watched: [Watch] { didSet { keep() } }
    private struct Kept: Codable {
        var saved: [String]
        var swims: [Swim]
        var watched: [Watch]
    }
    private static let file = URL.documentsDirectory.appending(path: "kept.json")
    init() {
        let k = (try? Data(contentsOf: Self.file)).flatMap { try? JSONDecoder().decode(Kept.self, from: $0) }
        saved =
            k?.saved ?? ["wharfe-burnsall", "bw-ukd1203-45650", "grasmere", "avon-warleigh-weir", "thames-port-meadow"]
        swims = k?.swims ?? []
        watched = k?.watched ?? []
    }
    private func keep() {
        try? JSONEncoder().encode(Kept(saved: saved, swims: swims, watched: watched)).write(
            to: Self.file, options: [.atomic, .completeFileProtection])
    }
    var heads: [Head] { saved.compactMap { Feed.shared.by[$0] } }
    func toggle(_ id: String) { if let i = saved.firstIndex(of: id) { saved.remove(at: i) } else { saved.append(id) } }
}

enum Tab: String { case today, explore, plan, waters, journal }
struct Target: Hashable {
    let id: String
    var day: Int = 0
    var hour: Int? = nil
}

struct Root: View {
    // `simctl launch ... -tab explore` and `-place <id> -day 1 -hour 9` open a screen directly, for screenshots.
    @State private var tab = Tab(rawValue: UserDefaults.standard.string(forKey: "tab") ?? "") ?? .today
    @State private var opened: Target? = {
        let d = UserDefaults.standard
        return d.string(forKey: "place").map {
            Target(
                id: $0, day: d.integer(forKey: "day"),
                hour: d.object(forKey: "hour") == nil ? nil : d.integer(forKey: "hour"))
        }
    }()
    var body: some View {
        if UserDefaults.standard.bool(forKey: "widgets") {
            Gallery()
        } else {
            TabView(selection: $tab) {
                Today(open: { opened = $0 }).tabItem { Label("Today", systemImage: "water.waves") }.tag(Tab.today)
                    .toolbarColorScheme(
                        .dark, for: .tabBar)
                Explore(open: { opened = $0 }).tabItem { Label("Explore", systemImage: "map") }.tag(Tab.explore)
                    .toolbarColorScheme(.dark, for: .tabBar)
                Plan(open: { opened = $0 }).tabItem { Label("Plan", systemImage: "calendar") }.tag(Tab.plan)
                Waters(open: { opened = $0 }).tabItem { Label("My Waters", systemImage: "bookmark") }.tag(Tab.waters)
                Journal().tabItem { Label("Journal", systemImage: "book.closed") }.tag(Tab.journal)
            }.fullScreenCover(item: $opened) { PlaceScreen(target: $0) }
        }
    }
}
extension Target: Identifiable {}

struct Photo: View {
    let id: String
    var body: some View {
        GeometryReader { g in
            if let i = Feed.image(id) {
                Image(uiImage: i).resizable().scaledToFill().frame(width: g.size.width, height: g.size.height).clipped()
            } else {
                LinearGradient(
                    colors: [Color(hex: 0xa9c9cb), Color(hex: 0x0b6e78), .deep], startPoint: .topLeading,
                    endPoint: .bottomTrailing)
            }
        }
    }
}

/// The photo in an hour's light: darker outside daylight, flatter under cloud, with rain drawn when rain is forecast.
struct Hero: View {
    let id: String, hour: Hour?, light: [Hourly.Light]
    @Environment(\.accessibilityReduceMotion) private var still
    private var day: Double {
        guard let h = hour, let l = light.first(where: { $0.date == h.day }) else { return 1 }
        let t = (Double(h.hh) ?? 12) * 60
        let a = When.mins(l.first)
        let b = When.mins(l.sunrise) + 45
        let c = When.mins(l.sunset) - 45
        let d = When.mins(l.last)
        return t <= a || t >= d ? 0 : t < b ? (t - a) / (b - a) : t > c ? (d - t) / (d - c) : 1
    }
    var body: some View {
        let f = day
        let cloud = (hour?.cloud ?? 0) / 100
        let wet = hour?.rain ?? 0
        Photo(id: id).saturation(0.55 + 0.45 * f - 0.3 * cloud).overlay(Color(hex: 0x06263a).opacity(0.62 * (1 - f)))
            .overlay { if wet >= 0.1 && !still { Rainfall(amount: min(1, 0.25 + wet / 4)) } }
            .overlay(alignment: .top) {
                LinearGradient(colors: [.deeper.opacity(0.6), .clear], startPoint: .top, endPoint: .bottom).frame(
                    height: 130)
            }.animation(.easeOut(duration: 0.3), value: f).clipped()
    }
}
struct Rainfall: View {
    let amount: Double
    var body: some View {
        TimelineView(.animation) { t in
            Canvas { g, s in
                let now = t.date.timeIntervalSinceReferenceDate
                var p = Path()
                for i in 0..<Int(amount * 150) {
                    let a = Double(i * 7919 % 997) / 997
                    let b = Double(i * 104729 % 991) / 991
                    let v = 0.6 + a
                    let y = (b + now * 1.1 * v).truncatingRemainder(dividingBy: 1.05) * s.height
                    let x = (a * 13.7).truncatingRemainder(dividingBy: 1) * s.width
                    p.move(to: CGPoint(x: x, y: y))
                    p.addLine(to: CGPoint(x: x - 2 * v, y: y + 13 * v))
                }
                g.stroke(p, with: .color(.white.opacity(0.42)), lineWidth: 1)
            }
        }.allowsHitTesting(false).accessibilityHidden(true)
    }
}

struct KindTag: View {
    let kind: String
    var body: some View {
        let solid = kind == "measured" || kind == "official"
        Text(
            [
                "measured": "Measured", "calculated": "Calculated", "reported": "Reported", "forecast": "Forecast",
                "estimate": "Estimate", "unknown": "Not known",
            ][kind] ?? kind
        ).font(.fig(11.5, .semibold)).padding(.horizontal, 7).padding(.vertical, 2).foregroundStyle(
            solid ? Color.deeper : .foamDim
        ).background(solid ? Color(hex: 0xa9e6e5) : .clear, in: RoundedRectangle(cornerRadius: 6)).overlay {
            if !solid { RoundedRectangle(cornerRadius: 6).stroke(Color.foamDim, lineWidth: 1) }
        }
    }
}

struct SentenceRow: View {
    let s: Sentence
    @State private var on = false
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Button {
                withAnimation(.snappy) { on.toggle() }
            } label: {
                HStack {
                    Text(s.text).multilineTextAlignment(.leading)
                    Spacer(minLength: 10)
                    Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Color.foamDim)
                        .rotationEffect(.degrees(on ? 90 : 0))
                }.padding(.vertical, 9).contentShape(.rect)
            }.buttonStyle(.plain).frame(minHeight: 44)
            if on {
                HStack(alignment: .firstTextBaseline, spacing: 9) {
                    KindTag(kind: s.relation)
                    Text(
                        [
                            s.evidence.source, s.evidence.what,
                            s.evidence.at.map { When.stampF.string(from: When.date($0)) },
                        ].compactMap { $0 }.joined(separator: ". ") + "."
                    ).font(.fig(13.5)).foregroundStyle(Color.foamDim)
                }.padding(.bottom, 8)
            }
        }.overlay(alignment: .top) { Color.foam.opacity(0.2).frame(height: 1) }
    }
}

struct AdviceLine: View {
    let head: Head
    var body: some View {
        Text(
            "\(head.official?.brief?.components(separatedBy: " · ").first ?? "Official advice is in place"). Read it first."
        ).font(.fig(16, .semibold)).foregroundStyle(Color(hex: 0x3a2a05)).frame(
            maxWidth: .infinity, alignment: .leading
        ).padding(13).padding(.leading, 5).background(Color(hex: 0xfff4dc)).overlay(alignment: .leading) {
            Color(hex: 0xc2302f).frame(width: 5)
        }.clipShape(.rect(cornerRadius: 12))
    }
}
