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
    /// Nothing done while a situation is on is written down, and going back to live reads the file again.
    private(set) var situation = Situation.live
    private var writes = true
    var saved: [String] { didSet { keep() } }
    var swims: [Swim] { didSet { keep() } }
    var watched: [Watch] { didSet { keep() } }
    /// A sheet is open that must not be thrown away.
    var busy = false
    private(set) var moment = Feed.shared.moment
    /// The app comes back after hours in the background: the day and the age of the forecast are worked out again.
    func wake() {
        let m = Feed.shared.moment
        guard m != moment, !busy else { return }
        moment = m
        Feed.shared.set(situation, saved: saved)
    }
    private struct Kept: Codable {
        var saved: [String]
        var swims: [Swim]
        var watched: [Watch]
    }
    /// `-kept name` keeps to another file and `-fresh YES` begins it again, so that a test leaves the person's own alone.
    private static let file: URL = {
        let name = UserDefaults.standard.string(forKey: "kept").map { "kept-\($0.filter(\.isLetter))" }
        let f = URL.documentsDirectory.appending(path: "\(name ?? "kept").json")
        if name != nil && UserDefaults.standard.bool(forKey: "fresh") { try? FileManager.default.removeItem(at: f) }
        return f
    }()
    /// A test or a screenshot begins with some waters saved. A person begins with none, and chooses.
    static let demo = Live.off || UserDefaults.standard.string(forKey: "kept") != nil
    private static var examples: [String] {
        guard demo else { return [] }
        return ["wharfe-burnsall", "bw-ukd1203-45650", "grasmere", "avon-warleigh-weir", "thames-port-meadow"]
    }
    /// A place opened for the first time needs its file. If the website has moved on to a newer reading, take that.
    func bring(_ id: String) async {
        await Live.fetch(id, issued: Feed.shared.issuedRaw)
        if Feed.shared.lacks(id) { await refresh(also: id) }
    }
    init() {
        let k = Self.read()
        saved = k.saved
        swims = k.swims
        watched = k.watched
        Live.shared.set(saved, forKey: "saved")  // for the widget, before anything is changed
        if let s = UserDefaults.standard.string(forKey: "scene").flatMap(Situation.init), s != .live { set(s) }
    }
    func set(_ s: Situation) {
        writes = false
        if situation != .live {
            let was = Self.read()
            (saved, swims, watched) = (was.saved, was.swims, was.watched)
        }
        situation = s
        if let f = s.first { saved = [f] + saved.filter { $0 != f } }
        Feed.shared.set(s, saved: saved)
        writes = s == .live
    }
    private static func read() -> Kept {
        (try? Data(contentsOf: file)).flatMap { try? JSONDecoder().decode(Kept.self, from: $0) }
            ?? Kept(saved: examples, swims: [], watched: [])
    }
    /// Asks for a newer forecast. The screens are drawn again only when one has arrived.
    func refresh(also: String? = nil) async {
        let wanted = saved + watched.map(\.id) + [also].compactMap { $0 }
        guard !busy, await Live.refresh(saved: wanted, newerThan: Feed.shared.issuedRaw) else { return }
        Feed.shared.reload(saved: saved)
        moment = Feed.shared.moment
    }
    private func keep() {
        Live.shared.set(saved, forKey: "saved")
        guard writes else { return }
        try? JSONEncoder().encode(Kept(saved: saved, swims: swims, watched: watched)).write(
            to: Self.file, options: [.atomic, .completeFileProtection])
    }
    var heads: [Head] { saved.compactMap { Feed.shared.by[$0] } }
    func toggle(_ id: String) {
        if let i = saved.firstIndex(of: id) {
            saved.remove(at: i)
        } else {
            saved.append(id)
            // So that it opens with no signal, like the others.
            Task { await Live.fetch(id, issued: Feed.shared.issuedRaw) }
        }
    }
}

