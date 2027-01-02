// Plan, My Waters and Journal.
import PhotosUI
import SwiftUI

/// Pale paper by day. In dark appearance the same lit map as Explore, still and dimmed, with panels floating over it.
struct Ground: View {
    @Environment(\.colorScheme) private var scheme
    @Environment(Store.self) private var store
    var body: some View {
        ZStack {
            Color.bank
            if scheme == .dark {
                Canvas { g, s in
                    drawLand(&g, s, Camera(lat: 54.3, lon: -2.5, z: 7.9), CGPoint(x: s.width / 2, y: s.height / 2))
                }.opacity(0.55)
            }
        }.ignoresSafeArea()
    }
}
struct Panel<C: View>: View {
    @Environment(\.colorScheme) private var scheme
    @ViewBuilder let content: C
    var body: some View {
        let dark = scheme == .dark
        VStack(alignment: .leading, spacing: 0) { content }.frame(maxWidth: .infinity, alignment: .leading).padding(
            dark ? 14 : 0
        ).background {
            if dark {
                RoundedRectangle(cornerRadius: 18).fill(Color(hex: 0x09262f).opacity(0.8)).stroke(
                    Color.foam.opacity(0.14))
            }
        }
    }
}
func miles(_ a: (Double, Double), _ p: Head) -> Double {
    let r = { (x: Double) in x * .pi / 180 }
    let h = pow(sin(r(p.lat - a.0) / 2), 2) + cos(r(a.0)) * cos(r(p.lat)) * pow(sin(r(p.lon - a.1) / 2), 2)
    return 7918 * asin(sqrt(h))
}

