import Combine
import SwiftUI

/// The map of Great Britain kept in the app: Ordnance Survey relief, rivers and lakes. No map provider and no signal needed.
final class Land {
    static let shared = Land()
    struct Meta: Decodable {
        let west, north, zoom, tile: Double
        let tiles: [[Double]]
    }
    let meta: Meta
    private var tiles: [String: Image] = [:]
    var rivers: [(min: Double, max: Double, path: Path)] = []
    var lakes = Path()
    static func merc(_ lat: Double) -> Double { log(tan(.pi / 4 + lat * .pi / 360)) * 180 / .pi }
    static func unmerc(_ y: Double) -> Double { atan(exp(y * .pi / 180)) * 360 / .pi - 90 }
    init() {
        meta = Feed.read("map")!
        let raw =
            Feed.url("water", "json").flatMap { try? Data(contentsOf: $0) }.flatMap {
                try? JSONSerialization.jsonObject(with: $0)
            } as? [String: Any] ?? [:]
        func add(_ a: [NSNumber], _ p: inout Path, close: Bool) {
            var la = 0.0
            var lo = 0.0
            for i in stride(from: 0, to: a.count - 1, by: 2) {
                la += a[i].doubleValue
                lo += a[i + 1].doubleValue
                let q = CGPoint(x: lo / 1e4, y: -Self.merc(la / 1e4))
                if i == 0 { p.move(to: q) } else { p.addLine(to: q) }
            }
            if close { p.closeSubpath() }
        }
        for (lo, hi) in [(0.0, 45.0), (45, 120), (120, 1e4)] {
            var p = Path()
            for r in raw["r"] as? [[Any]] ?? [] {
                if let km = (r[1] as? NSNumber)?.doubleValue, km >= lo, km < hi, let a = r[2] as? [NSNumber] {
                    add(a, &p, close: false)
                }
            }
            rivers.append((lo, hi, p))
        }
        for l in raw["l"] as? [[Any]] ?? [] {
            for ring in l[2] as? [[NSNumber]] ?? [] { add(ring, &lakes, close: true) }
        }
    }
    func tile(_ r: Int, _ c: Int) -> Image? {
        let k = "dark-\(r)-\(c)"
        if let t = tiles[k] { return t }
        guard let u = Feed.url(k, "webp"), let i = UIImage(contentsOfFile: u.path) else { return nil }
        let t = Image(uiImage: i)
        tiles[k] = t
        return t
    }
}
struct Camera: Equatable {
    var lat = 53.9, lon = -2.5, z = 6.9
    var k: Double { 256 * pow(2, z) / 360 }
    func point(_ lat: Double, _ lon: Double, _ c: CGPoint) -> CGPoint {
        CGPoint(x: (lon - self.lon) * k + c.x, y: (Land.merc(self.lat) - Land.merc(lat)) * k + c.y)
    }
    mutating func pan(_ dx: Double, _ dy: Double) {
        lon = min(1.9, max(-7.6, lon - dx / k))
        lat = min(59, max(49.9, Land.unmerc(Land.merc(lat) + dy / k)))
    }
    static func fit(_ ps: [Head], _ s: CGSize) -> Camera {
        guard let a = ps.map(\.lon).min(), let b = ps.map(\.lon).max(), let c = ps.map(\.lat).min(),
            let d = ps.map(\.lat).max()
        else { return Camera() }
        let k = min(s.width / max(0.5, b - a), s.height / max(0.5, Land.merc(d) - Land.merc(c)))
        return Camera(lat: (c + d) / 2, lon: (a + b) / 2, z: min(9, max(5, log2(k * 360 / 256))))
    }
}
func drawLand(_ g: inout GraphicsContext, _ s: CGSize, _ cam: Camera, _ mid: CGPoint) {
    g.fill(Path(CGRect(origin: .zero, size: s)), with: .color(Color(hex: 0x06212b)))
    let L = Land.shared
    let m = L.meta
    let k = cam.k
    let sc = k / (256 * pow(2, m.zoom) / 360)
    let o = cam.point(m.north, m.west, mid)
    for t in m.tiles {
        let r = CGRect(
            x: o.x + t[1] * m.tile * sc, y: o.y + t[0] * m.tile * sc, width: t[2] * sc + 0.6, height: t[3] * sc + 0.6)
        if r.intersects(CGRect(origin: .zero, size: s)), let i = L.tile(Int(t[0]), Int(t[1])) { g.draw(i, in: r) }
    }
    let T = CGAffineTransform(a: k, b: 0, c: 0, d: k, tx: mid.x - cam.lon * k, ty: mid.y + Land.merc(cam.lat) * k)
    let grow = min(2.6, pow(2, (cam.z - 7.5) / 2.4))
    g.fill(L.lakes.applying(T), with: .color(Color(hex: 0x3f9fb8)), style: FillStyle(eoFill: true))
    for (i, r) in L.rivers.enumerated() where i > 0 || cam.z > 7.2 {
        g.stroke(
            r.path.applying(T), with: .color(Color(hex: 0x6cc9dd).opacity([0.45, 0.75, 0.95][i])),
            style: StrokeStyle(lineWidth: max(0.6, [0.7, 0.9, 1.4][i] * grow), lineCap: .round, lineJoin: .round))
    }
}
/// Where official advice is in place. A shape of its own, because the forecast's colour would speak for the wrong thing.
struct AdviceMark: Shape {
    func path(in r: CGRect) -> Path {
        Path {
            $0.move(to: CGPoint(x: r.midX, y: r.minY))
            $0.addLine(to: CGPoint(x: r.maxX, y: r.midY))
            $0.addLine(to: CGPoint(x: r.midX, y: r.maxY))
            $0.addLine(to: CGPoint(x: r.minX, y: r.midY))
            $0.closeSubpath()
        }
    }
    static let paper = Color(hex: 0xfff4dc), edge = Color(hex: 0xc2302f)
    static func draw(_ g: inout GraphicsContext, _ q: CGPoint, _ r: CGFloat, ring: Color) {
        let e = AdviceMark().path(in: CGRect(x: q.x - r, y: q.y - r, width: 2 * r, height: 2 * r))
        g.stroke(e, with: .color(ring), lineWidth: 6)
        g.fill(e, with: .color(paper))
        g.stroke(e, with: .color(edge), lineWidth: 3)
    }
}
struct StillMap: View {
    let points: [Head]
    var body: some View {
        Canvas { g, s in
            let c = Camera.fit(points, CGSize(width: s.width - 90, height: s.height - 190))
            let mid = CGPoint(x: s.width / 2, y: s.height / 2 + 24)
            drawLand(&g, s, c, mid)
            for p in points {
                let q = c.point(p.lat, p.lon, mid)
                if p.official != nil {
                    AdviceMark.draw(&g, q, 9, ring: .white)
                    continue
                }
                let e = Path(ellipseIn: CGRect(x: q.x - 7, y: q.y - 7, width: 14, height: 14))
                g.fill(e, with: .color(p.days[0].level?.fill(true) ?? .foamDim))
                g.stroke(e, with: .color(.white), lineWidth: 2)
            }
        }.accessibilityHidden(true)
    }
}