enum Tab: String { case today, plan, explore, journal }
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
    @Environment(Store.self) private var store
    @Environment(\.scenePhase) private var active
    @State private var refused = false
    /// Shown once, to a person who has saved nothing yet.
    @State private var welcome =
        UserDefaults.standard.bool(forKey: "welcome") || (!UserDefaults.standard.bool(forKey: "welcomed") && !Store.demo)
    /// The table of changes and watched swims, `-tab waters` in a test. What it opens waits until it has gone.
    @State private var table = UserDefaults.standard.string(forKey: "tab") == "waters"
    @State private var after: (() -> Void)?
    @State private var choosing = false
    @State private var chosen: Situation?
    /// The phone's own appearance, which the screens over the dark tabs go back to.
    private var phone: ColorScheme { UIScreen.main.traitCollection.userInterfaceStyle == .dark ? .dark : .light }
    private func open(_ t: Target) { if Feed.shared.canOpen(t.id) { opened = t } else { refused = true } }
    private var allowed: Binding<Target?> {
        Binding(get: { opened.flatMap { Feed.shared.canOpen($0.id) ? $0 : nil } }, set: { opened = $0 })
    }
    var body: some View {
        if UserDefaults.standard.bool(forKey: "widgets") {
            Gallery().preferredColorScheme(.dark)
        } else {
            TabView(selection: $tab) {
                Today(open: open, more: { table = true }).tabItem { Label("My waters", systemImage: "bookmark") }
                    .tag(Tab.today)
                    .toolbarColorScheme(
                        .dark, for: .tabBar)
                Plan(open: open).tabItem { Label("Plan", systemImage: "calendar") }.tag(Tab.plan)
                Explore(open: open).tabItem { Label("Map", systemImage: "map") }.tag(Tab.explore)
                    .toolbarColorScheme(.dark, for: .tabBar)
                Journal().tabItem { Label("Journal", systemImage: "book.closed") }.tag(Tab.journal)
            }.id("\(store.situation) \(store.moment)")
                .onChange(of: active) { _, now in
                    guard now == .active, Feed.shared.moment != store.moment, !store.busy else { return }
                    opened = nil
                    store.wake()
                }
                .task(id: active) { if active == .active { await store.refresh() } }
                // White words in the status bar over the photographs and the map, which are dark in both appearances.
                .preferredColorScheme(tab == .today || tab == .explore ? .dark : phone)
                .fullScreenCover(item: allowed) { PlaceScreen(target: $0, phone: phone) }
                .sheet(
                    isPresented: $table,
                    onDismiss: {
                        after?()
                        after = nil
                    }
                ) {
                    Waters(
                        open: { t in
                            after = { open(t) }
                            table = false
                        },
                        settings: {
                            after = { choosing = true }
                            table = false
                        }
                    ).preferredColorScheme(phone).presentationDragIndicator(.visible)
                }
                .sheet(
                    isPresented: $choosing,
                    onDismiss: {
                        if let s = chosen {
                            chosen = nil
                            store.set(s)
                            tab = .today
                        }
                    }
                ) {
                    Situations(on: store.situation) {
                        chosen = $0
                        choosing = false
                    }.preferredColorScheme(phone)
                }
                .sheet(isPresented: $welcome, onDismiss: { UserDefaults.standard.set(true, forKey: "welcomed") }) {
                    Welcome { welcome = false }.preferredColorScheme(phone)
                }
                .alert("No signal", isPresented: $refused) {
                    Button("OK", role: .cancel) {}
                } message: {
                    Text(
                        "This place was not saved for use offline. The five-day levels in My waters and on the map still work."
                    )
                }
                .task {
                    // Asked for by a launch argument, and not on the phone.
                    if let t = opened, !Feed.shared.canOpen(t.id) {
                        opened = nil
                        try? await Task.sleep(for: .seconds(0.8))
                        refused = true
                    }
                }
        }
    }
}
extension Target: Identifiable {}

/// Old or offline, said in words at the top of every screen until it stops being true.
struct Notice: View {
    var dark = false
    var body: some View {
        if let t = Feed.shared.notice {
            Label(
                t, systemImage: Feed.shared.savedCopy || Feed.shared.past ? "clock.badge.exclamationmark" : "wifi.slash"
            ).font(.fig(14.5, .medium)).multilineTextAlignment(.leading).fixedSize(
                horizontal: false, vertical: true
            ).foregroundStyle(dark ? Color.foam : .ink).padding(.horizontal, 13).padding(.vertical, 10).frame(
                maxWidth: .infinity, alignment: .leading
            ).background(dark ? Color.foam.opacity(0.13) : .wash, in: .rect(cornerRadius: 12))
        }
    }
}
/// For development. A release has no such menu.
struct Situations: View {
    let on: Situation, choose: (Situation) -> Void
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            List {
                Section {
                    ForEach(Situation.allCases) { s in
                        Button {
                            choose(s)
                        } label: {
                            HStack {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(s.title).font(.fig(16.5, .semibold)).foregroundStyle(Color.ink)
                                    Text(s.says).font(.fig(14)).foregroundStyle(Color.dim)
                                }
                                Spacer()
                                if s == on { Image(systemName: "checkmark") }
                            }
                        }.accessibilityAddTraits(s == on ? .isSelected : [])
                    }
                } header: {
                    Text("Situation")
                } footer: {
                    Text(
                        "For development. Each one edits a copy of the forecast in memory. What you save, log or watch while one is on is not kept."
                    )
                }
            }.navigationTitle("Developer").navigationBarTitleDisplayMode(.inline).toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
            }
        }.presentationDetents([.medium, .large])
    }
}

/// Side by side, and one under another at the accessibility text sizes.
struct Beside<C: View>: View {
    var spacing: CGFloat = 8
    @Environment(\.dynamicTypeSize) private var type
    @ViewBuilder let content: C
    var body: some View {
        let l =
            type.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: spacing)) : AnyLayout(HStackLayout(spacing: spacing))
        l { content }
    }
}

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
        }.accessibilityElement().accessibilityLabel("Photograph of \(Feed.shared.by[id]?.title ?? "the water")")
            .accessibilityAddTraits(.isImage)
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
                Beside(spacing: 9) {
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
    /// Where the line stands among several waters it says which one.
    var named = false
    var body: some View {
        Text(
            named
                ? "\(head.title): official advice is in place. Read it first."
                : "\(head.official?.brief?.components(separatedBy: " · ").first ?? "Official advice is in place"). Read it first."
        ).font(.fig(16, .semibold)).foregroundStyle(Color(hex: 0x3a2a05)).frame(
            maxWidth: .infinity, alignment: .leading
        ).padding(13).padding(.leading, 5).background(Color(hex: 0xfff4dc)).overlay(alignment: .leading) {
            Color(hex: 0xc2302f).frame(width: 5)
        }.clipShape(.rect(cornerRadius: 12))
    }
}