struct Plan: View {
    let open: (Target) -> Void
    @State private var day = min(1, Feed.shared.index.dates.count - 1)
    @State private var hour = 10.0
    @State private var within = 25.0
    @State private var gust = 25.0
    @Environment(\.colorScheme) private var scheme
    private let f = Feed.shared, from = (54.432, -2.962)
    private func at(_ p: Head) -> (wind: Double, gust: Double, rain: Double, air: Double)? {
        guard let h = f.hours.places[p.id] else { return nil }
        let i = Int(
            When.date(f.index.dates[day]).addingTimeInterval(hour.rounded() * 3600).timeIntervalSince(
                When.date(f.hours.start)) / 3600)
        guard i >= 0, i < h.wind.count, let w = h.wind[i], let g = h.gust[i], let r = h.rain[i], let a = h.air[i] else {
            return nil
        }
        return (w, g, r, a)
    }
    var body: some View {
        let near = f.index.places.map { ($0, miles(from, $0)) }.filter { $0.1 <= within }.sorted { $0.1 < $1.1 }
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Plan").font(.fig(34, .bold)).tracking(-0.7)
                Notice()
                Panel {
                    Picker("Day", selection: $day) {
                        ForEach(0..<f.index.dates.count, id: \.self) { Text(f.name(f.index.dates[$0])).tag($0) }
                    }.pickerStyle(.segmented)
                    Beside {
                        Text(
                            "\(f.name(f.index.dates[day], long: true)), \(String(format: "%02d", Int(hour.rounded()))):00"
                        ).font(.fig(17, .bold)).monospacedDigit()
                        Spacer()
                        Text("From Ambleside").foregroundStyle(Color.dim)
                    }.padding(.top, 12)
                    Slider(value: $hour, in: 0...23, step: 1).tint(.ink).accessibilityLabel("Hour")
                        .accessibilityValue("\(String(format: "%02d", Int(hour.rounded()))):00")
                    Beside {
                        Menu {
                            ForEach([10.0, 25, 50, 100], id: \.self) { m in Button("\(m.whole) miles") { within = m } }
                        } label: {
                            Text("Within \(within.whole) miles").frame(minHeight: 44).contentShape(.rect)
                        }
                        Spacer()
                        Menu {
                            ForEach([10.0, 15, 20, 25, 30, 40], id: \.self) { g in Button("\(g.whole) mph") { gust = g } }
                        } label: {
                            Text("Gusts to \(gust.whole) mph").frame(minHeight: 44).contentShape(.rect)
                        }
                    }.font(.fig(15.5, .semibold)).frame(minHeight: 44)
                }
                ForEach(0..<6) { k in
                    let l = k == 0 ? nil : [Level.low, .moderate, .high, .veryHigh, nil][k - 1]
                    let ps = near.filter {
                        k == 0 ? $0.0.official != nil : $0.0.official == nil && $0.0.days[day].level == l
                    }
                    if !ps.isEmpty {
                        Panel {
                            Text(k == 0 ? "Official advice in place" : l.map { "\($0.word) risk" } ?? "No daily level")
                                .font(.fig(19, .bold)).foregroundStyle(
                                    k == 0 ? Level.veryHigh.ink(scheme == .dark) : l?.ink(scheme == .dark) ?? .dim
                                ).padding(.bottom, 6)
                            ForEach(ps, id: \.0.id) { p, m in
                                let w = at(p)
                                Button {
                                    open(Target(id: p.id, day: day, hour: Int(hour)))
                                } label: {
                                    HStack(alignment: .top, spacing: 12) {
                                        Photo(id: p.id).accessibilityHidden(true).frame(width: 56, height: 56)
                                            .clipShape(.rect(cornerRadius: 10))
                                            .saturation((w?.gust ?? 0) * 0.621371 > gust ? 0.2 : 1)
                                        VStack(alignment: .leading, spacing: 1) {
                                            Text(p.title).font(.fig(16.5, .semibold))
                                            Text(
                                                "\(m < 1 ? "Under a mile" : "\(m.whole) miles")\(p.sub.map { ", \($0)" } ?? "")"
                                            ).font(.fig(13)).foregroundStyle(Color.dim)
                                            if p.official != nil {
                                                Text(
                                                    "Read it first. SwimSignal's own level: \(p.days[day].level.map { "\($0.rawValue) risk" } ?? "no forecast")"
                                                ).font(.fig(14.5))
                                            }
                                            if let w {
                                                Text(
                                                    "Wind \(w.wind.mph), gusts \(w.gust.mph) mph. Air \(w.air.whole)°. \(w.rain < 0.05 ? "No rain" : String(format: "Rain\u{a0}%.1f\u{a0}mm", w.rain))"
                                                ).font(.fig(14.5))
                                                if w.gust * 0.621371 > gust {
                                                    Text("Outside your limit: gusts \(w.gust.mph) mph").font(
                                                        .fig(13, .semibold)
                                                    ).foregroundStyle(Color.dim)
                                                }
                                            } else {
                                                Text("No hourly forecast").font(.fig(14.5))
                                            }
                                        }
                                        Spacer(minLength: 0)
                                    }.padding(.vertical, 10).contentShape(.rect).overlay(alignment: .top) {
                                        Color.rule.frame(height: 1)
                                    }
                                }.buttonStyle(.plain)
                            }
                        }
                    }
                }
                Text(
                    "Grouped by the day's risk level, then by distance in a straight line. Limits are yours: the app does not judge whether a swim is safe."
                ).font(.fig(13)).foregroundStyle(Color.dim)
            }.padding(.horizontal, 20).padding(.bottom, 40)
        }.font(.fig(16)).foregroundStyle(Color.ink).background(Ground()).sensoryFeedback(.selection, trigger: hour)
    }
}