struct Explore: View {
    enum Layer: String, CaseIterable {
        case risk = "Risk"
        case wind = "Wind"
        case rain = "Rain"
        case air = "Air"
        case water = "Water"
        case level = "River level"
        var hourly: Bool { [.wind, .rain, .air].contains(self) }
    }
    let open: (Target) -> Void
    @State private var cam = Camera()
    @State private var from: Camera?
    @State private var zoomFrom: Double?
    @State private var layer = Layer(rawValue: UserDefaults.standard.string(forKey: "layer") ?? "") ?? .risk
    @State private var day = 0
    @State private var hour = Double(UserDefaults.standard.integer(forKey: "hourAhead"))
    @State private var sel: Head?
    @State private var playing = false
    @State private var query = ""
    @State private var searching = false
    @State private var listing = false
    @FocusState private var typing: Bool
    private let f = Feed.shared, clock = Timer.publish(every: 0.17, on: .main, in: .common).autoconnect()
    private var i0: Int { max(0, Int(f.now.timeIntervalSince(When.date(f.hours.start)) / 3600)) }
    private var n: Int { (f.hours.places.values.first?.wind.count ?? 1) - i0 }
    private var hi: Int { min(n - 1, max(0, Int(hour))) }
    private var t: Date { When.date(f.hours.start).addingTimeInterval(Double(i0 + hi) * 3600) }
    private func value(_ p: Head, _ l: Layer) -> Double? {
        let h = f.hours.places[p.id]
        let i = i0 + hi
        switch l {
        case .wind: return h?.wind[i] ?? nil
        case .rain: return h?.rain[i] ?? nil
        case .air: return h?.air[i] ?? nil
        case .water: return p.water?.c
        case .level: return p.river?.change_24h_mm
        case .risk: return nil
        }
    }
    private func colour(_ v: Double, _ l: Layer) -> Color {
        let s: [(Double, UInt32)] =
            l == .rain
            ? [(0, 0x8eb0b3), (0.1, 0xa9d4ee), (0.5, 0x6db3e2), (2, 0x3f86cf), (4, 0x5b5fd0)]
            : l == .air
                ? [(-9, 0x8fb8ff), (0, 0xa8d8f0), (5, 0xbfe6c8), (10, 0xf3dc8a), (15, 0xf5a65b)]
                : [(-9, 0x8fb8ff), (4, 0x86c8f0), (6, 0x7fdcd6), (8, 0xb8e08a), (12, 0xf3cf6b)]
        return Color(hex: s.last { v >= $0.0 }?.1 ?? s[0].1)
    }
    private func mid(_ s: CGSize) -> CGPoint { CGPoint(x: s.width / 2, y: s.height / 2 - 40) }

    var body: some View {
        GeometryReader { geo in
            Canvas { g, s in
                let m = mid(s)
                drawLand(&g, s, cam, m)
                // Official advice last, so that no level covers it.
                for p in f.index.places.filter({ $0.official == nil }) + f.index.places.filter({ $0.official != nil }) {
                    let q = cam.point(p.lat, p.lon, m)
                    if q.x > -30, q.y > -30, q.x < s.width + 30, q.y < s.height + 30 { mark(&g, p, q) }
                }
            }
            .gesture(
                DragGesture(minimumDistance: 3).onChanged { v in
                    if from == nil { from = cam }
                    var c = from!
                    c.z = cam.z
                    c.pan(v.translation.width * from!.k / c.k, v.translation.height * from!.k / c.k)
                    cam = c
                }.onEnded { v in
                    from = nil
                    withAnimation(.easeOut(duration: 0.4)) {
                        var c = cam
                        c.pan(
                            (v.predictedEndTranslation.width - v.translation.width) * 0.35,
                            (v.predictedEndTranslation.height - v.translation.height) * 0.35)
                        cam = c
                    }
                }
            )
            .simultaneousGesture(
                MagnifyGesture().onChanged { v in
                    if zoomFrom == nil { zoomFrom = cam.z }
                    cam.z = min(11, max(4.9, zoomFrom! + log2(v.magnification)))
                }.onEnded { _ in
                    zoomFrom = nil
                    from = nil
                }
            )
            .simultaneousGesture(
                SpatialTapGesture().onEnded { v in
                    let m = mid(geo.size)
                    let near = f.index.places.map {
                        (
                            $0,
                            hypot(
                                cam.point($0.lat, $0.lon, m).x - v.location.x,
                                cam.point($0.lat, $0.lon, m).y - v.location.y)
                        )
                    }.min { $0.1 < $1.1 }
                    withAnimation(.snappy) { sel = near.flatMap { $0.1 < 28 ? $0.0 : nil } }
                }
            )
            .accessibilityLabel(
                "Map of \(f.index.places.count) swimming places. The list button gives the same places as text.")
        }.ignoresSafeArea()
            .safeAreaInset(edge: .top) {
                VStack(spacing: 10) {
                    HStack(spacing: 8) {
                        search
                        if !searching {
                            Button {
                                listing = true
                            } label: {
                                Image(systemName: "list.bullet").font(.system(size: 18, weight: .medium)).frame(
                                    width: 48, height: 48
                                ).foregroundStyle(Color.foam).background(
                                    Color(hex: 0x12313a).opacity(0.94), in: Circle())
                            }.accessibilityLabel("List of places")
                        }
                    }.padding(.horizontal, 14)
                    if !searching {
                        ScrollView(.horizontal) {
                            HStack(spacing: 8) {
                                ForEach(Layer.allCases, id: \.self) { l in
                                    Button {
                                        withAnimation(.snappy) {
                                            layer = l
                                            playing = false
                                        }
                                    } label: {
                                        Text(l.rawValue).font(.fig(15, .medium)).padding(.horizontal, 15).frame(
                                            minHeight: 40
                                        ).foregroundStyle(layer == l ? Color.deeper : .foam).background(
                                            layer == l
                                                ? AnyShapeStyle(Color.foam)
                                                : AnyShapeStyle(Color(hex: 0x12313a).opacity(0.94)),
                                            in: Capsule())
                                    }.accessibilityAddTraits(layer == l ? .isSelected : [])
                                }
                            }.padding(.horizontal, 14)
                        }.scrollIndicators(.hidden)
                    }
                }.buttonStyle(.plain).padding(.top, 4)
            }
            .safeAreaInset(edge: .bottom) {
                VStack(spacing: 10) {
                    if let p = sel { card(p) }
                    tray
                }.padding(.horizontal, 12).padding(.bottom, 10)
            }
            .environment(\.colorScheme, .dark).sensoryFeedback(.selection, trigger: hi).sensoryFeedback(
                .selection, trigger: sel
            )
            .sheet(isPresented: $listing) {
                PlaceList(day: layer == .risk ? day : 0) { p in
                    listing = false
                    sel = p
                    withAnimation(.easeInOut(duration: 0.8)) { cam = Camera(lat: p.lat, lon: p.lon, z: 9.6) }
                }
            }
            .onReceive(clock) { _ in if playing { hour = Double((hi + 1) % n) } }
    }
    private func mark(_ g: inout GraphicsContext, _ p: Head, _ q: CGPoint) {
        let on = sel?.id == p.id
        let big = cam.z > 8.2
        let r0: CGFloat = big ? 8 : cam.z > 6.6 ? 6 : 4.5
        func dot(_ c: Color, _ r: CGFloat) {
            let e = Path(ellipseIn: CGRect(x: q.x - r, y: q.y - r, width: 2 * r, height: 2 * r))
            g.fill(e, with: .color(c))
            g.stroke(e, with: .color(on ? .white : Color(hex: 0x06212b)), lineWidth: on ? 2.4 : 1.5)
        }
        if layer == .risk {
            if p.official != nil {
                AdviceMark.draw(&g, q, r0 + (on ? 6 : 2.5), ring: on ? .white : Color(hex: 0x06212b))
                return
            }
            dot(p.days[day].level?.fill(true) ?? Color(hex: 0x8eb0b3), r0 + (on ? 5 : 0))
            return
        }
        guard let v = value(p, layer) else {
            dot(Color(hex: 0x8eb0b3), 3)
            return
        }
        if layer == .wind {
            var c = g
            c.translateBy(x: q.x, y: q.y)
            c.rotate(by: .degrees((f.hours.places[p.id]?.from[i0 + hi] ?? nil) ?? 0))
            let L = 7 + v * (big ? 0.75 : 0.45)
            let a = Path {
                $0.move(to: CGPoint(x: 0, y: -L / 2))
                $0.addLine(to: CGPoint(x: 0, y: L / 2))
                $0.move(to: CGPoint(x: -3.6, y: L / 2 - 4.4))
                $0.addLine(to: CGPoint(x: 0, y: L / 2))
                $0.addLine(to: CGPoint(x: 3.6, y: L / 2 - 4.4))
            }
            c.stroke(
                a, with: .color(Color(hex: 0x06212b).opacity(0.85)),
                style: StrokeStyle(lineWidth: 5, lineCap: .round, lineJoin: .round))
            c.stroke(
                a, with: .color(on ? Color(hex: 0xfe782e) : .foam),
                style: StrokeStyle(lineWidth: 2, lineCap: .round, lineJoin: .round))
        } else if layer == .level {
            guard abs(v) >= 20 else {
                dot(Color(hex: 0x8eb0b3), 3.5)
                return
            }
            let s = 5 + min(9, abs(v) / 60)
            let u: CGFloat = v > 0 ? -1 : 1
            g.fill(
                Path {
                    $0.move(to: CGPoint(x: q.x, y: q.y + u * s))
                    $0.addLine(to: CGPoint(x: q.x + s, y: q.y - u * s * 0.7))
                    $0.addLine(to: CGPoint(x: q.x - s, y: q.y - u * s * 0.7))
                    $0.closeSubpath()
                }, with: .color(Color(hex: v > 0 ? 0x7db4d8 : 0xd9c48a)))
        } else {
            dot(colour(v, layer), layer == .rain ? 4 + min(9, v * 2.2) : r0 + (on ? 4 : 0))
        }
    }
    private var search: some View {
        VStack(spacing: 0) {
            HStack {
                Image(systemName: "magnifyingglass").foregroundStyle(Color.foamDim)
                TextField(
                    "River, lake or place", text: $query,
                    prompt: Text("River, lake or place").foregroundStyle(Color.foamDim)
                ).font(.fig(17)).lineLimit(1).autocorrectionDisabled().focused($typing).onChange(of: typing) { _, on in
                    if on { searching = true }
                }
                if searching {
                    Button("Cancel") {
                        searching = false
                        query = ""
                        typing = false
                    }.font(.fig(16, .medium))
                }
            }.padding(.horizontal, 16).frame(minHeight: 48)
            if searching && query.count > 1 {
                ForEach(
                    f.index.places.filter { ($0.full + " " + ($0.area ?? "")).localizedCaseInsensitiveContains(query) }
                        .prefix(6)
                ) { p in
                    Button {
                        sel = p
                        typing = false
                        searching = false
                        query = ""
                        withAnimation(.easeInOut(duration: 0.8)) { cam = Camera(lat: p.lat, lon: p.lon, z: 9.6) }
                    } label: {
                        VStack(alignment: .leading) {
                            Text(p.title).font(.fig(16, .semibold))
                            Text(p.sub ?? p.area ?? "").font(.fig(13)).foregroundStyle(Color.foamDim)
                        }.frame(maxWidth: .infinity, minHeight: 54, alignment: .leading).padding(.horizontal, 18)
                            .contentShape(.rect)
                    }
                }
            }
        }.foregroundStyle(Color.foam).background(Color(hex: 0x12313a).opacity(0.94), in: .rect(cornerRadius: 24))
    }
    private var tray: some View {
        VStack(alignment: .leading, spacing: 8) {
            Notice(dark: true)
            Text(
                layer == .risk
                    ? "\(f.name(f.index.dates[day], long: true)), sewage spill risk"
                    : layer.hourly
                        ? (hi == 0
                            ? "Now, \(When.hm.string(from: f.now))"
                            : "\(f.name(When.ymd.string(from: t), long: true)), \(When.hm.string(from: t))") : "Now"
            ).font(.fig(23, .bold)).tracking(-0.4).monospacedDigit()
            if layer == .risk {
                Legend {
                    ForEach([Level.low, .moderate, .high, .veryHigh, nil], id: \.self) { l in
                        HStack(spacing: 5) {
                            Circle().fill(l?.fill(true) ?? Color(hex: 0x8eb0b3)).frame(width: 9)
                            Text(l?.word ?? "No level")
                        }
                    }
                    HStack(spacing: 5) {
                        AdviceMark().fill(AdviceMark.paper).stroke(AdviceMark.edge, lineWidth: 2).frame(
                            width: 11, height: 11)
                        Text("Official advice")
                    }
                }.font(.fig(13)).foregroundStyle(Color.foam)
                Picker("Day", selection: $day) {
                    ForEach(0..<f.index.dates.count, id: \.self) { Text(f.name(f.index.dates[$0])).tag($0) }
                }.pickerStyle(.segmented)
            } else {
                Text(
                    layer == .wind
                        ? "Arrows point the way it blows, longer for stronger, in km/h."
                        : layer == .rain
                            ? "Bigger for more rain in the hour, in mm."
                            : layer == .air
                                ? "Air temperature, °C."
                                : layer == .water
                                    ? "Water temperature, estimated or measured, °C."
                                    : "Change at the nearest gauge since this time yesterday."
                ).font(.fig(13)).foregroundStyle(Color.foamDim)
                if layer.hourly {
                    HStack(spacing: 12) {
                        Button {
                            playing.toggle()
                        } label: {
                            Image(systemName: playing ? "pause.fill" : "play.fill").frame(width: 44, height: 44)
                                .background(Color.foam.opacity(0.14), in: Circle())
                        }.buttonStyle(.plain).accessibilityLabel(playing ? "Stop" : "Play the hours")
                        VStack(spacing: 0) {
                            Country(layer: layer, i0: i0, n: n).frame(height: 40).padding(.horizontal, 10)
                            Slider(value: $hour, in: 0...Double(n - 1)) { e in if e { playing = false } }.tint(.foam)
                                .accessibilityLabel("Hour").accessibilityValue(
                                    "\(f.name(When.ymd.string(from: t), long: true)) \(When.hm.string(from: t))")
                        }
                    }
                }
            }
        }.foregroundStyle(Color.foam).padding(15).frame(maxWidth: .infinity, alignment: .leading).background(
            .ultraThinMaterial, in: .rect(cornerRadius: 24))
    }
    private func card(_ p: Head) -> some View {
        Button {
            open(
                Target(
                    id: p.id,
                    day: layer == .risk ? day : max(0, f.index.dates.firstIndex(of: When.ymd.string(from: t)) ?? 0),
                    hour: layer.hourly && hi > 0 ? When.cal.component(.hour, from: t) : nil))
        } label: {
            HStack(spacing: 0) {
                Photo(id: p.id).accessibilityHidden(true).frame(width: 104).frame(minHeight: 124)
                VStack(alignment: .leading, spacing: 2) {
                    Text(p.title).font(.fig(17.5, .semibold)).multilineTextAlignment(.leading)
                    Text(p.sub ?? p.area ?? "").font(.fig(13)).foregroundStyle(Color.foamDim)
                    Text(layer.hourly || layer == .water || layer == .level ? reading(p) : p.phrase(day)).font(
                        .fig(15.5, .semibold)
                    ).foregroundStyle(layer == .risk ? p.ink(day, true) : .foam).padding(.vertical, 4)
                    Marks(days: p.days, height: 15).frame(width: 150)
                }.padding(.horizontal, 14)
                Spacer(minLength: 0)
            }.fixedSize(horizontal: false, vertical: true).foregroundStyle(Color.foam).background(
                Color(hex: 0x0d343e).opacity(0.95)
            ).clipShape(
                .rect(cornerRadius: 22))
        }.buttonStyle(.plain).transition(.move(edge: .bottom).combined(with: .opacity))
    }
    private func reading(_ p: Head) -> String {
        guard let v = value(p, layer) else { return "No figure here" }
        switch layer {
        case .wind: return "Wind \(v.whole), gusts \((f.hours.places[p.id]?.gust[i0 + hi] ?? nil)?.whole ?? "–") km/h"
        case .rain: return v < 0.05 ? "No rain in this hour" : String(format: "Rain %.1f mm in this hour", v)
        case .air: return "Air \(v.whole)°"
        case .water: return "Water \(p.water?.kind == "measured" ? "" : "about ")\(v.whole)°"
        default:
            return abs(v) < 20
                ? "Little change since yesterday"
                : "\(abs(v / 10).whole) cm \(v > 0 ? "higher" : "lower") than yesterday"
        }
    }
}
/// The middle value of every place through the hours, over the highest.
struct Country: View {
    let layer: Explore.Layer, i0: Int, n: Int
    private static var made: [String: ([Double], [Double])] = [:]
    private var lines: ([Double], [Double]) {
        let key = "\(layer) \(Feed.shared.situation)"
        if let m = Self.made[key] { return m }
        let all = Array(Feed.shared.hours.places.values)
        var a: [Double] = []
        var b: [Double] = []
        for i in 0..<n {
            let v = all.compactMap { (layer == .wind ? $0.wind : layer == .rain ? $0.rain : $0.air)[i0 + i] }.sorted()
            a.append(v.isEmpty ? 0 : v[v.count / 2])
            b.append(v.isEmpty ? 0 : layer == .rain ? v[v.count * 9 / 10] : v.last!)
        }
        Self.made[key] = (a, b)
        return (a, b)
    }
    var body: some View {
        let (m, t) = lines
        Canvas { g, s in
            let lo = min(0, m.min() ?? 0)
            let hi = max(1, t.max() ?? 1)
            func p(_ v: [Double]) -> Path {
                Path { q in
                    for (i, x) in v.enumerated() {
                        let c = CGPoint(
                            x: Double(i) / Double(max(1, n - 1)) * s.width,
                            y: 2 + (1 - (x - lo) / (hi - lo)) * (s.height - 4))
                        if i == 0 { q.move(to: c) } else { q.addLine(to: c) }
                    }
                }
            }
            var a = p(t)
            a.addLine(to: CGPoint(x: s.width, y: s.height))
            a.addLine(to: CGPoint(x: 0, y: s.height))
            g.fill(a, with: .color(.rain.opacity(0.3)))
            g.stroke(p(m), with: .color(.foam), lineWidth: 1.6)
        }.accessibilityHidden(true)
    }
}