struct Waters: View {
    let open: (Target) -> Void, settings: () -> Void
    @Environment(Store.self) private var store
    @Environment(\.colorScheme) private var scheme
    @Environment(\.dynamicTypeSize) private var type
    private let f = Feed.shared
    /// One water with its days in rows: five columns do not hold large words.
    private func tall(_ p: Head) -> some View {
        Panel {
            if p.official != nil {
                Button {
                    open(Target(id: p.id))
                } label: {
                    AdviceLine(head: p, named: true)
                }.buttonStyle(.plain).padding(.bottom, 8)
            }
            Button {
                open(Target(id: p.id))
            } label: {
                Text(p.title).font(.fig(19, .bold)).multilineTextAlignment(.leading).frame(
                    maxWidth: .infinity, minHeight: 44, alignment: .leading
                ).contentShape(.rect)
            }.buttonStyle(.plain)
            ForEach(Array(p.days.enumerated()), id: \.offset) { i, d in
                HStack(alignment: .firstTextBaseline) {
                    Text("\(f.name(d.date)) \(Int(d.date.suffix(2)) ?? 0)").foregroundStyle(Color.dim)
                    Spacer()
                    Text(p.every_day != nil ? "No daily level" : d.level?.word ?? "No forecast").font(
                        .fig(16, .semibold)
                    ).foregroundStyle(p.every_day != nil ? .dim : d.level?.ink(scheme == .dark) ?? .dim)
                }.padding(.vertical, 6).overlay(alignment: .top) { Color.rule.frame(height: 1) }
                    .accessibilityElement(children: .combine)
            }
        }
    }
    @State private var about = false
    var body: some View {
        let dark = scheme == .dark
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                HStack {
                    Text("My Waters").font(.fig(34, .bold)).tracking(-0.7)
                    Spacer()
                    Button {
                        about = true
                    } label: {
                        Image(systemName: "info.circle").font(.system(size: 18, weight: .medium)).frame(
                            width: 44, height: 44
                        ).foregroundStyle(Color.dim).contentShape(.rect)
                    }.buttonStyle(.plain).accessibilityLabel("About SwimSignal")
                    #if DEBUG
                    Button(action: settings) {
                        Image(systemName: "gearshape").font(.system(size: 18, weight: .medium)).frame(
                            width: 44, height: 44
                        ).foregroundStyle(Color.dim).contentShape(.rect)
                    }.buttonStyle(.plain).accessibilityLabel("Developer settings")
                    #endif
                }.sheet(isPresented: $about) { About() }
                Notice()
                if type.isAccessibilitySize {
                    ForEach(store.heads) { tall($0) }
                } else {
                    Panel {
                        Grid(alignment: .topLeading, horizontalSpacing: 4, verticalSpacing: 0) {
                            GridRow {
                                Color.clear.frame(width: 116, height: 1)
                                ForEach(f.index.dates, id: \.self) { d in
                                    VStack(spacing: 0) {
                                        Text(f.name(d)).font(.fig(13.5)).foregroundStyle(Color.dim)
                                        Text("\(Int(d.suffix(2)) ?? 0)").font(.fig(14, .bold))
                                    }.frame(maxWidth: .infinity)
                                }
                            }.padding(.vertical, 8)
                            ForEach(store.heads) { p in
                                Color.rule.frame(height: 1)
                                if p.official != nil {
                                    Button {
                                        open(Target(id: p.id))
                                    } label: {
                                        AdviceLine(head: p, named: true)
                                    }.buttonStyle(.plain).padding(.vertical, 8)
                                }
                                GridRow {
                                    Button {
                                        open(Target(id: p.id))
                                    } label: {
                                        VStack(alignment: .leading, spacing: 0) {
                                            Text(p.title).font(.fig(15.5, .semibold)).multilineTextAlignment(.leading)
                                            Text(
                                                p.water.map {
                                                    "Water \($0.kind == "measured" ? "" : "about ")\($0.c.whole)°"
                                                } ?? p.sub ?? ""
                                            ).font(.fig(13)).foregroundStyle(Color.dim)
                                        }.frame(width: 116, alignment: .leading).padding(.vertical, 10)
                                    }.buttonStyle(.plain)
                                    ForEach(p.days, id: \.date) { d in
                                        VStack(spacing: 4) {
                                            if let l = d.level {
                                                UnevenRoundedRectangle(bottomLeadingRadius: 3, bottomTrailingRadius: 3)
                                                    .fill(l.fill(dark)).frame(height: l.depth * 36)
                                                Text(l.short).font(.fig(12.5)).fixedSize()
                                            } else {
                                                Text("None").font(.fig(12.5)).foregroundStyle(Color.dim).padding(
                                                    .top, 8)
                                            }
                                        }.padding(.bottom, 8).frame(maxWidth: .infinity).accessibilityElement()
                                            .accessibilityLabel(
                                                "\(f.name(d.date, long: true)), \(d.level?.rawValue ?? "no forecast")")
                                    }
                                }
                            }
                        }.overlay(alignment: .top) { Color.ink.frame(height: 2) }.overlay(alignment: .bottom) {
                            Color.ink.frame(height: 2)
                        }
                    }
                }
                Panel {
                    Text(
                        "Forecast issued \(f.issuedAt). \(Level.said) A bar hangs deeper as the risk rises."
                    )
                    .font(.fig(13)).foregroundStyle(
                        Color.dim)
                }
                Panel {
                    Text("Swims you are watching").font(.fig(19, .bold)).padding(.bottom, 6)
                    if store.watched.isEmpty {
                        Text("None yet. Open a place, slide to the hour you want and choose Watch this swim.")
                            .foregroundStyle(Color.dim)
                    }
                    ForEach(store.watched, id: \.self) { w in
                        if let p = f.by[w.id], let i = p.days.firstIndex(where: { $0.date == w.day }) {
                            VStack(alignment: .leading) {
                                Text(p.title).font(.fig(16.5, .semibold))
                                Text(
                                    "\(f.name(w.day, long: true)) at \(w.hh):00. \(p.phrase(i))\((p.days[i].level?.rawValue ?? "none") != w.was ? ", was \(w.was)" : "")"
                                )
                            }.padding(.vertical, 8)
                        }
                    }
                }
                Panel {
                    Text("Changed since yesterday's forecast").font(.fig(19, .bold)).padding(.bottom, 6)
                    let c = store.heads.filter { $0.was != nil }
                    if f.past {
                        Text("Not known. No newer forecast has arrived to compare with.").foregroundStyle(Color.dim)
                    } else if c.isEmpty {
                        Text("None of your waters changed.").foregroundStyle(Color.dim)
                    }
                    ForEach(c) { p in
                        Text(
                            "\(p.title): \(p.phrase(0).lowercased()) today. Yesterday's forecast for today was \(p.was ?? "")."
                        ).padding(.vertical, 7)
                    }
                }
            }.padding(.horizontal, 20).padding(.top, 14).padding(
                .bottom, 40)
        }.font(.fig(16)).foregroundStyle(Color.ink).background(Ground())
    }
}

struct Journal: View {
    @Environment(Store.self) private var store
    @State private var adding = false
    @Environment(\.dynamicTypeSize) private var type
    private struct Row: Identifiable {
        let id: UUID
        let place: String
        let at: Date
        let minutes: Int
        let felt: Double?
        let note: String
        let photo: Data?
        let example: Bool
    }
    private var rows: [Row] {
        store.swims.isEmpty && Store.demo
            ? [
                ("grasmere", "2026-12-13T10:30Z", 9, 5.5, "Mist on the far side until we got out."),
                ("wharfe-burnsall", "2026-11-28T09:45Z", 14, 7.0, "Water up on last week. Stayed by the bank."),
                ("bw-ukd1203-45650", "2026-10-04T15:10Z", 32, 13.5, ""),
                ("grasmere", "2026-08-22T06:20Z", 41, 18, "First time across and back."),
            ].map {
                Row(
                    id: UUID(), place: $0.0, at: When.date($0.1), minutes: $0.2, felt: $0.3, note: $0.4, photo: nil,
                    example: true)
            }
            : store.swims.sorted { $0.at > $1.at }.map {
                Row(
                    id: $0.id, place: $0.place, at: $0.at, minutes: $0.minutes, felt: $0.felt, note: $0.note,
                    photo: $0.photo, example: false)
            }
    }
    var body: some View {
        let r = rows
        let m = r.map(\.minutes).reduce(0, +)
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack {
                    Text("Journal").font(.fig(34, .bold)).tracking(-0.7)
                    Spacer()
                    Button {
                        adding = true
                    } label: {
                        Image(systemName: "plus").font(.title3.weight(.semibold)).frame(width: 46, height: 46)
                            .foregroundStyle(Color.bank).background(Color.ink, in: Circle())
                    }.accessibilityLabel("Log a swim")
                }
                Notice()
                if r.first?.example == true {
                    Text("These are example swims, to show how a season looks. They go when you log your own.").font(
                        .fig(14.5)
                    ).padding(13).frame(maxWidth: .infinity, alignment: .leading).background(
                        Color.wash, in: .rect(cornerRadius: 12))
                }
                Panel {
                    let figures = [
                        ("\(r.count)", "swims"), ("\(Set(r.map(\.place)).count)", "waters"),
                        ("\(m / 60) h \(m % 60) min", "in the water"),
                        (r.compactMap(\.felt).min().map { String(format: "%.1f°", $0) } ?? "–", "coldest logged"),
                    ]
                    // Each as wide as its words, and in one column when they are large.
                    let l =
                        type.isAccessibilitySize
                        ? AnyLayout(VStackLayout(alignment: .leading, spacing: 12))
                        : AnyLayout(HStackLayout(spacing: 0))
                    l {
                        ForEach(figures, id: \.1) { a in
                            if a.1 != "swims" { Spacer(minLength: 0) }
                            VStack(alignment: .leading) {
                                Text(a.0).font(.fig(21, .semibold))
                                Text(a.1).font(.fig(13)).foregroundStyle(Color.dim)
                            }.fixedSize()
                        }
                    }
                }
                if r.isEmpty {
                    Text("No swims logged yet. Use the plus button after a swim. It stays on this phone.").foregroundStyle(
                        Color.dim)
                }
                ForEach(r) { s in
                    VStack(alignment: .leading, spacing: 0) {
                        Group {
                            if let d = s.photo, let i = UIImage(data: d) {
                                Color.clear.overlay { Image(uiImage: i).resizable().scaledToFill() }.clipped()
                            } else {
                                Photo(id: s.place)
                            }
                        }.frame(height: 156)
                        VStack(alignment: .leading, spacing: 2) {
                            Beside(spacing: 2) {
                                Text(Feed.shared.by[s.place]?.title ?? "").font(.fig(17.5, .semibold))
                                Spacer()
                                if s.example { Text("Example").font(.fig(12, .semibold)).foregroundStyle(Color.dim) }
                            }
                            Text(
                                "\(When.stampF.string(from: s.at)). \(s.minutes) min\(s.felt.map { ", water \($0.formatted())°" } ?? "")"
                            ).font(.fig(13.5)).foregroundStyle(Color.dim)
                            if !s.note.isEmpty { Text(s.note).padding(.top, 3) }
                        }.padding(14)
                    }.background(Color.card).clipShape(.rect(cornerRadius: 18))
                }
                Text("The journal stays on this phone. It reads no health data and nothing is sent.").font(.fig(13))
                    .foregroundStyle(Color.dim)
            }.padding(.horizontal, 20).padding(.bottom, 40)
        }.font(.fig(16)).foregroundStyle(Color.ink).background(Ground()).sheet(isPresented: $adding) { LogSwim() }
    }
}
struct LogSwim: View {
    @Environment(Store.self) private var store
    @Environment(\.dismiss) private var dismiss
    @State private var place = ""
    @State private var minutes = 10
    @State private var felt = ""
    @State private var note = ""
    @State private var at = Feed.shared.now
    @State private var item: PhotosPickerItem?
    @State private var photo: Data?
    var body: some View {
        NavigationStack {
            Form {
                Section {
                    PhotosPicker(selection: $item, matching: .images) {
                        if let d = photo, let i = UIImage(data: d) {
                            Image(uiImage: i).resizable().scaledToFit().clipShape(.rect(cornerRadius: 12))
                        } else {
                            Label("Add a photo", systemImage: "camera")
                        }
                    }
                }
                Section {
                    Picker("Water", selection: $place) { ForEach(store.heads) { Text($0.title).tag($0.id) } }
                    DatePicker("When", selection: $at, in: ...Feed.shared.now)
                    Stepper("\(minutes) minutes", value: $minutes, in: 1...600)
                    TextField("Water °C, if you measured it", text: $felt).keyboardType(.decimalPad)
                    TextField("Note", text: $note, axis: .vertical).onChange(of: note) { _, n in
                        note = String(n.prefix(280))
                    }
                } footer: {
                    Text(
                        "The swim keeps the forecast the app is showing now. Your photo loses its position data and stays on this phone."
                    )
                }
            }.navigationTitle("Log a swim").navigationBarTitleDisplayMode(.inline).toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        store.swims.append(
                            .init(
                                place: place, at: at, minutes: minutes,
                                felt: Double(felt.replacingOccurrences(of: ",", with: ".")), note: note, photo: photo,
                                shown: Feed.shared.by[place]?.phrase(0) ?? ""))
                        dismiss()
                    }.disabled(place.isEmpty)
                }
            }
        }
        .onAppear {
            store.busy = true
            if place.isEmpty { place = store.saved.first ?? "" }
        }.onDisappear { store.busy = false }.onChange(of: item) { _, i in
            Task {
                guard let d = try? await i?.loadTransferable(type: Data.self), let u = UIImage(data: d) else { return }
                let k = min(1, 1100 / max(u.size.width, u.size.height))
                let s = CGSize(width: u.size.width * k, height: u.size.height * k)
                photo = UIGraphicsImageRenderer(size: s).jpegData(withCompressionQuality: 0.8) { _ in
                    u.draw(in: CGRect(origin: .zero, size: s))
                }
            }
        }
    }
}