/// Marks and words that go on to another line when they do not fit on one.
struct Legend: Layout {
    private let gap: CGFloat = 11, line: CGFloat = 4
    private func lay(_ width: CGFloat, _ views: Subviews) -> (size: CGSize, at: [CGPoint]) {
        var x: CGFloat = 0
        var y: CGFloat = 0
        var tall: CGFloat = 0
        var wide: CGFloat = 0
        var at: [CGPoint] = []
        for v in views {
            let s = v.sizeThatFits(.unspecified)
            if x > 0, x + s.width > width {
                x = 0
                y += tall + line
                tall = 0
            }
            at.append(CGPoint(x: x, y: y))
            x += s.width + gap
            wide = max(wide, x - gap)
            tall = max(tall, s.height)
        }
        return (CGSize(width: wide, height: y + tall), at)
    }
    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        lay(proposal.width ?? .infinity, subviews).size
    }
    func placeSubviews(in b: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        for (v, p) in zip(subviews, lay(b.width, subviews).at) {
            v.place(at: CGPoint(x: b.minX + p.x, y: b.minY + p.y), proposal: .unspecified)
        }
    }
}

/// The map's places as text, by area. For anyone who does not use the map, VoiceOver among them.
struct PlaceList: View {
    let day: Int, choose: (Head) -> Void
    @State private var query = ""
    @Environment(\.dismiss) private var dismiss
    private var groups: [(String, [Head])] {
        let all = Feed.shared.index.places.filter {
            query.isEmpty || ($0.full + " " + ($0.area ?? "")).localizedCaseInsensitiveContains(query)
        }
        return Dictionary(grouping: all) { $0.area ?? $0.sub ?? "Elsewhere" }.map {
            ($0.key, $0.value.sorted { $0.title < $1.title })
        }.sorted { $0.0 < $1.0 }
    }
    var body: some View {
        let d = Feed.shared.index.dates[day]
        NavigationStack {
            List {
                ForEach(groups, id: \.0) { area, places in
                    Section(area) {
                        ForEach(places) { p in
                            Button {
                                choose(p)
                            } label: {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(p.title).font(.fig(17, .semibold)).foregroundStyle(Color.foam)
                                    Text(p.phrase(day)).font(.fig(15, .medium)).foregroundStyle(p.ink(day, true))
                                }.frame(maxWidth: .infinity, minHeight: 44, alignment: .leading).contentShape(.rect)
                            }.accessibilityElement(children: .combine).accessibilityAddTraits(.isButton)
                        }
                    }
                }
            }.searchable(text: $query, prompt: "River, lake or place").navigationTitle(
                "\(Feed.shared.name(d, long: true)), sewage spill risk"
            ).navigationBarTitleDisplayMode(.inline).toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
            }
        }.environment(\.colorScheme, .dark).preferredColorScheme(.dark)
    }
}
